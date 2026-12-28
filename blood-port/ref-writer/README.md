# PB-BLD: typed ref CAS and symbolic HEAD writer (Linux prototype)

This isolated Blood package implements native local branch/tag ref publication
and symbolic HEAD compare-and-swap against the original Pebble Go format-2
contract at `b27e8fbd38d37e4f79c57dc45133321165f36f6e`.
Only use synthetic disposable repositories. It is not a working-tree checkout,
commit constructor, staged index update, migration, network protocol or a
production-qualified durable store. It deliberately refuses **all** packed
store namespaces until a verified packed reaffirmation path is integrated.
It never changes any stored object, reference other than the requested ref,
HEAD outside the symbolic HEAD operation, or working-tree/index/capability
bytes. Do not operate on actual user repositories.

Source of truth: Go `internal/storev2/{refs.go,queries.go,graph.go,store.go}`,
persistent writer guard in `internal/processlock`, existing shared Blood
codec, loose graph and read-only refs APIs. Shared workspace unchanged by this
assignment; root integrates package membership.

## Build and reproduce

```
# Activate Blood 0.0.26 with the native Clang 19 toolchain.
cd ref-writer
blood check pebble_refwriter
blood test pebble_refwriter
blood lint pebble_refwriter
blood build --release pebble.refwriter.main -o pebble-refwriter
python3 test_integration.py --blood ./pebble-refwriter \
  --go /path/to/pinned/go/pebble --reader ../format/pv2-codec
```

For isolation, copy `main.blood` / `package.blood` into
`ref-writer/.verify-workspace/ref-writer` and all sibling `format/*.blood` into
`ref-writer/.verify-workspace/format`. The independent workspace manifest is
`Workspace { members: ["ref-writer", "format"] }`. Build from the isolated
package with `blood build --release pebble.refwriter.main -o ../../pebble-refwriter`.
Package dependency needs `allow_ffi:true`; only explicit additional native
FFI symbol is Linux `renameat2`. Python fixture helper import is from existing
`../durability/test_integration.py`.

## CLI / API

```
pebble-refwriter ref <repo> <full-ref-name> <expected-typed-id|-> <target-typed-id>
pebble-refwriter head <repo> <expected-full-head|-> <target-full-head> \
  [<pin-full-head> <pin-typed-id|-> ...]
```

`-` means absence. API: `update(path,Intent.Ref|Intent.Head,Fault)` returning
`Outcome{file_syncs,directory_syncs}` or typed `PublishError`.
Only test fixture invocations may add `--fail=<stage>` or `--pause=<stage>`.

## Exact behavior

- Ref filename is lowercase SHA-256 of the ASCII ref name with `.ref`
  suffix. Ref bytes: big-endian u32 name byte length, exact name, 33-byte
  typed target (kind plus SHA-256 digest). Native codec name grammar and 4096
  byte ceiling. Branches require commit targets and expected IDs.
- Case and ancestor/descendant ref collisions rejected. Tags are create-only;
  lightweight targets may be any native object type; annotated tag target's
  embedded name must match the ref leaf after `tags/`. No delete/force.
- Branch creation requires absent expected; moving existing branch requires
  exact expected-old target and verified ancestry through **all** ordered
  parent edges (not just first parent). Idempotent identical target retries
  reverify/reaffirm and republish even if expected is no longer current,
  matching Go. Annotated tag identical retries only with absent expected.
- Full target semantic graph verification and validated current catalog before
  publication. The Go UpdateRef operation verifies current/target graphs and
  catalog structure; this prototype is intentionally stricter in verifying
  the entire existing catalog closure (unrelated corrupt graph fails closed).
- Symbolic HEAD exact bytes `ref: heads/<name>\n`. CAS against old symbolic
  value (absence allowed); verify entire destination catalog and pins under
  persistent guard. Only an entirely unborn catalog may point at absent
  `heads/main`; no other absent branch can be selected. Optional pins match
  verified commit or absent branch exactly. This is **not checkout**; no
  working files or index are changed. HEAD has no fresh dependency barriers,
  matching Go UpdateHead, which reads verified refs and durably writes HEAD.

## Durability and race handling

1. Open anchored no-follow root, .pebble, objects, refs; inspect existing
   marker; refuse packed namespaces (raw-byte names included), legacy lock and
   unsafe physical metadata. Acquire the same persistent nonblocking Linux
   flock as Go; check guard/root/metadata/object/ref identity. Never remove
   persistent lock.
2. Read and validate existing catalog and expected CAS. Safely open every
   reachable loose envelope via typed address after target semantic closure
   verification. Recheck SHA-256, kind, canonical content, bounded reads and
   file identity; fsync each exact object descriptor, close, and one shared
   objects directory barrier. Deduplicate by typed ID; keep stamps for final
   pre/post-publication checks. Verify current graph via catalog; reaffirm
   current and target closure in the newly published ref transaction.
3. Write mode-0600, exclusive random same-directory temporary ref/HEAD
   metadata; sync and close. Immediately before atomic rename recheck root,
   directories, guard, capability marker, catalog, exact previous bytes and
   inode, stage identity and all reaffirmed object stamps.
4. Creation uses renameat2(RENAME_NOREPLACE); replacement uses ordinary
   atomic renameat2 under persistent writer lock. Sync the destination
   directory, verify visible inode/size/stamp, reaffirmed object stamps,
   and unlock. Report success only after all required barriers.
