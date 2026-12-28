# Guarded prepared-index commit transaction (native Blood, bounded raw packs)

This isolated candidate implements the actual ordinary staged-only commit
transaction using the proven stage-writer physical helpers and read-only
commit-intent API. Source of truth pinned Go commit
b27e8fbd38d37e4f79c57dc45133321165f36f6e, particularly
internal/repository/index.go and internal/storev2/index.go, refs.go, pack.go.

**Synthetic disposable fixtures only.** Scope: staging-v1 enabled, complete
bounded raw packed namespace with canonical adjacent indexes and complete
catalog, empty loose objects. Prepublish exact canonical commit object
separately; this writer does not create objects, capture worktree, stage/enable
capability, perform commit --all, checkout/restore, or touch working files,
HEAD/capability marker, packs/indexes/catalog. Reject compressed/raw mixtures
and missing/lagging/corrupt derived pack metadata (recover valid missing
metadata via raw append retry first). Limits inherited: 128 packs, aggregate
64 MiB physical raw pack bytes, 100k physical records; no loose copies.
Not production-ready or power-loss qualified.

## Build / reproduce

The common workspace includes commit-writer.

```sh
# Activate Blood 0.0.26 with native Clang 19.
cd commit-writer
blood check pebble_commitwriter
blood test pebble_commitwriter
blood lint pebble_commitwriter
blood build --release pebble.commitwriter.main -o pebble-commitwriter
# Actual pinned Go WriteIndex/UpdateRef oracle (fixture-only), inside copy:
# Activate Go 1.24.4 and use the pinned source checkout.
mkdir -p .verify-workspace/go-prepare
cp -a /path/to/pinned/pebble-source/. .verify-workspace/go-prepare/
cp go_prepare_oracle.go .verify-workspace/go-prepare/prepare_oracle.go
(cd .verify-workspace/go-prepare && go build -trimpath -buildvcs=false \
   -o ../../go-prepare-oracle ./prepare_oracle.go)
python3 test_integration.py --blood ./pebble-commitwriter \
  --go /path/to/pinned/go/pebble --reader ../format/pv2-codec \
  --init ../repo-foundation/pebble-repo \
  --add ../add-workflow/pebble-native-add \
  --intent ../commit-intent/pebble-commitintent \
  --append ../pack-append/pebble-packappend --oracle ./go-prepare-oracle
```

Independent Blood verification workspace can contain sibling commit-writer,
format, staging, ingest, commit-intent library directories copied from source .blood
files, manifest `Workspace {members:["commit-writer","format","staging","ingest","commit-intent"]}`
in .verify-workspace. Build isolated member with output
`../../pebble-commitwriter`. Local dependencies require allow_ffi true;
explicit additional native FFI symbol Linux renameat2. Test fixture helpers
from sibling durability package. Oracle invokes actual pinned Go low-level
WriteIndex/UpdateRef only on disposable synthetic roots, never actual repo.

## Native workflow / CLI

The integrated fixture uses foundation init, native add and the separate
prepublication path exactly:
1. `pebble-repo init` in disposable root; create selected synthetic file.
2. `pebble-native-add add <repo> <existing-empty-external-intent-dir> --file a`
   (see add-workflow README for bounded selection).
3. Freeze explicit identity/time/message. With this exact list of eight
   metadata arguments run
   `pebble-commitintent wire <repo> <author> <email> <committer> <committer-email> <signed-seconds> <nanos> <offset> <message>`.
   Capture stdout canonical commit envelope. Frame external one-record batch:
   8-byte PBBATCH+NUL magic, big-endian u32 count=1, 33-byte typed ID
   (wire[4] + SHA-256(wire)), BE u64 envelope length, then wire bytes.
   `pebble-packappend append <repo> <batch-file>`. Exact object now exists
   durably, but not yet referenced. This separate publication can leave an
   unreachable immutable commit if pending intent changes; no deletion.
4. `pebble-commitwriter commit <repo> <same-eight-metadata-arguments>`.
   Writer computes plan inside guards, refuses missing or mismatching exact
   prepublished object, then executes prepared/branch/cleanup.
5. For interrupted prepared/consumed state use
   `pebble-commitwriter resume <repo>` (exact verified existing Next only).
   Do not regenerate time/message for a prepared retry. Already-neutral
   index correctly refuses duplicate commit/resume; inspect history/ref.

Successful output: `OK mode=new|resume|consumed commit=<typed-id> file_syncs=N directory_syncs=N`.
Fault hooks --fail=<stage> or --pause=<stage> are synthetic testing only.
Do not count only final writer runtime in benchmarks: intent construction,
external batch framing/write and append are required commit stages too.

## Transaction semantics

