# Intent retention lifecycle (design, not implemented persistent format)

## Observed cost and existing guarantees

The initial full native five-commit 16 MiB synthetic trial retained
about 17.75 MB repository metadata before restore, about 85.90 MB external
durable intent artifacts, and about 33.56 MB retired worktree journal
archive after restore. Count all three in honest comparisons: retained
storage exceeds Git loose in this workload. The shadow overhead is not
intrinsic to content-addressed history, but our conservative prototype
does retain it. No measured space savings are claimed.

Current add external PBADD 1 bytes bind root and meta device/inode,
the full canonical PBSTAGE-PLAN 1 sidecar and PBBATCH bytes, outer SHA.
A durable same-directory exclusive temp/no-clobber rename+directory
fsync happens before publishing any pack. On retry, independently
recheck exact bundle bytes, external/repo identity, current symbolic
HEAD/base/caps/prior or exact installed index. In prior state re-capture
complete selection byte-exact before publishing; in exact installed state
do not re-capture later edits. Existing raw pack append and guarded stage
index writer verify typed immutable records, checksum, graph, exact
metadata, and real fsyncs. Later unrelated stage/HEAD changes cause stale
intent failure. Merely finding all objects in the store is **not evidence
that the add installed its index**.

Current commit PBCOMMIT bundle is already small: original staging
fingerprint + exact commit wire and branch/repo binding. Existing
prepared Next -> ref CAS -> neutral index protocol preserves recovery
and exact replay. Do not optimize away its tiny evidence at the expense
of clarity.

Current restore/checkout retains the full active Go-format worktree
journal, independent original before image (possibly dirty/untracked,
not in immutable store), move ticket and retained original inode.
After verifying complete live slots, exact HEAD/index/repo/parent
pins and all barriers, atomically retire entire journal directory
to worktree-completed-<nonce>, sync metadata. This avoids destructive
recursive removal; active journal and retired archive deliberately
have different purposes. Retired originals may be the only copy of
user-created bytes. A completed directory name alone is not proof
that its contents are authentic or expendable.

## Proposed compact add receipt

Retain full transport while publication is active/uncertain. When an
ordinary add has been fully acknowledged and same installed stage still
holds, write a versioned compact receipt:
- exact repo binding, original outer SHA/length, full exact sidecar
  including prior/current stage fingerprints, selection, marker and
  transport digest;
- sorted typed (kind, SHA256, wire-size) recipe, count, and recipe
  version (at most 8192 records currently);
- durable receipt identity and explicit phase/completion evidence,
  distinguish installed, stale/superseded, and uncertain.
- store retention roots/lease keyed by durable receipt ID; this is
  evidence of retention, not evidence of completed stage.

The recipe is exactly the PBBATCH header and 41-byte frame prefix
per record, no payload. Rebuild from immutable typed store records,
never working files: prove every representation physically (raw and
compressed only when each is qualified), check exact kind, length,
SHA and canonical wire; reconstruct and confirm original PBBATCH
SHA and full original PBADD SHA. Reuse existing resume semantics
and stage/ref checks; no receipt can make stale intent overwrite
new state. Later unrelated working edit stays unstaged if the exact
installed state is still the same. Keep authentication expectations
as today: checksums are corruption detection, not signature/MAC.

For one 4252-record intent, recipe would be 174,344 bytes (12+41*4252)
plus sidecar and receipt framing, rather than storing the asset repeatedly.
This is an arithmetic estimate, not a measured retained-space result.
Reads to reconstruct full original batch are not free; avoid forcing
full history scans into the normal add fast path.

## Ordering and failure model for future implementation