5. Failure before own metadata publication returns status 1. After rename,
   failure returns status 3/typed uncertainty. Never roll back a visible
   ref or HEAD after uncertain result. Ref identical retry revalidates and
   reaffirms, HEAD caller must reread and use new exact symbolic expected.
   Clean ordinary own temp files on ordinary failure only; process kill can
   leave invisible stages which the reader ignores.

For a ref with N distinct reachable objects: N+1 file syncs and two directory
syncs (objects and destination); symbolic HEAD alone: one file and one
directory sync. No measured speed claim. Compared with the original Go
per-object reaffirmation path, the shared object namespace barrier is a
deliberate batched durability design (no reference acknowledgment until all
files and namespace are synced). Re-opening and validating after interrupted
operation never relies on prior readable bytes as proof of durability.

These checks protect cooperating writers and detect explicit seam mutations.
Linux has no atomic content-CAS rename for an existing file; arbitrary
noncooperating post-check races or same-stat malicious namespace modifications
are outside the guarantee. The snapshot does not cryptographically lock every
external directory. Fault hooks test control-flow outcomes, not power-loss or
real hardware I/O qualification. Packed object reaffirmation (including
duplicate loose/packed copies), multi-ref transactions, secure crash recovery,
index updates, checkout and Windows remain future work.

## Verified

Native Blood check, one framing test, zero lint findings, release build.
**28 disposable repository scenarios passed** with exact independent ref bytes,
pinned Go fsck and actual Go branch creator, independent Blood get-ref/head
reader. Includes:
- branch create, update, multi-parent fast-forward, stale/non-fast-forward,
  retries, collisions, absent-expected mismatch, branch kind, maximum 4096
  byte name, lightweight and annotated tags, create-only and name binding;
- symbolic HEAD CAS, missing branch, unborn main, pin absence/current mismatch,
  missing HEAD creation; Go-created branch interoperates;
- missing/corrupt target graph, malformed ref catalog, symlink ref/HEAD,
  unsupported packs, all prepublish failure seams, postpublish uncertainty,
  complete visible result and exact idempotent ref retry;
- cooperating Go and Blood writers excluded by same guard; SIGKILL before/after
  metadata rename leaves old or complete new ref, restart retry succeeds;
- noncooperating mutation of expected ref and target-only object at explicit
  prepublication seam rejected; original ref bytes preserved.

No actual repository or prior source module was modified and no upstream
push/commit was performed.

## Integration prerequisites (next milestones, not implemented here)

**First-pack / ref integration:** promote the descriptor-pinned pack scan
and record decoder to a shared internal writer session. Validate every
present physical representation (pack and loose duplicates), including
all logical records in a proposed pack or any recovery candidate. Discover
and validate the complete pack namespace/catalog under the same
`write.guard`; retain exact identities and ensure actual file and namespace
barriers before a dependent ref can publish. Missing/stale derived index or
catalog is readable but is not a proof of durability. Implement exact
index/catalog repair with the pack durable first; distinguish valid derived
recovery from corrupt immutable physical data. Validate a complete pack's
footer/checksum/record IDs and derived membership; never repair corruption
by hiding invalid loose/packed copies. For a just-published first pack,
transfer durable evidence only within the same anchored, guarded session,
or reopen/validate and freshly reaffirm the physical bytes and namespace.
Do not just remove the packed-store guard or assume readability is durability.
Pinned Go `reaffirmPacks/rebuildPacks/reaffirmPacked` provides the original
behavior; this port may safely use fsync of validated immutable exact files
rather than rewrite, with independently verified barriers, recovery and
cross-reader fault tests. Multiple-pack publication and catalog replacement
must separately establish no-clobber/consistent recovery semantics.

**Working-tree commit integration:** the current API is the low-level
`Store.UpdateRef` / `UpdateHead` equivalent, not `Repository.Commit`. Follow
the pinned `internal/repository/index.go` transaction sequence. Acquire the
separate persistent `worktree.guard` (reject legacy `worktree.lock` and
unfinished recovery journal) before changing worktree/staging state; preserve
Go's worktree-then-store guard ordering. Read exact current symbolic HEAD,
base, and verified staged tree; preserve staged-versus-working-file distinction
and literal path ownership checks. Implement staging capability enablement and
exact `pebble-index 1\n` wire, checksum, optional zero IDs, and semantic validation
of Head/Base/Tree/Next. Construct canonical tree/commit objects with explicit
identity/time and parent linkage, durably establish complete graph, and
publish **prepared** index with `Head, Base, Tree, Next=<new commit>` before
ref CAS. Revalidate ownership and HEAD/ref pins; then CAS branch,
then clear index to canonical neutral `pebble-index 1\nempty\n`. A crash
before ref CAS leaves the exact prepared index and unchanged branch; a crash
after CAS but before cleanup is recognized by Base/Next and not duplicated;
stale or conflicting index must be preserved and rejected, not silently cleared.
Do not bypass this recovery protocol by calling the current independent
ref/HEAD CLI as a logical commit. Add exact Go fault seams and cross-version
tests for all transition boundaries, including branch/HEAD changes,
object publication uncertainty and staged content preservation.
