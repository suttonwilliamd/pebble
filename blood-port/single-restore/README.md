# Native single-root-leaf restore, exact Go v4 journal (Linux prototype)

Independent, deliberately narrow actual restore/recovery candidate. **Only
synthetic disposable repositories**. Pinned original Go source
b27e8fbd38d37e4f79c57dc45133321165f36f6e:
internal/repository/{restore.go,transaction.go,checkout.go,preimage.go,
journal_recovery.go,transaction_posix.go,revision_test.go,reconciliation.go}.
No shared module changes, actual user data or upstream branch mutation.
Not production-ready, not full checkout, restore, or reconciliation.

## Scope

Existing committed HEAD and valid staging-v1 index, explicit single root-level
ASCII portable leaf (letters/digits/dot/dash/underscore), regular or literal
POSIX symlink. No nested paths, directory transitions, empty root branch,
legacy journal versions, whole-tree restore, source/current tree descendants
at that selection, compressed/mixed writer mutation, or unsupported
Windows drive/backslash ambiguous symlink targets. Shared verified reader
can validate immutable loose/packed history; this writer never modifies
stored objects, refs, marker, logical HEAD or staging index. Actual Go v4
journal with exact immutable source ID and active staged tree if present.
Untracked existing different content refuses; identical source-only
untracked may be Keep; tracked dirty regular/link backed up; missing
tracked leaf can be created and historical target absence can delete only
selected known tracked path. Already absent target no-op.

## Build / reproduce

```sh
# Activate Blood 0.0.26 and native Clang 19.
cd single-restore
blood check pebble_singlerestore
blood test pebble_singlerestore
blood lint pebble_singlerestore
blood build --release pebble.singlerestore.main -o pebble-singlerestore
# Activate Go 1.24.4 and use pinned source.
mkdir -p .verify-workspace/go-helper
cp -a /path/to/pinned/pebble-source/. .verify-workspace/go-helper/
(cd .verify-workspace/go-helper && go test -c -o ../../go-restore-helper ./internal/repository)
python3 test_integration.py --blood ./pebble-singlerestore \
  --go /path/to/pinned/go/pebble --helper ./go-restore-helper
```

Root integrates single-restore member. Isolated verification workspace
manifest `Workspace {members:["single-restore","format","staging","ingest"]}`;
copy member source files into adjacent .verify-workspace children, build
isolated member with output ../../pebble-singlerestore. Local dependencies
allow_ffi true, explicit Linux renameat2 and raw symlinkat symbols. Go helper
is actual pinned original repository TestRevisionRestoreProcessHelper
compiled in disposable source copy; its environment selects test-only repo,
historical source and process-kill phase. No Go helper source changes.

```
pebble-singlerestore restore <repo> <revision> <single-root-leaf>
pebble-singlerestore recover <repo>
```

Optional --fail=stage / --pause=stage synthetic fault hooks only. Recovery
requires extant coherent exact supported Go v4 journal; native recovery
does not attempt general conflict reconciliation. On external later edit,
malformed/incomplete journal, unsupported path/state, fail closed
preserving journal and files for original Go recovery/inspection.

## Exact journal + transaction

Acquire persistent Go-compatible worktree.guard first (legacy worktree.lock
refused), then write.guard. Anchor no-follow root/meta/refs/object dirs, pin
both lock identities. Read exact verified HEAD/ref/index/marker and source
commit. Verify canonical portable tree and whole graph; freeze exact restore
selection (HEAD plus active staged tree union and source leaf). Reject
directory/ancestor transitions and aliases, untracked differing original,
special types. Read literal working regular/link bytes to bounded memory
(64 MiB per file), stat, content hash and executable/symlink type; source
manifest page/chunk lengths and full SHA-256 verified. Never dereference
symbolic links (raw byte target via CStr; reject NUL or Windows ambiguity).

Prepare private worktree-stage-* in metadata directory. Independently copy
dirty original into before-000000, content/type and original regular
permission bits; fsync and recheck exact inode/content. Stage target in
new-000000 (0644/0755 or raw link); fsync exact regular descriptor, for
symlink sync namespace, close and readback exact inode/bytes. Reaffirm
original file or link parent. Write exact Go v4 intent.json: Version,
canonical JSON Intent and SHA256, RecoveryID, RootIdentity "%x:%x" dev/ino,
Kind restore, RestorePath, same BeforeHead/AfterHead and BeforeID/AfterID,
Files Original/Target/Backup/Keep, Directories null, RestoreSource and
optional RestoreIndex. FileImage exactly identity, size, digest byte array,
executable, symlink, DirectoryLink false on POSIX, modified nanoseconds.
Parser reconstructs canonical complete JSON and requires exact byte
equality; that checks supported version, checksum, field layout, known
members and rejects noncanonical/unsupported JSON. No alternative journal.

