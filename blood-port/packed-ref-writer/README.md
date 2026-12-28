# Packed ref CAS and symbolic HEAD (bounded raw Linux prototype)

Independent candidate combining the proven loose ref writer semantics with
validated raw append physical verification. Based on pinned original Go
Pebble commit `b27e8fbd38d37e4f79c57dc45133321165f36f6e`, notably
`internal/storev2/{refs.go,queries.go,graph.go,pack.go,store.go}`.
No edits to earlier frozen members. Only use disposable synthetic repository
roots; no actual user repo mutation or production-readiness claim.

This narrow writer requires a **complete raw-only packed namespace**: at least
one raw pack, no loose objects, all matching canonical indexes, and exact
complete sorted catalog. It refuses compressed records, corrupt or missing
indexes, absent or lagging catalog, malformed namespace names and mixed
loose/packed state before ref publication. Use the independent raw append
prototype on a synthetic fixture to recover missing indexes or absent/lagging
catalog, then retry with exact old ref intent. Invalid derived index repair
and mixed/compressed writable repositories remain prerequisites, not silently
accepted. Per-transaction policy: 64 MiB aggregate physical pack bytes, 128
packs and upstream 100k physical record limits; in-memory bounded buffer/map.

## Reproduce

Root adds `"packed-ref-writer"` to workspace members (not edited here).

```sh
# Activate Blood 0.0.26 with the native Clang 19 toolchain.
cd packed-ref-writer
blood check pebble_packedref
blood test pebble_packedref
blood lint pebble_packedref
blood build --release pebble.packedref.main -o pebble-packedref
python3 test_integration.py --blood ./pebble-packedref \
  --go /path/to/pinned/go/pebble --reader ../format/pv2-codec \
  --first ../pack-writer/pebble-packwriter \
  --append ../pack-append/pebble-packappend
```

Independent verification workspace: copy this package's `.blood` files into
`packed-ref-writer/.verify-workspace/packed-ref-writer` and
`../format/*.blood` into adjacent `format`; manifest
`Workspace { members: ["packed-ref-writer", "format"] }`.
Build isolated member with `-o ../../pebble-packedref`. Dependencies need
`allow_ffi:true` and explicitly listed Linux `renameat2` FFI. Python fixture
helpers are imported from sibling first-pack/durability tests.

```
pebble-packedref ref <repo> <full-ref-name> <expected-typed-id|-> <target-typed-id>
pebble-packedref head <repo> <expected-full-head|-> <target-full-head> \
  [<pin-full-head> <pin-typed-id|-> ...]
```

The exact hashed ref filename/data encoding, typed branch fast-forward CAS,
tag create-only/name binding, retry/reaffirm policy, symbolic HEAD CAS and
pins/unborn main are the same as `ref-writer`. No working-tree checkout or
index/HEAD side effects outside expressly requested symbolic HEAD update.
Verified entire existing catalog closure, stricter than the Go low-level
UpdateRef's relevant-current/target graph behavior.

## Physical verification and durability

1. Acquire persistent nonblocking Go-compatible Linux `write.guard`.
   Anchor no-follow root, meta, refs and objects descriptors; reject legacy
   lock and unsafe metadata. Enumerate raw-byte pack namespace boundedly.
   Verify every actual pack footer/digest/name, exact record length/order/type,
   raw codec, canonical logical envelopes and typed address, including
   unreachable records. Verify every matching physical logical representation
   across overlapping packs and require exact immutable byte equality.
   Verify canonical expected index bytes against each actual adjacent index
   and full exact sorted catalog membership. Preserve physical stat stamps.
2. Read current ref catalog and target via same shared semantic graph verifier
   used by read-only Blood CLI; validate all existing ref graphs, annotated
   tag binding, branch ancestry across all parent edges, expected-old CAS,
   and symbolic HEAD destination/pins. Also traverse every graph root in the
   actual pinned pack-snapshot map to ensure all typed dependencies exist in
   this physical snapshot, not just a graph observed via an unpinned name.
