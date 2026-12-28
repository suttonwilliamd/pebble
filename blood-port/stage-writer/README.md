# Native guarded staged-index publication (Linux raw-packed prototype)

This is a narrow **actual index writer** for a **disposable, staging-v1
already-enabled, complete RAW packed-only** format-2 repository. It
consumes an exact stage-transport sidecar and matching batch whose physical
objects have already been durably published using the separate proven raw
first-pack/append tool. Unlike a prospective plan, a successful call
publishes the staged index atomically, and the pinned original Go CLI
can inspect it and commit the staged revision. It does not change refs,
HEAD, capability markers, worktree content, existing pack bytes/indexes,
catalogue or loose objects. The storage writer is a separate operation.
No actual user repository was touched; do not use this pre-alpha native
write path with real data.

Pinned Go basis: `b27e8fbd38d37e4f79c57dc45133321165f36f6e`,
`internal/storev2/{index.go,graph.go,capabilities.go,store.go,pack.go}`,
`internal/repository/{index.go,repository.go,worktree.go}`, and the
persistent processlock contract. The verified raw physical snapshot and
per-file barrier helpers in physical.blood are deliberately isolated from
the previous frozen packed-ref-writer. Shared lock/snapshot primitive
refactoring is a future maintenance target, not a different repository format.

## Build and reproduce

After root adds `stage-writer` and `stage-writer-cli` to the shared workspace:
```sh
blood check pebble_stagewriter pebble_stagewriter_cli
blood lint pebble_stagewriter pebble_stagewriter_cli
blood test pebble_stagewriter --engine native
(cd stage-writer-cli && blood build --release -o ../stage-writer/pebble-stagewriter)
python stage-writer/test_integration.py --go-pebble /path/to/pinned/pebble
```
Harness also requires previous `stage-transport/pebble-stage-transport`,
`pack-writer/pebble-packwriter`, `pack-append/pebble-packappend`, and
`format/pv2-codec`. Uses only disposable temp repositories. It sets known
canonical staging+filesystem marker/neutral index only for initial
test fixture creation; does **not** claim Blood capability enablement.

```sh
# Test repository only, staging enabled, pack namespace already complete.
pebble-stagewriter publish /tmp/disposable-repo /tmp/batch.bin /tmp/plan.tsv
```
Output status 0: `OK file_syncs=N directory_syncs=N reaffirmed=bool`.
An exact already-present prospective index gets fresh reaffirmation
barriers without re-staging later live edits; `reaffirmed=true`.
Status 1: ordinary failure before own index rename; preserve old
index/refs and any externally changed data. Status 3: uncertain after
publication visibility or acknowledgment; preserve visible index, exact
intent is safe to retry if metadata/HEAD expectations still match.
No automated rollback or cleanup of unrelated immutable objects.

## Actual transaction path

- Strict bounded sidecar frame/key/order and typed index wire decode;
  requires full staging marker already advertised and exact expected
  prior index fingerprint, expected HEAD/base, marker, and prospective
  Next=zero. Capture path/mode/manifest and deletion proof rows checked,
  sorted/unique. Batch bytes and SHA256, count/order/bounds, every typed
  payload address and exact corresponding physical raw record verified
  against the frozen packed snapshot. Selected manifest closure + actual
  merged tree must equal the supplied batch set exactly. No bypass via
  malformed, extra, missing or corrupt input.
- Anchor Linux root, meta, refs, objects through nofollow descriptors;
  require ordinary metadata/lock files, no legacy lock or recovery
  journal. Acquire persistent nonblocking flock `worktree.guard` then
  `write.guard`, same order as pinned Go; never unlink either guard.
  Confirm named vs held guard identity and root/meta/refs/objects inode
  pins. Release in reverse order on every finished path. A writer guard
  contention must release worktree guard.
- Read exact marker, HEAD, hashed current ref and old index raw bytes +
  inode/size/mtime/ctime. Compare supplied fingerprint to old index
  unless exact desired index is already present. Verify current HEAD
  target and entire existing ref catalog; require unborn main has no
  refs. Read existing staging index and graph via pv2, including previous
  Base/Tree/Next, verified prepared commit tree and exact optional Base
  parent. Pending/consumed prepared state transitions match Go; stale or
  invalid state fails closed without neutral fallback.
