# Native guarded branch checkout, exact Go v5 journal (Linux, bounded)

Independent bounded extension of the qualified guarded same-tree and
single-root-leaf checkout. Pinned original Go
b27e8fbd38d37e4f79c57dc45133321165f36f6e,
internal/repository/{checkout.go,checkout_scope.go,index.go,transaction.go,
journal_recovery.go,preimage.go,reconciliation.go}. Qualified only with
disposable synthetic repositories, not a production checkout/reconciliation
implementation. No upstream Go code changes; all Go fault/oracle
constructors below are test-only.

## Scope

Committed existing HEAD and existing **short** target branch name,
verified staging-v1 index. Two supported cases:

1. Identical canonical committed tree (even distinct commit IDs): switch
   symbolic HEAD without touching working files; dirty tracked, missing
   files and untracked content untouched.
2. Up to 32 changed root-level ASCII portable regular leaves present in
   both trees. Each live original is present, regular, matches exact
   before-entry raw content and executable bit, and the complete before
   and target manifest closure validates. Each file is at most 64 MiB,
   combined sum of original + target bytes at most 128 MiB. These are
   logical materialization bounds, not a peak RSS assertion. Every
   original must preflight clean before any index/journal mutation.
   Independent backups preserve original byte content and POSIX
   permissions; targets materialize 0644 or 0755 as in Go. Canonically
   different manifests with the same exact raw content/mode may Keep
   an existing live inode, with no move slots. Unrelated dirty tracked,
   untracked and hardlinked working data remains untouched.

Refuse additions/deletions, nested changed paths, changed symlinks or
directories, unsupported case aliases/path collisions, foreign
live data, >32 changed leaves, oversized combined closure, unborn HEAD,
tag/detached/revision checkout, unsupported marker, malformed index,
pending journal or real staged changes. No repository history object,
ref, pack/index/catalog mutation or deletion, branch creation, or
implicit worktree change outside selected paths. Semantically equal
staged/committed tree or consumed prepared state may be normalized to
canonical neutral before journal, with exact durable CAS; already neutral
is freshly reaffirmed. Original Go additionally supports broader
cases; no claim of general parity.

## Guarded transaction and recovery

Existing persistent worktree.guard then write.guard order retained,
anchored no-follow root/meta/objects/refs pins, symbolic HEAD, branch
catalog/verified complete graph, marker, index bytes/stat checked at
each mutation boundary. All selected originals and target manifests
preflight before neutralizing the logically clean index or publishing
journal. Materialize each manifest through the already-qualified
integrated operation-local verified reader (full physical pack scans
at beginning/end, exact every object digest/header/stamp and duplicate
checks, no cross-transaction cache).

Private worktree-stage-* directory: for each sorted changed path,
write/sync/read back exact target and independent backup, reaffirm
original content. Full selected state rechecked before atomic journal
noreplace rename and metadata directory sync. Exact original Go v5
canonical intent JSON, Files null for same-tree or sorted array of
Path/Original/Target/optional Backup/Keep, null Directories. Intent
checksum canonical SHA-256. Every file has stable zero-based slot names
before-000000, new-000000, old-000000, etc. Exact original Go v3
move-install-%06d.json ticket binds full intent SHA, Stage install,
Index and exact target filesystem identity. Native accepts original Go's
optional private paths/ probe directory only when it is an ordinary
directory containing exactly the intended zero-length root-leaf probe
files, and no symlinks/foreign entries. Native-produced journals need
not include this harmless probe.

All sorted originals are retained before **any** target install, as in
original Go; all sorted installs follow. Keep files do not move.
Every before/retained/staged/live slot identity, content, mode,
timestamp, ticket and full journal checksum rechecked for **all**
selected paths before each namespace move, after issuing the durable
install ticket, before namespace settlement and HEAD publication,
and before journal retirement. Only coherent retain/install prefix
states may resume: reject installs before all originals retained and
misindexed, missing, conflicting or premature tickets. Every rename is
atomic no-clobber, preserves source on conflict, and is followed by source
and destination directory durability barriers. Exact symbolic HEAD
CAS/reaffirm only after every replacement settled; final recheck before
moving the active journal to private completed archive, fsync metadata
namespace. No claim that several working paths appear atomically in
one filesystem operation. Journal is the explicit recoverable transaction
boundary, keeping original versions in independent before/retained slots.

