# PB-BLD-04 extension: bounded raw pack append and retry (Linux)

An independent Blood candidate extending the first-pack experiment without
changing the earlier package or any user repository. Exact Go format-2
PBPACK/PBINDX/PBCATL version 1 physical bytes, based on pinned commit
`b27e8fbd38d37e4f79c57dc45133321165f36f6e`,
`internal/storev2/{pack.go,store.go}`.

**Prototype only.** Use synthetic disposable repository roots. This is not
a full pack writer, compactor, ref publisher, working-tree commit, or GC.
No loose copies, compressed existing packs, corrupt indexes or catalog,
unbounded inputs, actual user data, or ref/index/HEAD changes are supported.
Integrity of a complete dependency graph is a separate operation; this
prototype validates canonical individual object envelopes, not graph closure.

## Build / test

The common workspace includes `"pack-append"` and `"pack-append-cli"`.

```sh
# Activate Blood 0.0.26 with the native Clang 19 toolchain.
cd pack-append
blood check pebble_packappend pebble_packappend_cli
blood test pebble_packappend
blood lint pebble_packappend pebble_packappend_cli
(cd ../pack-append-cli && blood build --release -o ../pack-append/pebble-packappend)
python3 test_integration.py --blood ./pebble-packappend \
  --go /path/to/pinned/go/pebble --reader ../format/pv2-codec \
  --first ../pack-writer/pebble-packwriter
```

An independent workspace can instead contain
`Workspace { members: ["pack-append", "pack-append-cli", "format"] }` at
`pack-append/.verify-workspace/workspace.blood` with each member's
`.blood` files copied into sibling children. Build from isolated
`pack-append-cli` with `-o ../pack-append/pebble-packappend`. The Python suite imports
independent first-pack framing and durability fixture helpers from sibling
packages; compile their executables separately. Dependency uses local format
package with `allow_ffi:true` and explicit Linux `renameat2` FFI.

CLI: `pebble-packappend append <disposable-repo> <batch-file>` with first-pack
prototype input transport `PBBATCH\0`, strict sorted unique canonical typed
addresses and bounded envelope sizes. Optional `--fail=stage` or
`--pause=stage` test-only fault hooks.

## Existing state validation and dedup

- Reject any loose-object namespace entry and all malformed raw-byte
  `pack-*` names, symlink/special files, orphan indexes or invalid catalog.
  Validate all physical pack checksums, footer/filename identity, record
  boundaries, exact count/order/type/codec, lengths, canonical logical
  envelopes and typed SHA-256 addresses, and filesystem/staging marker
  capability requirements. Every existing raw logical record is verified,
  even if not referenced by the requested input.
- Existing indexes must exactly match reconstructed canonical bytes; missing
  indexes are recoverable, invalid existing indexes fail closed in this
  narrower candidate. Pinned Go can recover invalid derived indexes too;
  that additional repair is a future requirement.
- Catalog may be absent or lagging: exact bounded version/count/checksum,
  sorted unique entries and subset of actual physical pack names. It must
  never claim a nonexistent pack. Reconstruct full sorted catalog after
  publication. Existing physical pack duplicates are permitted only if
  canonical immutable content agrees byte-for-byte. Incoming matching
  validated IDs are deduplicated; differing content fails, never overwrites.
  Output pack contains only new records, sorted by typed ID. All-dedup retry
  publishes no new pack, but reaffirms and repairs missing derived data.
- Local stricter prototype limits: 128 packs, 64 MiB aggregate old+new physical
  pack bytes, upstream 100k physical records, 64 MiB input, 4096 supplied
  records. Bounded in-memory old pack bytes, canonical object copy map and
  full input/output construction. This is not the final streaming design,
  or a performance claim.

## Publication / durable retry

Acquire existing nonblocking persistent `write.guard` flock, reject legacy
lock, and keep anchored no-follow descriptor paths. Confirm metadata/object
identity and marker. Validate existing physical state and all requested
new/duplicate input before acknowledgment. Freshly fsync validated old pack
and existing index descriptors with unchanged inode/size/mtime/ctime, close,
retain stamps. No old pack/index rewrite or deletion.

