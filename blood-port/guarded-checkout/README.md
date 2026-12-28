# Native guarded branch checkout, exact Go v5 journal (Linux, narrow)

Independent candidate extending qualified single-restore's journal
primitives. Pinned Go b27e8fbd38d37e4f79c57dc45133321165f36f6e:
internal/repository/{checkout.go,checkout_scope.go,index.go,transaction.go,
journal_recovery.go,transaction_test.go}. Only synthetic disposable
repositories. No actual user repo, prior frozen module, or measured binary
changes. Not production-qualified checkout or full reconciliation.

## Scope and exact policy

Existing committed HEAD and existing target branch, staging-v1 enabled and
verified index. Support two cases only:
1. Identical committed **tree** (even distinct commit IDs): no changed
   files or directories, switch symbolic HEAD; all working bytes, dirty
   tracked edits, missing files, and untracked content untouched.
2. Exactly one changed root-level ASCII portable regular file present in
   both trees. Existing working leaf must be regular and exactly match
   before-entry bytes/hash/executable mode; edited/deleted tracked file
   refuses. Clean original backed up and retained, validated target
   installed. If two distinct canonical manifests describe same actual
   content/mode, Keep can adopt existing identical live inode. Unrelated
   dirty tracked/untracked content is not enumerated or touched.

Refuse additions/deletions, multi-path changes, nested changes, symlinks/
directories and directory/alias collisions, unborn/invalid branch,
unsupported marker, malformed/stale staging index or pending journal.
Shared original loose and raw packed graph readers verified; no physical
object/index/catalog publication or deletion. No new commit construction.

Go staging policy: compare effective staged tree to current committed
tree. Substantive staged differences block checkout, even identical target
tree; neutral, staged tree exactly equal to current, and consumed prepared
Next (current==Next) may proceed. Before worktree journal publication, write
canonical neutral index if not already neutral (actual atomic metadata
replacement and barrier). Already neutral is freshly reaffirmed rather
than rewritten; no semantic change. If cleanup interrupted, exact old or
neutral semantically clean state valid; no HEAD/worktree changes before
journal. Preserve any real staged content. This narrower candidate requires
staging-v1; original Go also supports no staging capability.

## Build / verify

Root adds guarded-checkout workspace member (not edited here).
Isolated workspace `Workspace {members:["guarded-checkout","format","staging","ingest"]}`;
copy package and sibling format/staging/ingest .blood files into
.verify-workspace children. Local deps allow_ffi true. Native Linux
renameat2 FFI; raw symlinkat helper retained from restore code but
this checkout candidate rejects changed symlink leaves.

```sh
 # Activate the pinned Blood 0.0.26 toolchain first.
cd guarded-checkout
blood check pebble_guardedcheckout
blood test pebble_guardedcheckout
blood lint pebble_guardedcheckout
blood build --release pebble.guardedcheckout.main -o pebble-guardedcheckout

# Reuse actual pinned Go test helper and constructor from previous modules:
# single-restore README: build go-restore-helper via original Go repository
# tests in disposable pinned copy, includes TestWorktreeProcessHelper.
# commit-intent README: build go-commit-oracle via actual Store.CreateCommit.
python3 test_integration.py --blood ./pebble-guardedcheckout \
  --go /path/to/pinned/go/pebble \
  --helper ../single-restore/go-restore-helper \
  --oracle ../commit-intent/go-commit-oracle \
  --pack ../pack-writer/pebble-packwriter
```

For isolated member build output ../../pebble-guardedcheckout. Test helper
and oracle run only on disposable fixtures. Python imports sibling
durability fixture helpers.

```
pebble-guardedcheckout checkout <repo> <branch>
pebble-guardedcheckout recover <repo>
```

Optional test-only --fail=<stage> / --pause=<stage> fault hooks.
Native recovery accepts coherent exact Go v5 journal for scope above;
refuses external later edits, malformed/tampered or broader/legacy journal,
repair/reconciliation state, changed branch pins. Leave active journal and
all evidence for verified original Go recovery/inspection, never guess.

## Transaction

Persistent Go-compatible worktree.guard then write.guard acquired once,
legacy locks and existing active journal refused for new checkout. Anchored
no-follow root/meta/objects/refs pins; both persistent lock identities and
actual complete current/target verified ref graphs/catalog, symbolic HEAD,
marker and staging bytes/stat compared through phases. No nested lock
wrappers. Determine exact changed committed path set from verified trees;
preflight selected regular leaf if one change, then durably neutralize
semantically clean index. Reverify selected original before move.

