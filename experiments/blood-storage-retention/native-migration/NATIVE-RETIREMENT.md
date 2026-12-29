# Native completed-restore retirement (RR-01)

Status: design for Blood-primary development; no native implementation or
production cleanup yet. Independent completed-archive prototype verified with
the five-revision matched 16MiB fixture. Do **not** change the active restore
journal or its two recovery copies. Do **not** delete the original displaced
inode, even if another revision looks identical.

## Product-facing behavior

Provide a separate explicit maintenance helper initially, not a background
action or implicit restore side effect:

- `pebble-retirement inspect <repo> <completed-id>` (read-only): produces a
  versioned machine-readable preview containing archive identity, canonical
  intent checksum, original/preimage SHA256 and bytes, previous-copy size,
  reclaimable logical bytes, and scope/reasons. Report allocated bytes
  only when trustworthy from actual file stats. A unique dirty preimage
  is marked **retained**, never treated as garbage. Without verified history
  equality, say "preimage retained; history equivalence not established".
- `pebble-retirement compact <repo> <completed-id> --expect <preview-id>`:
  explicit opt-in; repeat all checks using freshly anchored locked reads, do
  not trust preview as proof. `--expect` binds to exact intent, two slot
  identities and their content, not current HEAD. Preview age is irrelevant
  because validation is repeated, and a changed proof refuses rather than
  overwrites. One archive per invocation, no implicit recursive cleanup;
  no auto-selection from untrusted repo content.
- `pebble-retirement resume <repo> <completed-id>`: revalidate persistent
  recipe and slots; idempotently finish or refuse. No auto-resume while opening
  the repository, no active-journal recovery path modification.
- `pebble-retirement export-preimage <repo> <completed-id> <new-output>`:
  independent anchored exclusive-create output (no overwrite and no restore
  into the worktree), exact checksum; optional reconstruction of former backup
  mode and mtime without promising original inode, ctime, atime or ACLs. This
  is useful to users who accidentally lost an uncommitted edit. The only
  durable canonical preimage remains in the metadata archive.

Recommendation: permanently default to "retain two copies" until review and
explicit native qualification. Offer single-copy compaction as an opt-in
maintenance action; no deletion of source/user files or unique original bytes.

## Existing format and exact boundaries

Native nested restore has a Linux anchored regular-file operation with
`worktree.guard` followed by `write.guard`, a version-4 canonical checksummed
intent, one file entry with Original/Target/Backup images, and version-3
move-install ticket bound to intent SHA and target inode. Existing
`finish` validates recovery slots, syncs their namespaces and HEAD, and
atomically renames the active `worktree-journal` to
`worktree-completed-<32 hex>` followed by metadata directory sync. Its
`verify_journal`, `inspect_slots`, and Go compatibility with an ACTIVE
journal are intentionally unchanged.

RR-01 accepts only exact lowercase completed-directory grammar, a single
v4 nested regular file with non-null Original, Target, and Backup and
Keep=false, exact one valid ticket, exact declared root identity, ordinary
private root metadata and archive directories, and a known closed file
namespace. Refuse any active journal or legacy lock, missing native guards,
foreign directory/link, xattr, hardlink, unknown metadata, or ambiguity:
standalone v4 single-path layout can be separately qualified later. Never
infer completion by the existence of files alone or change a retired record
to make an old journal recover.

## Recipe and integrity

New immutable v1 receipt, strict canonical encoding + checksum; parse and
reserialize exact bytes, reject unknown/repeated fields and invalid numbers.
Include archive name, root+archive dev:inode, exact intent and ticket
SHA256, old and backup identity, length, SHA256, file type, full supported
permission bits, uid/gid and mtime. Record policy
`retained-displaced-inode` and scope `backup-is-exact-byte-duplicate`.
Canonical payload gets its own typed SHA256 (preview/expected token may use
a separate domain separator); ordinary static format reader helpers do not
interpret this as a repository object ID.

Validate using existing native nofollow DirFd routines, exact name scan, inode
pins, checked file limits and short-write loops. Compare Original and Backup
individually to the immutable intent (identity, size, executable, mtime,
full SHA256); additionally compare literal old/backup bytes and distinct
single-link identities. Refuse xattrs/ACLs/ownership or permission features
the recipe cannot reconstruct. Never follow symlinks. Retain OLD without
renaming or replacing. Use fstat/read/fstat and exact namespace rechecks after
long reads and before mutation checkpoints; fsync held OLD and archive. Keep
proof independent of HEAD/ref/index and current worktree. Never claim duplicate
physical allocations imply unique graph content.

No graph pins required in this design because the original displaced inode
is retained. Future graph-backed preimage removal is a different feature
requiring immutable graph proof, durable object leases/retention across
ref changes and GC, user authorization, and separate compatibility review.
Until then, all retired canonical preimages are non-GC assets.

## Transaction and interruption table

