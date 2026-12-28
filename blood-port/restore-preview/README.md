# Read-only checkout/restore preview and external reconstruction

Independent native Blood milestone toward safe worktree transactions.
Pinned Go b27e8fbd38d37e4f79c57dc45133321165f36f6e:
internal/repository/{checkout.go,checkout_scope.go,restore.go,restore_preview.go,
paths.go,transaction.go}. Existing modules unchanged. **No mutation of source
worktree, index, HEAD, refs or store.** Reconstruction writes only into an
explicit existing empty **external disposable** output; no actual user
repository was touched. This is not checkout, restore, recovery or a
production-qualified export tool.

## Build and reproduce

The common workspace includes restore-preview. Isolated
workspace manifest: `Workspace {members:["restore-preview","format","staging","ingest"]}`.
Copy this package's .blood files and the sibling format, staging, ingest
.blood files into matching .verify-workspace children.

```sh
# Activate Blood 0.0.26 and native Clang 19.
cd restore-preview
blood check pebble_restorepreview
blood test pebble_restorepreview
blood lint pebble_restorepreview
blood build --release pebble.restorepreview.main -o pebble-restorepreview
python3 test_integration.py --blood ./pebble-restorepreview \
  --go /path/to/pinned/go/pebble --pack ../pack-writer/pebble-packwriter
```

For isolated build use output ../../pebble-restorepreview. Local dependencies
pv2 and pebble_stageplan with allow_ffi true, explicit Linux raw symlinkat
and renameat2 symbols. Test uses pinned actual Go commands and sibling
durability fixture helpers plus first raw pack writer. No shared module
was modified.

## Commands

```
pebble-restorepreview checkout-plan <repo> <branch>
pebble-restorepreview restore-plan <repo> <revision> <literal-path-or-.>
pebble-restorepreview reconstruct <repo> <revision> <literal-path-or-.> <existing-empty-external-output>
```

Public functions take named PreviewRequest / ReconstructionRequest structs.
Preview emits source typed commit, HEAD/current, literal selection, prior
index fingerprint, observation fingerprint, and rows of action, path,
working size/SHA-256/mode or absence/block, target size/SHA-256/mode or
absence, reason. No worker or writer lock obtained, no mutation; a future
writer must recompute and re-pin under proper guards before applying.
Revision resolves once to exact immutable typed commit. Source and before
tree graph verification and portable path validation required.

Checkout computes only committed path changes; unchanged committed entries
are omitted, unrelated dirty files remain irrelevant. Differing staged
tree blocks checkout (same staged tree has no substantive staged change
but this read-only operation never clears it). For a changed tracked file,
edited/deleted-with-target conflicts are blocked, absent deletion is
unchanged, clean tracked modification/delete planned. New untracked same
content can remain unchanged, differing content blocks. Restore follows
Go's selected known-path union of HEAD plus active staged/prepared tree,
and source-only target entries; consumed Next excluded from active index.
Dirty tracked selected paths can be replaced/deleted; source-only
conflicting untracked files blocked, identical files unchanged, missing
target created. Selection matches literal path/subtree or "."; absent
from source/HEAD/index rejected.

**Conservative deviations:** directory and file/symlink-ancestor transitions
currently report blocked, even where Go's full journal could safely move
an empty or fully tracked directory. No claim of full checkout conflict
enumeration or exact Go fingerprint encoding; this prototype fingerprints
its own deterministic observed row schema. Symlink mode 2/3 both compare
literal link bytes on POSIX, where directory-link metadata cannot be
distinguished without dereferencing. Working-tree leaf byte observations
are bounded at 64 MiB per file, fail closed above limit. Root and source
snapshot checked again before return; no hostile concurrent ABA guarantee.
Missing/unfinished staging/recovery states refused via staging.inspect.

## Safe external reconstruction

- Resolve and verify whole commit/tree/manifest semantic graph through
  existing shared reader; validate all source tree paths (including case
  component and file/directory collisions, reserved portable Windows names).
  For selected leaves, re-read canonical manifest pages/chunks, confirm
  typed lengths and full SHA-256 checksum. Prevalidate all selected images
  in memory before writing any output. Bounded total selected bytes 64 MiB,
  10k selected leaves; per-record reader limits retained. Repeated pack
  scans during reconstruction are not optimized; no speed claim.
- Existing empty output directory only, no-follow anchored descriptor
  traversal, refuse relative "..", source root or any overlapping ancestor/
  descendant, marker-bearing repository ancestor (including other Git/
  Pebble repositories), unsafe symlink directory and nonempty targets.
  Raw cursor checks exact and case-alias spellings and bounded names.
  Newly created directories retain verified inode identity within operation;
  no traversal of installed symlinks.
- Regular file staged with exclusive no-follow mode 0600 temp, complete
  bytes, exact chmod 0644 or 0755, fd sync+close, stat check, no-clobber
  atomic rename, parent namespace sync, readback hash/size/executable mode
  and installed inode check. Directories are 0700 for disposable export,
  not tracked POSIX directory permission restoration (Go trees track no
  directory permissions).
- Literal symlink modes 2 or 3: no NUL, bounded positive raw target bytes,
  native symlinkat via CStr.from_bytes; preserve raw non-UTF-8, relative and
  absolute targets without following them. Exclusive temp symlink, verify
  exact readlink bytes then no-clobber rename and directory barrier, recheck
  literal target. POSIX directory-link flag manifests as symlink, not
  dereferenced directory. **Reading the produced links later may access
  outside output; this tool never dereferences them.**
- Ordinary temp cleanup removes only its own inode. Export failure can
  leave already installed complete files or created empty directories in
  the disposable output; no claim of atomic all-tree export or crash
  rollback, never retry into nonempty output / delete foreign files.
  Root paths and expected directory ownership rechecked, actual hostile
  concurrent parent rename outside root and bind-mount aliases remain
  outside the guarantee. Do not use real repos or valuable destinations.
  Power-loss qualification, hostile namespace race qualification and
  full streaming support remain future work.

## Verified

Blood check, one native path test, zero lint findings, release build.
**36 disposable preview/reconstruction calls passed**. Exact source inode/
mode/mtime/byte snapshots unchanged by every Blood invocation.

- Actual pinned Go init/add/commit/branch then independent Go checkout:
  selected old/new trees match Blood external file bytes including binary
  NUL, empty file, executable-mode-only change, nested files. Actual Go
  restore confirms selected tracked replacement and unrelated dirty content
  preserved. Blood checkout rows correctly differ only for changed paths;
  dirty tracked, missing tracked, untracked different/identical, source-only
  create and staged-only restore deletion, staging conflict tested.
- Exact literal absolute link and non-UTF8 dangling target retained without
  dereferencing; synthetic canonical Go-compatible mode3 directory link
  preserved as raw symlink. Outside sentinel unchanged. Raw complete pack
  fixture built by native first-pack writer, actual Go fsck passes, Blood
  packed preview and reconstruction same old bytes/modes/links.
- Directory-in-way, symlink ancestor, case alias, FIFO block; unsafe
  traversal/absolute/reserved paths and invalid portable source names
  refused; output source overlap (both ways), other repo descendant,
  symlink root and nonempty output refused unchanged. Corrupt immutable
  source chunk rejected before output writes.

## Next guardrail

See WORKTREE_TRANSACTION_DESIGN.md for exact original Go journal semantics
and phased qualification plan. External reconstruction and preview alone
do not authorize writing the actual worktree. Keep Go reference and backups.
No user data/production repository or GitHub upstream mutation.