Private worktree-stage-* sibling: stage exact validated target bytes,
executable mode 0644/0755 and file fsync+close/readback, original independent
before-000000 preimage (original full permissions, byte/hash/identity checks),
reaffirm original bytes. Same-tree has no working file slots. Exact Go
journal v5 canonical JSON envelope: Kind checkout, RestorePath empty,
RecoveryID, RootIdentity POSIX device:inode hex, BeforeHead/AfterHead,
BeforeID/AfterID, Files null for same tree or one Path/Original/Target/Backup/
Keep record, Directories null, no RestoreSource/RestoreIndex. Checksum over
exact Intent bytes and canonical encoding checked on recovery; unknown or
noncanonical broader schema rejected. Sync all stage files/dir, atomic
no-clobber publish to fixed active journal and metadata namespace barrier
before any working file mutation.

Retain original via no-clobber rename to old-000000, both namespaces
durable, record exact Go v3 move-install ticket with canonical intent
SHA256, target identity; durably publish before install. Stage to live leaf
no-clobber, sync source and target namespace; exact slot/identity checks
across steps. Matching Keep leaves no staged/retained material. Same-tree
requires no before/new/old/ticket slots. Full namespace settlement and
coherent state before symbolic HEAD publication.

HEAD CAS only if still exact BeforeHead and both verified before/after
refs map to prescribed immutable IDs. Stage new symbolic HEAD bytes
("ref: heads/branch\n"), fd sync and close, recheck both graph/catalog refs,
exact current HEAD/index/marker and active journal/working slot identities,
atomic guarded replacement + metadata namespace sync and visible inode/byte
recheck. If recovery already observes exact AfterHead, reaffirm actual
existing HEAD fd and namespace. Verify actual new current typed ID, both ref
pins and unchanged neutral index and marker. Only then, after final
fault seam and exact state checks, retire active journal by no-clobber
rename to private worktree-completed-* and sync metadata dir. Retired
backup/stage dirs deliberately preserved (no recursive cleanup prototype).

On ordinary prepublication fault old branch/worktree unchanged; index may
already be semantically clean neutral. Status 3 after uncertain visible
journal/head or cleanup, preserve coherent journal until exact completion.
Native recover retries only exact coherent slot state; no automatic
rollback/forced overwrite or re-resolve moving target branch. Arbitrary
hostile post-check changes outside cooperative locks remain out of
guarantee, as do real power-loss/device I/O cases. No timing claims.

## Qualification

Blood check, one native test, zero lint findings and release build.
**71 disposable checkout transactions passed**:
- same-tree switch same commit and different actual Go-created commit with
  same tree, dirty/missing leaves untouched; equal staged snapshot and
  consumed prepared index cleanup, substantive staged differences refusal.
  Clean-index before/visible injected fault preserves working bytes and
  current HEAD with exact old/neutral state.
- single regular replacement with executable-only/byte change; dirty/
  deleted/symlink/directory/alias changed leaf rejected; unrelated dirty
  tracked and untracked survive. Actual Go fsck/status and verified
  unchanged refs/objects/store bytes; raw packed fixture actual Go fsck
  passes and pack files retain bytes/inodes.
- exact empty/one-file Go v5 journal verified, actual Go Recover consumes
  Blood-authored same-tree and replacement journals. Reverse actual Go
  TestWorktreeProcessHelper yields journals at journal/retain/install/
  head publication, Blood native coherent recovery passes.
- native prepublish stage failures, postjournal retain/install/ticket,
  namespace and HEAD write/sync/close/before/visible/published, retirement
  errors, process SIGKILL before/after retain/install/head all tested.
  Original preimage independent and exact; no duplicate/partial branch
  mutation on refusal. Both persistent guards and Go competing checkout
  excluded; foreign leaf edits before retain, HEAD or completion,
  and changed target branch detected with current foreign bytes and
  journal retained.

Next: broaden same verified journal protocol to multi-path add/delete,
nested regular/symlink changing paths and actual directory transitions;
share transaction primitives, actual Go reconciliation receipt protocol,
robust cleanup, cross-platform and production durability qualification.
Do not operate user repos. No upstream pushes.
