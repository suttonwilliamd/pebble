# Native nested regular restore, existing anchored parent directories (Linux)

Separate extension of the qualified single-root-leaf restore candidate;
prior source modules frozen. Only synthetic disposable repositories.
Exact original Go v4 restore journal on pinned commit
b27e8fbd38d37e4f79c57dc45133321165f36f6e:
internal/repository/{restore.go,checkout.go,transaction.go,directories.go,
preimage.go,journal_recovery.go,transaction_posix.go}. No production
qualification or actual user repo mutation.

**Narrow:** existing committed HEAD and valid staging-v1 index; one nested
regular leaf, every ASCII portable path component, depth <=64. Existing
ordinary parent directories required; no symlink original/target or
ancestor, no missing parent creation, no parent removal or file/directory
transitions, no whole-tree restore, checkout v5 or general reconciliation.
Leaf itself can be absent (install exact selected source) or selected
tracked deletion (retain original, no target). Foreign differing untracked
file refuses. Exact selected staged/HEAD union and immutable historical
source. Source, HEAD/ref/index/capability/object storage unchanged; only
selected synthetic working leaf and private recovery metadata mutate.

## Build / reproduce

Root adds nested-restore workspace member, not edited here. Local format and
staging dependencies require allow_ffi true; native symbols renameat2 and
symlinkat inherited from the narrow shared physical helper copy (this
extension explicitly refuses symlinks). Synthetic Go fixture only.

```sh
# Activate Blood 0.0.26 and native Clang 19.
cd nested-restore
blood check pebble_nestedrestore
blood test pebble_nestedrestore
blood lint pebble_nestedrestore
blood build --release pebble.nestedrestore.main -o pebble-nestedrestore
# Activate Go 1.24.4 and use pinned source.
mkdir -p .verify-workspace/go-helper
cp -a /path/to/pinned/pebble-source/. .verify-workspace/go-helper/
cp testdata/go_nested_helper_test.go .verify-workspace/go-helper/internal/repository/blood_nested_helper_test.go
(cd .verify-workspace/go-helper && go test -c -o ../../go-nested-restore-helper ./internal/repository)
python3 test_integration.py --blood ./pebble-nestedrestore \
  --go /path/to/pinned/go/pebble --helper ./go-nested-restore-helper
```

Independent Blood workspace: copy package *.blood and sibling format,
staging, ingest *.blood into matching children of .verify-workspace;
manifest `Workspace {members:["nested-restore","format","staging","ingest"]}`.
Build isolated member with output ../../pebble-nestedrestore. The custom
Go test helper is copied only into a disposable pinned source copy; it
invokes actual original Go Repository.RestoreFromContext and interrupts
its actual fault seam via os.Exit(73), not a synthetic journal generator.

```
pebble-nestedrestore restore <repo> <revision> <nested-regular-path>
pebble-nestedrestore recover <repo>
```

Optional --fail=stage or --pause=stage only synthetic qualification.

## Anchored parent extension

The same exact Go v4 journal, backup before-000000, target new-000000,
retained old-000000, checksummed install move ticket and phase ordering
as single-restore. See its README for full primitive semantics. In addition:

- Before preparation, walk every literal parent component below anchored
  root using raw bounded exact-name/alias check, lstat and no-follow ordinary
  directory open. Validate descriptor identity against named path, retain
  actual Go POSIX dev:ino identity for each prefix. Never create or remove
  any parent directory. Verify target/current/index trees do not require
  ancestor leaf or descendant transitions at selected path.
- Journal Directories is actual non-null shallow ordered array:
  {"Path":"outer","Identity":"<dev:ino>","Staged":false,"Remove":false},
  then each deeper prefix. No Absent field or staged/removed slots.
  Identity exact Go hex format. Canonical JSON byte equality on recovery
  rejects alternative record shapes, unknown fields, wrong version,
  directory modes and malformed/unsupported records. Pin RootIdentity and
  exact full directory list (path spelling, count/order, device/inode).
- Keep held final parent descriptor, reopen from pinned root and verify every
  ancestor identity **before retain/install/completion**, and compare final
  opened directory to held descriptor. Moves use anchored parent-relative
  selected basename (not a pathname through root). Retain/install both
  parent and journal dir fsync; settle verifies/syncs every existing
  ancestor and root/meta/journal directories; recheck final exact slots,
  immutable intent/ticket and all ancestor identities after final fault
  hook before retirement.
- If any parent is replaced, missing, aliased or symlink, never touch the
  replacement path. Preserve independently backed-up dirty preimage and
  current/retained/staged slots and active journal; exact native recovery
  refuses changed/unsupported parent. External later leaf edit likewise
  refuses journal retirement. Actual original Go broader reconciliation
  remains alternative; native reconciliation receipts not implemented.

Use Go-compatible worktree.guard then write.guard once. Actual immutable
history and staged index/head/ref snapshots rechecked across phases. Visible
journal only after durable preimages, staged targets and private directory;
original atomically retained before installation; no-clobber rename never
overwrites untracked or foreign target. Existing regular mode preserves
preimage permission bits, target mode 0644/0755 with exact content. Stage
file fd sync and readback verified identity; working target fsync and
namespace sync. HEAD logically unchanged and its exact descriptor/namespace
reaffirmed. Retire whole active journal to unique worktree-completed-*
after coherent state and all barriers; no recursive removal of retired
private backups in this prototype.

Status 1 before public journal, status 3 potential active/uncertain
transaction; after journal or directory replacement always use exact
recovery inspection rather than guessing. Ordinary errors may leave
invisible private stage/retired debris. Native recover accepts only coherent
existing-parent v4 journals and exact before/retained/installed states.
Arbitrary hostile post-check parent renames are outside cooperating lock/
anchored check guarantee; physical user bytes are never intentionally
unlinked or destructively overwritten by this prototype. Actual journal
and device power-loss qualification still missing.

## Verified

Blood check, one native identity test, zero lint findings, release build.
**49 disposable transactions passed** with exact original Go v4 nested
directory list and native coherent retry:

- Actual Go fixture commits historical/current versions, stage A and change
  working B, unrelated C. Native restore exact historical binary bytes and
  executable mode; staging index, HEAD/ref/object bytes, untracked C and
  existing parent dirs preserved. Go fsck/status pass.
- Faults before visible journal preserve working copy; exact journal,
  independent preimage, staged/retained/installed transitions, atomic
  move ticket, final namespace, HEAD and retirement fault seams. SIGKILL
  and native retry. Missing tracked leaf installed; historical selected
  deletion leaves parents intact.
- Actual pinned Go recover consumes Blood-authored v4 nested journals at
  four journal/retain/install/head publication phases. Actual pinned Go
  RestoreFromContext process helper emits nested journals interrupted at
  same four phases; Blood exact recovery succeeds. Directory list and
  every native identity checked independently against stat.
- Missing parent, ancestor symlink, ancestor case alias, target symlink
  and directory transition blocked. External noncooperating replacement
  of parent at retain/install/completion explicitly detects mismatch;
  foreign replacement bytes preserved, active independent original backup
  and journal retained, subsequent native retry fails closed.
- Both persistent guards contend, actual Go add blocked while operation
  active, concurrent native recovery excluded. Late working edit and bad
  intent/preimage refuse recovery and preserve journal.

Future: v5 checkout branch switch with changed-path scope and guarded HEAD
pins, whole-tree/multi-path transactions, directory transitions, literal
nested symlink restoration, Go reconciliation/receipt protocol and retained
debris cleanup, production durability/security audit and cross-platform
port. Do not operate real repos. No upstream pushes.