Stage every new pack, new/missing index, and reconstructed catalog with
exclusive random mode-0600 temp name; write, fsync, close. Recheck unchanged
old physical namespace/stamps and capability marker. Publish new complete
pack by atomic no-clobber rename, **sync directory before any new/missing
derived index/catalog can become visible**. Publish indexes by no-clobber
rename, then compare exact old catalog bytes and identity before atomic
catalog CAS replacement (absent catalog uses no-clobber). Sync directory
again. Recheck pins, capability/loose namespace, complete expected physical
names and old/new file identities before lock release and acknowledgement.

Successful append reports actual number of staged/old-file fsyncs and two
metadata directory barriers. Example verified 1 old pack + valid index, 2 new
objects and 1 reused input: five file barriers and two directory barriers;
all-dedup retry across 2 complete packs also five and two (four immutable files
and new catalog). Unlike Go's republish/rebuild loop, this avoids rewriting
existing good immutable pack bytes. There is **no benchmark or speed claim**.

An ordinary failure before a new name is visible returns status 1. After a
complete pack, repaired index or catalog is published, failure returns status
3/typed uncertainty. Never roll back or delete visible immutable data. Go and
Blood existing readers accept pack with absent derived index and lagging catalog:
the complete pack is the source of truth. Repeating same append validates
and reaffirms every existing complete pack, dedups any already-published
objects, reconstructs missing indexes/catalog and obtains fresh barriers.
Existing good immutable file inodes are preserved on retry. Stage cleanup
removes only owned names; abrupt process termination may leave invisible
ordinary temporary stages. No GC/automatic stale-stage cleanup.

Catalogue CAS uses bytes+stat recheck and cooperative persistent lock,
not an atomic file-content CAS against hostile noncooperating writers.
An explicit injected late catalog replacement is rejected and preserved;
arbitrary post-check races remain outside the guarantee. Control-flow
fault and SIGKILL tests are not proof of real power-loss or device fault
qualification. The writer's read/write buffer and crypto need production audit.

## Verification

- Blood check, one native framing test, zero lint findings, native release
  build. **35 disposable integration scenarios passed**.
- Independent Python exact raw physical bytes, two-pack catalog, logical
  copies and full existing graph via Blood reader, pinned Go `fsck` pass.
  Existing pack and index inodes retained, exact duplicate input omitted,
  multiple existing packs with shared logical object accepted after exact
  verification. No loose objects created.
- Missing index/catalog, lagging/empty catalog, append retry and all-dedup
  retry. Corrupt or wrong-address old logical records, corrupt physical pack,
  bad index/catalog, nonexistent catalog member, orphan index and compressed
  physical pack unsupported/rejected without changing existing bytes.
- All stage-write/fsync/close and pre-rename fault hooks preserve old state;
  after pack/index/catalog visibility uncertain typed failure leaves recoverable
  complete objects. SIGKILL seams from before pack publication to catalog
  visibility successfully retry; persistent guard excludes competing writers;
  late external catalog replacement preserved and subsequent valid retry
  succeeds.

## Integration limits

Do not remove the earlier ref writer's packed-store guard yet. Extract this
physical verification/reaffirmation into a shared anchored writer session,
support mixed loose/packed representations (validate every matching physical
copy, do not hide corruption), zlib existing records, all upstream limits,
derived invalid-index recovery with canonical repair, descriptor-pinned
streaming bounded verification, and explicit durable evidence usable by
ref/index publication under the same lock. Reaffirm logical **graph closure**,
not just a batch of individual immutable envelopes, before acknowledging
dependent refs. Then integrate prepared index commit transaction under Go's
worktree/store lock ordering. Windows, robust power-loss qualification,
concurrent-reader stress and production migration remain outstanding.

No user data or upstream branches were touched. The previous first-pack and
ref writer packages remain untouched. No GitHub push performed.