Sync private directory, validate complete staged/preimage slots, recheck
actual original and pinned HEAD/index/refs/dirs/locks, publish private dir
to fixed worktree-journal atomically no-clobber, sync metadata dir **before
working leaf mutation**. Retain original with atomic no-clobber rename
root leaf -> old-000000, sync both root and journal dirs. Before install
write exact Go version-3 move-install-000000.json with SHA256 of canonical
intent, Stage install, Index 0, target identity, using durable atomic
ticket publication; verify ticket. Move staged target to absent root leaf
no-clobber and sync both namespaces. Deletion retains original but installs
no target. Keep neither moves nor stages. POSIX raw symlink original/target
preserved without dereference. Verify exact coherent state, settle root,
journal and meta dirs, pin unchanged HEAD/index/cat, freshly fsync exact
existing HEAD descriptor and meta namespace. Go itself may rewrite
unchanged symbolic HEAD; this prototype preserves its exact bytes/inode and
reaffirms actual durability. Recheck all slots/intent/ticket after final
fault seam, then atomically retire journal to unique private
worktree-completed-* and sync metadata directory. No recursive removal in
this prototype; retired private backup/stage directories remain as
discoverable debris (cost/privacy consideration for production cleanup).
No live destination overwrite; only absent destination no-clobber install.

Native retry recognizes exact pre-retain, retained, installed/complete
slot states by physical identity/type/hash/mtime. Original independent
backup and exact immutable journal must agree. A later external edit,
changed/tampered/missing slot or corrupt ticket refuses, leaves all
evidence, does not reconcile or retire. Actual pinned Go can consume
coherent Blood v4 state or apply its broader reconciliation; native
reconciliation receipts still unimplemented. Status 1 protocol error before
visible new journal, status 3 uncertainty/active journal after visibility.
Inspect actual state after failure; do not assume old file won. Ordinary
prepublication failure may leave invisible private stage but no public
worktree change; abrupt kill can leave hidden temps/retired dirs. No unsafe
cleanups.

Cooperating guards and descriptor pins detect tested seam changes; no hostile
arbitrary post-check rename/content/race guarantee, bind-mount aliases,
true device I/O/power-loss or production qualification. Recovery of legacy,
noncanonical JSON, directory journals, repair.json/receipt and general
reconciliation is outside scope; preserve and use original Go. This
candidate design intentionally refuses broad directory/checkout transactions.

## Verified

Blood check, one POSIX identity test, zero lint, release build.
**43 disposable single-leaf restore transactions pass**:
- actual pinned Go fixture commits historical/current, staged A vs dirty B,
  unrelated untracked C. Native restores exact historical binary bytes and
  executable mode, preserves staged index, HEAD/ref/object bytes and
  untracked C; Go fsck/status pass.
- native faults before journal preserve live bytes; exact durable v4
  journal/preimage and move-ticket states across retain/install/head/final
  sync and process kill. Coherent native retry preserves one exact operation.
  Missing tracked leaf install, historical selected deletion, raw nonUTF8
  symlink target/dirty raw symlink preimage and outside sentinel verified.
- Pinned actual Go recover consumes Blood-authored journals at journal,
  retain, install, HEAD publication seams. Reverse actual Go
  TestRevisionRestoreProcessHelper process kill produces four original Go
  journals, Blood coherent retry succeeds. Exact old Go wire and inode
  identity validation exercised, not just synthetic matching parser.
- both flock guards block native writer, Go add blocked during active
  transaction. Invalid alias/directory/unsafe path refused. Later edit at
  completion seam refuses retirement; external edit/tampered journal/
  preimage retains active journal and prior/foreign content. No stage or
  index mutation on restore.

Next: nested anchored parent paths with exact journal directory identities,
retained-directory transitions and full v5 checkout, Go reconciliation
receipt protocol, multi-path/multiple roots, durable cleanup, verified
real storage fault outcomes and cross-platform support. Keep original Go
and backups. No GitHub pushes.