On external edit, branch/marker/index change, corrupt preimage/object/
ticket, unexpected slot type, broader journal or active repair record,
native recovery refuses, leaving every version and active journal for
inspection. It does not perform original Go's general conflict
reconciliation or guess a new intent. Independent original Go can
explicitly abort/reconcile a native-authored v5 on a disposable
fixture, preserving later foreign file and original archive and restoring
absent unaffected originals, HEAD BeforeHead. Go CLI reports "Aborted
checkout; requested operation was NOT completed" even with status 0.
That is explicitly invoked external behavior, not native automatic
fallback.

Advisory cooperating writer locks and exact ownership/content checks,
not an atomic hostile filesystem snapshot against arbitrary external
rename races. Native refuses at observed inconsistent boundaries while
preserving all known versions. Private completed/archive cleanup and
reconciliation/GC remain outside this candidate.

## Build and qualification

Pin Blood 0.0.26 / Clang 19. Integrated workspace includes all
eleven public native helpers. From source root:

```sh
blood check --all-errors
blood lint pebble_guardedcheckout
blood test pebble_guardedcheckout --engine native
(cd guarded-checkout && blood build --release -o pebble-guardedcheckout)
(cd public-cli && blood build --release -o pebble-blood)
```

Direct command also remains supported:

```text
pebble-guardedcheckout checkout <repo> <existing-short-branch>
pebble-guardedcheckout recover <repo>
pebble-blood checkout <repo> <existing-short-branch>
pebble-blood recover-checkout <repo>
```

Only test-only --fail=stage or --pause=stage; indexed file boundaries use
six-digit zero-based slot suffix, e.g. --fail=install-published-000001.
Legacy unsuffixed hooks still work. Never use test faults on real data.
Existing public explicit v4 recovery commands are unchanged, and cannot
recover v5 checkout; recover-checkout cannot consume a v4 journal.

### Original Go test helpers

Build original Go executable from the exact pinned Go source above.
The previous single-restore README contains directions for the existing
TestWorktreeProcessHelper, commit oracle and pack fixture tests. For the
new occurrence-specific fault and mixed Keep constructor, copy the
provided Go test-only helper into a disposable pinned source checkout
(not production source):

```sh
cp guarded-checkout/testdata/go_multifile_helper_test.go \
  /path/to/pinned/go-source/internal/repository/blood_multifile_helper_test.go
(cd /path/to/pinned/go-source && go test -c \
  -o /path/to/go-multifile-helper ./internal/repository)
python3 guarded-checkout/test_multifile.py --go /path/to/old-go-pebble \
  --go-multifile-helper /path/to/go-multifile-helper \
  --report guarded-checkout/multifile-results.json
```

The helper invokes original Go Repository.Checkout/Recover and original
store constructors on disposable test fixtures; it does not simulate
a journal or alter checkout code, and is never packaged as a native
runtime dependency. Build matching native helpers before running the
public tests. Existing standalone guarded-checkout/test_integration.py
and public-cli/test_integration.py/test_checkout.py remain in place
with their documented pinned Go helpers.

Qualification: existing 71/71 helper, 44/44 public CLI, 46/46 public
checkout regressions (clean multi-path changed from previously
unsupported to supported; unsafe mixed changes still refused).
New 138/138 public-native multi-file tests: actual native raw-packed
histories; three regular replacements, exact modes/bytes/inodes and
unchanged unrelated dirty/untracked/hardlink content; thirty indexed
retain/install/ticket failure seams with exact native recovery;
reciprocal actual Go v5 recovery at journal, first/middle/last retain
and install, HEAD boundaries; process kills; foreign edit/no-clobber,
concurrency, wrong slot/preimage/intent/ticket rejection; explicit Go
aborted recovery archive preserving all versions; actual Go-constructed
same-content/different-manifest mixed Keep plus two replacements, both
recovery directions; 32 path limit accepts and 33 refuses. Two native
unit tests incl exact aggregate boundary/overflow arithmetic, zero
lint, full combined workspace check. No timing claims.

Next qualified extension: nested existing-parent, directory and
add/delete transitions; general reconciliation, remote, merges,
portable non-Linux behavior, physical power-loss tests remain separate.