- Raw pack-only complete namespace validation: no loose objects, no
  compressed packs, malformed UTF8 pack names, missing/invalid derived
  offsets/index or catalog, orphan index, or mismatched physical copies.
  Bounded 128 packs, 64MiB aggregate raw physical bytes, upstream physical
  object count bound. Every raw record is structurally decoded and
  address checked, indexes reconstructed and compared, catalog exact.
  Semantic verification of prospective tree and old/HEAD ref/index
  dependency closures through shared pv2 reader; ensure all the exact
  typed linked objects also occur in the same frozen physical snapshot.
- Under both guards, recapture live selected leaf content with actual
  staged planner, check same prospective index bytes and batch typed ID
  set and manifest/mode proofs; all captures' stat identities/mode/stamps
  recorded and checked after recapture. Existing staged unrelated entries
  preserved. Reaffirm each complete physical pack/index and catalog by
  fresh descriptor file fsync and metadata dir fsync; reaffirm exact
  marker, HEAD, current branch if present and old index via their held
  raw/stamp proofs, sync refs directory and metadata directory. Do not
  infer durability from readable bytes. Stage prospective index in
  exclusive random private same-dir temp, write all, fsync, close, prove
  identity/size/data. Repeat exact working input recapture, source stamp
  and deletion reappearance safeguards, current raw metadata/HEAD/ref
  and full ref catalog/physical pack checks immediately before CAS rename.
- Atomically replace exact previously existing index under the two
  cooperative locks, sync directory, recheck visible exact index bytes
  and same physical namespace, metadata and guard pins. No ref or HEAD
  writes. Before own rename, ordinary failure status 1; after index
  visible, failures are typed uncertain/status 3. Cleanup only owned
  temp names. Abrupt termination may leave ordinary temp files.
- Retry exact current prospective bytes: no new stage or worktree
  recapture (the staging operation may already have completed and source
  edits since then must stay unstaged), verify the same HEAD/current ref
  and stored graph/transport, fresh file and directory durability
  reaffirmation and exact state checks. If still old expected index:
  revalidate exact live working selection and publish. If neither exact
  prior fingerprint nor desired bytes, fail conflict.

For 1 pack and unborn HEAD, actual write reports 7 file syncs/4 directory
syncs; exact reaffirm retry 6/3. Two-pack subsequent stage reports 9/4.
No performance claim or broad compatibility claim; explicit-leaf
selection only, ignore/discovery selection belongs to future orchestration.
No capability auto-enable, no full integrated add yet, no refs/commit
transaction in this member. This is cooperative lock-based CAS, not
atomic file-content CAS against an uncooperative process. Linux root and
leaf anchor checks do not create an unbreakable worktree snapshot;
adversarial concurrent rename after final check/device faults not
qualified. Fault/kill recovery evidence is not power-loss certification.
Windows, compressed/mixed stores, capability transitions, broader stress,
and secure production crypto/storage audit remain prerequisites.

## Evidence

**54/54 disposable integration scenarios passed, 2/2 native definitions,
zero lint.** Native writer installs exact byte-identical Go index for
initial and subsequent explicit stages, replacing/deleting selected
entries and preserving unrelated leaves. Old unmodified Go status
matches the native index exactly; Go fsck passes and actual Go commit
consumes the Blood staged index and shows the staged bytes even when the
worktree changed afterward. Go-derived valid prepared pending and
consumed Next indexes both produce exact actual Go index after native
stage. Fault injection at 8 previsibility and 3 postvisibility points,
SIGKILL before/after rename and after durable barrier, exact retries,
two guard contention and lock order, worktree byte/mode/deletion
reappearance races, old index/HEAD/marker/catalog/derived-index races,
unsafe locks/index path or FIFO and missing/corrupt objects/index/catalog,
forged sidecar and batch binding, mismatched/stale prior, capability
gate and missing dependencies tested. Packs retained unchanged; old
reader validates resulting durable index. No real repository data touched.