3. Open each exact pack and index descriptor plus catalog, verify saved
   identities and lengths/timestamps, freshly fsync each and close, then
   fsync metadata directory. Neither ref nor HEAD may be published before
   these barriers. Never infer old acknowledged durability just from readable
   bytes. Reaffirm all physical files even on an identical retry; this is a
   stronger physical barrier policy for symbolic HEAD than pinned Go's
   read-then-write HEAD implementation.
4. Write exclusive same-directory random temp metadata, sync and close.
   Immediately before publish recheck anchored root/meta/objects/refs/lock,
   capability marker, exact previous ref/HEAD bytes and inode, old verified
   ref catalog, every pack namespace name and all saved physical stamps.
   Missing ref/HEAD uses no-clobber rename; existing exact metadata is atomically
   replaced under persistent writer guard. Sync the destination directory and
   recheck visible metadata and all physical stamps/names before lock release.
   No pack/index/catalog bytes or inodes are rewritten or deleted by this
   writer. Report success only after actual file and directory barriers.
5. On prepublication failure return status 1; after own metadata rename,
   return status 3/typed uncertainty if acknowledgment fails. Leave complete
   new ref/HEAD visible rather than attempt rollback. Ref identical retry
   obtains fresh verified closure/barriers; HEAD caller rereads symbolic state
   and supplies exact expected value. Ordinary owned temp files cleaned;
   abrupt termination can leave ignored stages.

For N existing complete packs, successful ref/HEAD operation reports
2N+2 file syncs (N packs, N indexes, catalog, metadata) and two directory
barriers, independent of physical logical object count. These are actual
barrier-count observations, **not a measured speed claim**. Existing good
immutable files retain inode rather than Go's rewrite/rebuild path.

No atomic file-content CAS exists for an existing Linux metadata file;
cooperating persistent writer lock and pin checks detect explicit seam
mutations. Arbitrary hostile post-check namespace manipulation is outside
this guarantee. Bounded in-memory raw verification, pre-alpha crypto and
process fault/kill fixtures are not production or power-loss qualification.

## Remaining

Extract shared physical validation and durable session capabilities rather
than maintaining duplicated prototype helpers; support compressed existing
records, all valid derived-index recovery, mixed loose/packed copies with
validation of **every** representation, bounded streaming beyond small raw
pack policy, then wire prepared-index transaction and working-tree guard.
Retain all original Go readers and backups. No upstream pushes.

## Verified qualification

Blood check, one native framing test, zero lint findings, native release
build passed. **36 disposable packed repository scenarios passed** using
first-pack and append candidates to create independent cross-pack commit
and ancestry fixtures. Exact independent ref bytes, pinned Go `fsck`,
Go-created branch interoperability and actual Blood get-ref/head readers.
The tests assert raw pack/index/catalog inode+byte identity before and after
Blood writes; existing Go branch operation may republish physical files,
so subsequent checks use its freshly established baseline.

- Fast-forward and ordered multi-parent merge, rejection of stale or
  non-fast-forward update, exact idempotent retries, name collision and
  4096-byte hashed ref, branch kind, lightweight/annotated tag create-only
  and binding, symbolic HEAD CAS/pins/absent destination/unborn main.
- Complete two-pack graphs plus valid overlapping identical physical object
  copies. Wrong inner typed address, corrupt pack/index/catalog, compressed
  records, loose+pack mix, missing graph rejected without a new ref.
  Missing adjacent index, absent catalog and lagging catalog fail closed;
  append retry repairs those exact recoverable states and subsequent ref
  creation succeeds through both readers.
- Injected failures at existing physical sync, pack namespace barrier,
  staged metadata write/sync/close and before publish preserve old ref;
  after rename/barrier or release, uncertain result leaves complete new
  metadata; fresh ref retry succeeds. HEAD equivalent injected faults.
- Competing Blood and pinned Go branch writers excluded by same persistent
  guard. SIGKILL before/after ref rename gives old or complete new ref,
  retry succeeds. Noncooperating changes to ref or raw pack at explicit
  prepublication seam rejected without replacing previous ref.

Observed two-pack success: six file syncs, two directory syncs, no physical
pack/derived metadata republish. No timing or production qualification claim.
