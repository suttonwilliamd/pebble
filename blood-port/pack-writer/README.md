# PB-BLD-04 writer subset: bounded first-pack publication (Linux prototype)

This independently testable Blood component batches canonical format-2 object
envelopes into a single immutable raw pack. It is intentionally **not** a
production ingestion, ref update, garbage collection, or full storage engine.
Only use synthetic disposable initialized format-2 directories. The current
scope refuses any existing loose-object entries, packs (including malformed
raw-byte names), derived indexes or catalog. It uses the existing persistent
writer lock, never deletes loose copies, never changes repository capability
markers, refs, index or HEAD, and never overwrites physical pack metadata.
The input may describe incomplete graphs: successful publication alone says
nothing about dependency closure or repository integrity.

Source of truth is the original Go commit
`b27e8fbd38d37e4f79c57dc45133321165f36f6e`, especially
`internal/storev2/pack.go`, `store.go` and `internal/processlock`.
Native Linux implementation, using the shared format/codec package. This is an
isolated prototype of a first-pack transaction, not a new repository encoding.

## Reproduce

After integrating the package into the common workspace:

```
# Activate Blood 0.0.26 with the native Clang 19 toolchain.
cd pack-writer
blood check pebble_packwriter
blood test pebble_packwriter
blood lint pebble_packwriter
blood build --release pebble.packwriter.main -o pebble-packwriter
python3 test_integration.py --blood ./pebble-packwriter \
  --go /path/to/pinned/go/pebble --reader ../format/pv2-codec
```

For isolation, copy this package's `main.blood` and `package.blood` to an
independent scratch workspace under `pack-writer/.verify-workspace/pack-writer`,
and the sibling `format/*.blood` files to
`pack-writer/.verify-workspace/format`. Workspace manifest contains exactly
`Workspace { members: ["pack-writer", "format"] }`; then build there with
`blood build --release pebble.packwriter.main -o ../../pebble-packwriter`.
Package dependency needs `allow_ffi:true` and only the explicit native
`renameat2` symbol. The shared workspace now includes this package.

## Batch transport and exact physical encoding

CLI: `pebble-packwriter pack <fresh-disposable-repo> <batch-file>`.
This input transport is prototype-only (not a Go command or persistent format):
8-byte `PBBATCH\0` magic, big-endian u32 count, then each canonical 33-byte
typed ID (kind followed by SHA-256 digest), big-endian u64 envelope size and
envelope bytes. IDs must be strictly increasing by kind then digest: duplicates
or out-of-order input fail before writes. Limits: 4096 records, total transport
64 MiB; existing per-object codec bounds still apply. The implementation
currently uses bounded in-memory input and raw pack construction, not streaming,
and avoids an additional logical decode when calculating the typed ID. No
compression implemented yet; codec 0 raw is an exact Go format alternative.

The emitted physical files implement Go's canonical PBPACK / PBINDX / PBCATL
version 1 framing, including big-endian counts, typed addresses, codec, raw and
stored lengths, **index offsets point to payload bytes after the 50-byte record
header**, exact lengths, and SHA-256 trailers. The pack filename is the lowercase
SHA-256 of the physical pack before footer. Catalog contains exactly the
single pack name digest. Logical envelope syntax, bound, kind, digest and relevant
filesystem/staging capabilities are checked before publication.

## Transaction and durability boundary

1. Validate all input. Open anchored no-follow root/.pebble/objects/refs;
   reject nonregular metadata, legacy lock, existing pack namespace and any
   loose directory entries. Acquire the persistent nonblocking writer flock
   (same lock as pinned Go), recheck identity/capabilities and namespace.
2. Create three random mode-0600 exclusive temporary files in the metadata
   directory; write complete pack/index/catalog; individually fsync and close.
   Check staged identity, length and modification/change timestamp on each
   before its publication. Temp files are invisible to reader namespace.
3. Recheck directory/lock pins and pristine namespace. Atomically rename
   complete pack with Linux `renameat2(RENAME_NOREPLACE)`, then fsync the
   metadata directory **before** publishing index/catalog. Until this barrier,
   no dependent derived name can become visible.
4. Publish index and catalog with no-clobber atomic renames, then a combined
   directory fsync. Both derived records reference an already durable complete
   pack, and a missing derived index or catalog is explicitly recoverable by
   pinned Go and Blood readers. Verify visible identities, release lock, and
   report success only after both directory barriers and lock release.

A successful transaction explicitly reports three file syncs and two directory
syncs, independent of the record count. This is barrier-count evidence, **not
a measured performance improvement**. It does not claim that file bytes read
from disk alone prove prior durability. Failure before own pack visibility
returns status 1; failure after its publication returns status 3 and typed
uncertainty. No rollback of visible immutable data; inspect with read-only
verification and use a separately designed recovery/reaffirmation workflow.
A post-publication retry is intentionally refused by the pristine-store guard:
idempotent pack recovery and multiple-pack transactions are not implemented.
Only still-owned temp names are cleaned after ordinary failure. Process
termination may leave hidden stages; no automatic cleanup/recovery yet.
Uncooperative external modifications can induce conflicts; the writer will not
overwrite foreign names. Like loose prototype, hostile namespace swaps are not
claimed to be a transactionally pinned cryptographic snapshot. Explicit
readback of staged disk bytes, true OS power-loss and I/O fault qualification,
Windows native port, durable multi-pack updates, catalog rebuild/repair,
working-tree ingestion, ref publication and audited crypto remain outstanding.

## Measured verification

- Blood check, one native framing test, zero lint findings and release build.
- **39 disposable scenarios passed**. Independent Python framing generator
  checked exact physical bytes and SHA-256; all six canonical object kinds in
  a complete fixture graph are read byte-for-byte through the separate Blood
  reader; Blood graph closure and pinned Go `fsck` pass for complete and
  recoverable pack-only, pack+index and full states. No loose files created.
- Wrong typed IDs, malformed envelope, duplicate/out-of-order, truncated,
  trailing, invalid counts, missing capability, nonempty loose store and
  malformed non-UTF8 pack namespace rejected.
- Fault hooks before each stage write/sync/close, before publication, and at
  each visible/durable boundary exercise no-visible vs uncertain publication;
  intentionally partial stage write is cleaned. These are injected control
  flow failures, not proof of actual storage hardware fault outcomes.
- Foreign flock, competing Blood writer and pinned Go add contention checked;
  no-clobber conflicts before and after pack publication preserve foreign bytes.
  SIGKILL before publication leaves no visible pack; after pack/index/catalog
  publication it leaves recoverable complete states. Process-kill semantics
  are not power-loss qualification.
- No actual user repo data accessed or changed; Go original and earlier Blood
  reader/durability modules untouched.