1. Acquire external receipt guard and repository worktree->write
guards in one documented order. Pin root/meta/intent directories and
ordinary files. Verify full batch, expected stage and actual durable
publication under same existing lock protocol (no nested wrapper locks).
Reaffirm physical objects and exact installed index. Never compact
without explicit successful/uncertain resolution.
2. Establish durable retention roots before compact receipt visibility.
GC/compaction must cooperate, preserve committed and uncommitted receipt
objects even if no current branch/index reaches them. Old Go GC,
manual deletion, repo migration and copy need explicit compatibility
policy. Pinned original Go doesn't expose production object GC yet;
that is not a permanent safety guarantee. If old clients can remove
pinned objects without recognizing pins, do not compact in such a repo.
E.g. add required capability with reader/writer negotiation when GC
lands; an unknown feature must cause unsafe old writer refusal. Exact
portable recovery from backup requires store + receipt + retention data,
or a standalone full bundle. Do not advertise independent portability
of a recipe-only receipt.
3. Exclusive same-directory receipt staging, file fsync+close, exact
old bundle/index/store/lease pins, no-clobber publish, directory fsync,
reread and verify actual receipt and reconstruct original bundle.
Any fault before durable receipt leaves full bundle available.
4. Only then explicit opt-in compact replacement of the exact pinned
full bundle with compact version (single path CAS/replacement, same-dir
fsync, preserve directory identity and lease). A dual-file intermediate
must never choose unvalidated receipt over surviving full bundle; old
clients must fail closed on compact version, not treat missing full
bundle as new operation. Never unlink a path that has been externally
replaced. Failures after visibility are typed uncertain and safe resume
reaffirms authoritative observed state before any subsequent deletion.
5. Lease release is a distinct explicit operation after defined audit
retention policy; can no longer promise reconstruction after the user
chooses to forget it. Physical GC separately proves no retained roots.
Do not revoke receipt roots just because current HEAD advances.

The most conservative migration is prospective: create durable
completion receipt immediately after an add is acknowledged, but defer
payload compaction until proof, pin and crash semantics are qualified.
Older stale bundles lacking authoritative completion receipts must not
be retroactively classified as completed from object presence alone.
For them, report stale and preserve; user can explicitly archive/export
full bundle, or later choose loss of retry under a separate retention
policy. The existing exact installed case can be validated prospectively,
not inferred from mere checksum/index equality outside guards.

## Worktree archive separate policy

Never compact or purge active worktree-journal or uncertain journal
states. Retired completed archives require strict canonical intent
and move-ticket verification, exact retired namespace and completion
proof. Do not discard dirty/untracked preimage. A future opt-in
content-addressed private archive could store each exact before-image
once (mode, symlink literal bytes, size/hash, original inode metadata
as audit only; retain original inode in active journal), replacing
duplicate copies with verified private archive references after
durable publication. Archive objects may contain secrets/deleted files,
thus mode 0600/private metadata, user lifecycle/forget controls and
no accidental transport to remote. New active recovery must continue
using original physical slots, not reconstructed archived inodes;
retired archive is undo/audit, not general rollback of a subsequent
foreign edit. Restore or deletion of archived old preimages would need
fresh user direction and safe CAS against live newer files. No recursive
cleanup by default.

## First buildable milestone: read-only report

Explicit repository and caller-provided external intent directories,
no recursion across arbitrary user filesystem. Report actual apparent
and allocated bytes (regular-file physical identity dedup where feasible),
validate root/meta binding, anchored nofollow ordinary file/directory,
exact outer and sidecar/batch framing/hash, current HEAD/current ref/index
and raw pack physical SHA, index/catalog and exact typed wire comparisons.
Report arithmetic recipe size and candidate payload savings, clearly not
reclaimed bytes. Current exact installed preview + all wires physically
present qualifies for **future receipt design review only**, not cleanup.
Prior/prepared/uncertain/stale/wrong-repo/malformed/missing/corrupt states
are not eligible. No deletion, history writes, receipt emission, GC,
ref/index/worktree mutation. Retired journal byte inventory only; no
compaction recommendation for dirty preimages and do not follow symlinks.
Actual unchanged snapshot checks and existing read-only shared advisory
guards (no creation) are required; refuse contention and any active
worktree recovery. A preview is not a durable lease.

The accompanying small portable Python prototype is an independent
design oracle, not the production/native Blood implementation. It
intentionally scopes classification to complete bounded raw packs with
strict physical framing, current exact ordinary staged result and explicit
intent leafs. It does not reproduce every native semantic verifier; it
does not authorize mutating compaction. The next Blood implementation
should share existing verified package APIs, not create divergent
canonical parser copies. Production compaction remains blocked on
retention pin/GC/compatibility contract and crash/fault qualification.
