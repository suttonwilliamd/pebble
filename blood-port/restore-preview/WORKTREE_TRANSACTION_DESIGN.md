# Guarded worktree transaction: design-only next milestone

Based on original Go b27e8fbd38d37e4f79c57dc45133321165f36f6e
internal/repository/checkout.go, checkout_scope.go, restore.go,
restore_preview.go, transaction.go, directories.go, preimage.go,
reconciliation.go, recovery_sources.go and transaction_test.go. No implementation
of live worktree writes in this milestone.

## Prerequisites and exact selection

Acquire persistent worktree.guard first (reject legacy worktree.lock).
Normal checkout/restore requires no existing worktree-journal, recover is
the only entry permitted to consume one. Under worktree guard re-pin HEAD,
before/after refs, verified immutable source and staged index. Store-level
guard acquired second where required, no nested independently locking
wrappers. Checkout journal version 5 scopes exactly changed committed
entries, not whole tree. Restore version 4 freezes explicit source commit and
optional active staged tree ID; selected paths = union of HEAD and index
tracked selection, plus source target selection; never re-resolve moving
branch name or later index during recovery. Go older journals v1-3 read
compatibility is a separate qualification requirement. Checkout blocks
substantive staged changes, may durably neutralize verified clean index;
restore leaves HEAD/index semantics unchanged. Never sweep unrelated edits.

Current preview implements conservative observation only. Before mutation
implement Go's directory transition planning: file→directory and directory→
file including tracked children, exact no-follow blocking ancestor detection,
empty directory retirement, untracked-child refusal; portable path and
case/normalization alias preflight on actual filesystem; verify working
image identity, size/hash, executable and literal symlink mode/target,
timestamps. Preserve matching source-only/untracked files as Keep; never
overwrite/delete untracked differing content, later edits or external
foreign objects. Include all selected path ownership stamps, not just
content digest, and explicitly preserve dirty originals for restore.

## Exact immutable journal and progress

Go creates private mode-controlled worktree-stage-<random> sibling of
.pebble/worktree-journal. Stage validated targets in new-%06d slots;
original/preimage byte copies in before-%06d slots, original file image
metadata always captured (identity, size, SHA-256, executable, symlink,
directory link, modified). Fsync dirty original before journal; backup
preserves bytes even when not in object store. Plan file list sorted by
path, exact BeforeHead/AfterHead/BeforeID/AfterID, RestorePath,
RestoreSource/RestoreIndex, RootIdentity, RecoveryID, Kind, Files
(original/target/backup/Keep) and Directories (Path, Identity, Staged,
Remove, Absent). Go journalEnvelope contains Version, exact JSON Intent
raw bytes, SHA256 over Intent. Bound 64MiB; strict JSON rejects unknown
fields/trailing data, validate versions and full immutable graph/selection.
Filesystem identities use original native POSIX encoding; do not invent
compatible-looking IDs. Validate plan with pinned actual Go parser/writer
oracle before a native Blood journal can be claimed readable by Go.

Stage all targets, directories and preimages, verify path identities,
permission preconditions, full intent and private journal contents. Sync
every stage file/directory and atomically publish private dir to fixed
worktree-journal no-clobber, sync metadata namespace **before touching
working leaves**. Any uncertainty after journal rename preserves journal
and requires recovery; missing intent inside existing journal is
corruption, never treat as clean completion.

Progress derives from exact identities/location in immutable slots plus
Go's move records: retain originals no-clobber to old-%06d before any
directory transition, retire only verified empty directories deepest first
to old-dir-%06d, create staged dirs shallowest first from dir-%06d, install
only verified target images from new-%06d. Record move ownership before
directory and install operations using original Go receipt grammar;
recheck actual parent filesystem identities and item identities at each
anchored no-follow rename, sync source and target directory namespaces.
Never unlink dirty original or directly overwrite live destination.
Retain old and target evidence until entire journal is settled.
Inspect journal before/after each phase, exact presence combinations and
stat/content checks distinguish move completion from external modification.

Settle working-tree files and namespaces, verify complete intended state,
then symbolic HEAD compare-and-swap BeforeHead→AfterHead with pinned
BeforeID/AfterID verified refs and exact journal state; restore uses same
head and no index mutation. Reaffirm identical retry via durable HEAD
metadata writer. Only after acknowledged namespace and HEAD completion,
atomically retire journal to worktree-completed-* and sync .pebble;
cleanup only owned retained slots and never infer completion merely from
missing private file.

## Recovery and reconciliation

Acquire recovery worktree guard path, parse and validate exact journal
including immutable source and current history/index relation. If states
match expected moves, resume idempotently. If external version changed,
never overwrite it or blindly resume. Go produces durable repair.json
and recovery versions/restores with identity pins; preserves original,
dirty later and requested versions and any ambiguous state; attempts
canonical restoration only where ownership proves safe, otherwise stores
recoverable versions and durable receipt. Return explicit aborted-and-
reconciled outcome, not requested checkout success. Mirror Go's
RecoveryAbortedError and discoverable receipts, including completed
recovery archives on restart. Full reconciliation protocol and receipt
wire need independent compatibility work before full live transaction.

## Required qualification gates

- Actual Go-vs-Blood plan and exact journal JSON/parser fixture differential,
  pinned schema versions 4/5 (older compatibility read), complete file/dir
  transitions, current and historical immutable source pins, staged-only
  restore deletions, unchanged checkout paths and unrelated working edits.
- Empty dir/file/dir-link transitions, nested paths, case/Unicode
  normalization alias targets and ancestors, raw-byte/absolute/dangling
  link literal semantics, invalid/special paths, permissions and protected
  ancestor/no-follow, untracked same/different, later edits and deletes.
- Verify full physical graph bytes before journal, executable identity,
  source preimage backup ownership, immutable journal checksum tampering,
  oversized/unknown fields, stale HEAD and changed branch/index, legacy
  guards/recovery journal and malformed slot names; fail closed.
- Inject original boundary names prepare-file, stage-sync, journal-publish,
  journal-published; retain, retain-directory, directory, install, and each
  -anchored / -rename / -renamed / -barrier / -published move by identity;
  namespace-sync, head, head-published, journal retirement and recovery
  repair-plan / repair-plan-published / restore-barrier / repair-head /
  repair-head-published / repair-publish. Test both control-flow faults
  and real process termination at each boundary; restart through both
  original Go and Blood readers if claiming compatibility.
- Assert no dirty bytes lost across later edits, deleted or replaced
  original/target/parent, foreign files/directories/names immediately before
  and after staged move, ref/HEAD pin races and lock competition. Never
  replace a different inode/path or delete untracked children. If ownership
  lost, explicit preserve/refuse or reconciled-abort, discoverable receipt.
- Full unchanged content and successful restore/checkout through pinned
  original Go status/fsck/history, executable and raw literal link targets;
  exact working bytes/modes and before/after HEAD/index and immutable
  object snapshots. No claim of power-loss qualification from SIGKILL.

Only after the real guarded journal writer and recovery pass these gates
on disposable fixtures may a later integration permit live worktree
modification. This milestone's external exporter never invokes a write
path against source.