Locks acquired in native order (worktree then writer); hold them through
each checkpoint, fresh pin rechecks, explicit recovery, and final directory
sync. Existing lock guard files must exist and identity must remain stable.
Do not create a guard to force access or ignore legacy lock.

| State | On-disk state | Safe action |
|---|---|---|
| 0 | OLD + BEFORE + intent + ticket | Verify both exact bytes, sync OLD. Stage receipt into unique exclusive private scratch file, sync file, close; no deletion. |
| 1 | OLD + BEFORE + durable receipt | Atomic no-replace receipt publication + archive fsync before any quarantine. Re-read and exact-validate receipt and both old/backup images. |
| 2 | OLD + quarantined backup + durable receipt | Atomic no-replace rename BEFORE to reserved quarantine name, sync directory; exact same held inode/bytes, original and receipt revalidated. |
| 3 | OLD + durable receipt, duplicate absent | Only after all checks, unlink quarantined duplicate, sync archive. Report success; idempotent check verifies OLD against receipt and intent. |

Failed staging before publication cannot erase the backup, and orphan
scratch cleanup is a distinct non-destructive preview/maintenance concern.
If receipt is malformed, original absent, both source and quarantine
present, no receipt but quarantine present, or any namespace identity or
bytes differ, **refuse with all remaining bytes intact**. Explicitly report
which state needs manual attention. Any error after receipt publication is
"incomplete cleanup; original retained", not successful reclaim. Do not
replay the old v4 active worktree journal from a compacted archive.

## Threat and durability

This maintains the durability of one verified, synced retained preimage and
durably records backup reconstruction before releasing duplicated storage.
It intentionally reduces physical redundancy from two copies to one after
successful restore; that is an explicit maintenance policy change, not a
weakened active-journal guarantee. It is not a backup solution.

Linux has no general inode-conditional unlink by file descriptor. The private
reserved quarantine namespace and cooperating lock protocol constrain normal
concurrent Pebble processes. A same-user noncooperating process with write
access can race a final pathname check and unlink. Refuse unsupported hosts,
document this exact threat model and make maintenance require exclusive
cooperating mode. No claims of protection against a malicious same-UID
filesystem writer. Before shipping, independently review whether metadata
ownership/namespace permissions should be tightened further. Test injected
races and invariant checks; never conflate test coverage with hostile-OS proof.

## Buildable milestones

1. **RR-01A, read-only report:** standalone native helper with exact schemas,
   anchored metadata-only discovery for one archive and bounded image proof.
   Compare actual fixture against Python reference, no writes, no public
   dispatcher. Use current native shared codec/format utilities where
   practical; if v4 parser private, extract a byte-identical shared parser
   with native test coverage rather than modify active recovery semantics.
2. **RR-01B, durable receipt:** add native exclusive staging, fsync,
   canonical/no-replace publication and expected-token binding; compare
   receipts with reference semantics. No unlink at this stage.
3. **RR-01C, explicit quarantine/reclaim/resume:** native anchored helper
   mutation of ONLY proven duplicated completed backup, recheck at every
   boundary, result includes original retained, bytes reclaimed, state.
   Qualified on fresh disposable fixtures, not real repositories.
4. **RR-01D, export-preimage and status:** separate export, explicit
   reconstruction and digest validation. Native public status can surface
   compactable completed backup data versus unique retained bytes; not trigger
   cleanup. Public helper integration only after native independent review and
   parity qualification. Future whole-tree/single-restore support separate.

## Acceptance matrix

- Actual old native/Go compatible active-journal recovery suite, all existing
  recovery and guard cases unchanged. Native HEAD/history, fsck and exact
  object/ref/index/worktree snapshots unchanged after archive compaction.
- Actual five-revision matched 16MiB fixture; dirty flip retained byte-for-byte
  with original inode/full supported stat preserved. Archive logical/allocated
  metrics before/after; independently rebuilt backup exact SHA256/mode/mtime.
  Compact add-intents separately and report repository metadata + external
  intent bytes; do not double-count a slot or conflate payload with allocation.
- Actual distinct root/archive swaps, guard replacement, old or backup file
  replaced, foreign quarantine insertion, hardlinks, symlinks, unknown entries,
  malformed/duplicate/noncanonical receipt/ticket/intent, no valid expected
  token, xattr, active/legacy journal, ownership/mode refusal, corrupt bytes.
  No unexpected mutation; unique original and any foreign content preserved
  under the documented cooperating threat model.
- Native fault return and actual SIGKILL before receipt write, partial write,
  file sync, receipt rename, dir sync, quarantine rename, sync, pre-unlink,
  unlink, final sync, rerun. Each possible intermediate state either resumes
  safely or explicitly refuses, retaining original exact bytes. Kernel power
  loss remains separate from injected process kill claims.
- Concurrent cooperating restore/stage/commit locks block or refuse, no
  stale proof after checkpoint; repeat all validator reads inside guarded
  context. Exports refuse pre-existing output and link traversal.
- Cross-platform behavior explicit: Linux implementation may be qualified
  first, other OS refusal until equivalent primitives and durability evidence.