Acquire worktree.guard (reject legacy worktree.lock, pending recovery journal),
then persistent write.guard exactly once; pins for both locks, anchored
no-follow root/meta/objects/refs. No nested independently locking wrapper.
Validated immutable physical snapshot: all raw records (including duplicates
and unreachable records), complete exact catalog/indexes, typed canonical wire
and address. Shared semantic verifier proves branch/target/index graph; every
dependency is also pinned to the actual immutable raw snapshot map. Read-only
commit-intent plan verifies staged/valid prepared/consumed state and exact
canonical full identity/time. Compare actual marker/HEAD/current branch/index
bytes and inode to coherent expected state. Missing or conflicting committed
object fails before prepared metadata is written.

Reaffirm exact physical descriptors and namespace, current marker, HEAD,
index and current branch where present, then both local metadata namespaces.
No acknowledgment from readable old bytes alone. Actual old pack/index bytes
are never republished, only fsynced verified descriptors.

1. New: write exact prepared index with Head/Base/Tree/Next, mode-0600
   exclusive same-dir temp, fsync+close, recheck all metadata and physical
   pins, atomic rename, sync meta directory, verify exact visible bytes and
   installed inode. After positive prepared acknowledgment proceed; for
   resume existing prepared bytes are already freshly reaffirmed.
2. CAS branch from Base or unborn absence to exact prepared Next. Confirm
   current HEAD, exact prepared index and catalog; write/sync staged ref,
   verify pins and previous bytes, no-clobber rename for absence or atomic
   replace existing ref under lock, sync refs dir, verify exact visible
   ref and inode and new expected catalog. No branch advancement before
   positive prepared barrier.
3. After positive branch acknowledgment or explicit consumed recovery
   (current==Next), verify current exact ref, HEAD, journal, physical and
   directory/guard pins; atomically replace index with canonical neutral
   "pebble-index 1\nempty\n", file and directory barriers, all exact postchecks.
   Release store then worktree lock and acknowledge. No staged tree capture
   from changed working files. No clearing stale conflicting index.

An error before first metadata publication returns status 1. After prepared
metadata may be visible, any remaining failure returns typed status 3 and
phase/stage information (prepare/ref/cleanup or named Go-like boundary).
Prepared journal may remain with old branch; explicit exact resume publishes
existing Next. If ref may be visible, do not clear journal on uncertainty;
actual Next==current is consumed, cleanup only. After neutral cleanup or lock
release fault, inspect branch and index: same exact commit may already be
complete and no new commit should follow. Failure never rolls back or deletes
immutable objects. Ordinary owned temps cleaned; process interruption may
leave ordinary invisible stage files. Distinguish prepublication unknowns
from actual positively acknowledged durable stages; status 3 covers
recoverable prepared or complete commit, not necessarily branch advance.

For normal initial commit with N complete packs: 2N+7 file syncs, six namespace
barriers (reaffirm packs/catalog, marker/HEAD/index, prepared/ref/neutral;
six directory syncs). Existing branch adds one file sync. Prepared retry
skips prepared publication; consumed cleanup skips both prepared and ref
publication. Actual output reports barrier counts. No speed claim.

No atomic file-content CAS for Linux existing metadata, only cooperative
guarded atomic replacement and exact byte/stat/name pins to detect explicit
seam changes. Uncooperative arbitrary post-check namespace races, true
power-loss/device faults and production crypto audit remain unresolved.

## Tested qualification

- Native check, one native test, zero lint findings, release build; **41
  disposable guarded transaction scenarios passed**.
- Foundation init + actual native add coordinator -> staged A -> changed
  working B and untracked C -> fixed intent object via raw append -> commit
  writer. Native second add/commit with real parent; pinned Go fsck/log/show/
  status verifies exact staged A/next A and original historical bytes while
  working B/C remain unchanged, no swept unstaged data. Blood get-ref agrees.
  Physical pack/index/catalog inodes and bytes unchanged by commit writer.
- Missing prepublished object, divergent intent refused. Prepublication
  fault seams preserve old metadata; all prepared/ref/cleanup injected
  errors retain complete recoverable state; explicit resume matches Next
  and consumed cleanup prevents a duplicate. SIGKILL before prepare,
  after prepare, after ref visibility, after ref commit and after neutral
  cleanup; recovery preserves staged bytes and one logical commit.
- Actual Go add/commit and competing Blood writer excluded by ordered
  persistent guards. Noncooperating index or pack mutation at explicit
  boundary detected, no inappropriate branch publish.
- Go CLI consumes exact Blood-produced prepared-but-unpublished index, commits
  staged A not working B; Go refuses duplicate commit from Blood consumed
  state. Reverse actual pinned Go Store.WriteIndex and UpdateRef create
  prepared and consumed fixture states against same canonical prepublished
  commit; Blood resume/cleanup succeeds, preserves all physical files,
  Go and Blood readers agree.

Future: shared lock-owned writer session rather than duplicate helpers,
integrate object prepublication and capture/commit coordinator with durable
external intent and phase outcomes, mixed loose/packed/compressed/full
derived recovery, streaming limits, Windows native support, checkout/working
tree recovery and true durability qualification. Keep original Go and all
user repositories intact. No upstream push.
