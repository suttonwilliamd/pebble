# Canonical stage-object transport (Linux, experimental)

This read-only bridge between the Blood selected-leaf staging planner
and the existing first-pack/append writer emits their exact input
`PBBATCH\0` format. It does **not** publish objects, change index, markers,
HEAD, refs, guards, or any working file. No repository data is written.
Do not treat the sidecar as a completed staging transaction.

Build from the shared workspace:
```sh
blood check pebble_stage_transport
blood test pebble_stage_transport --engine native
blood lint pebble_stage_transport
(cd stage-transport && blood build --release -o pebble-stage-transport)
python stage-transport/check_transport.py --go-pebble /path/to/pinned/pebble
```
The harness requires previously built `format/pv2-codec`,
`pack-writer/pebble-packwriter`, and `pack-append/pebble-packappend`.
Pinned independent oracle is Go commit
`b27e8fbd38d37e4f79c57dc45133321165f36f6e`.

## Use on disposable fixtures

```sh
# Output files must be outside the input repo; both are provisional.
pebble-stage-transport /tmp/disposable-repo --file src/a --delete old \
  > /tmp/batch.bin 2> /tmp/plan.tsv
# Only after exit 0 and checking the sidecar checksum binding:
pebble-packappend append /tmp/disposable-repo /tmp/batch.bin
```
The pack writer is a separate **mutation** and must only be used on
disposable experimental repositories in this milestone. Never manually
install the index sidecar. Successful batch publication alone does not prove
graph closure or a completed staged operation. See publication design.

The first pass uses the existing staging planner to assemble exact object
typed IDs/sizes, dedup and merged flat tree. The second pass independently
recaptures the selected leaf payloads with the frozen ingestion policy
(descriptor-relative nofollow, exact spelling, stable fstat/after stat,
raw binary or literal link target, any POSIX exec bit, ROCK max+1).
Uses its public, already-tested ROCK boundary routines. The narrow
duplicate worktree/manifest reader in `capture.blood` exists to avoid
changing frozen members; future shared sink/reader refactor should unify it.

Object IDs are sorted by kind and digest. The slot table calculates the
exact sorted PBBATCH offsets from the initial plan, capped at 4096 distinct
records and 64MiB transport size (the existing pack append limit).
An anonymous O_TMPFILE in /tmp, open with mode 0600 and CLOEXEC, is filled
using bounded pwrite loops: the envelope is constructed one object at
a time, its typed hash and length checked against the plan, duplicate
IDs written exactly once. Every selected file's manifest and mode
must match the initial staged plan, and the merged tree must hash to
the same typed ID. The completed batch must contain every planned slot,
with exact final physical length. The raw marker, symbolic HEAD/current
ref, prior index fingerprint and capability state are rechecked, and
selected deleted leaves must still be absent. Before stdout delivery,
compute SHA256 of the complete anonymous spool in 32KiB blocks, then
stream the exact file to stdout. No named provisional payload files
are left, including on SIGKILL. O_TMPFILE unavailable fails closed.
Heap retention is bounded to manifest metadata, index/tree/slot data,
and one object at a time; anonymous /tmp backing pages may consume
kernel RAM/disk, bounded by the 64MiB transport cap. The initial read-only
plan can still scan a larger deduplicated input before rejecting transport
limits. No timing or memory-speedup claim is made.

Stdout is PBBATCH bytes exactly; on exit 0 stderr is strict tab-separated
`PBSTAGE-PLAN 1` sidecar. It binds expected old symbolic HEAD and Base,
prior index SHA256 (or "missing"), exact old format marker bytes, staging
enable requirement, prospective tree and exact canonical index wire hex,
record count, transport byte count and SHA256. Sorted explicit capture
proof rows (path, mode, manifest typed ID) and deleted path rows
preserve the requested selection. Any nonzero exit, malformed sidecar,
incomplete output, size/hash mismatch means discard both streams.
The sidecar is not an authorization token or a verified immutable view
of a live tree; same-content replacement between separately stable
captures may be indistinguishable. Future guarded write must reverify
current selected leaves and deletion proofs.

## Verified scope

Actual Go `add` performed on independent loose-object fixture repo
after Blood transport; each frame independently checks exact envelope
SHA256, sort order, record size, and byte-for-byte wire contents from
Go object store, and prospective index wire equals actual Go staged index.
The *unchanged* existing first-pack/append binaries consume those exact
batches on a separate packed-only disposable repo. Blood verify-graph
and copy-object plus unmodified Go fsck pass. The harness writes actual
Go-produced index and format bytes only to the disposable packed fixture
for test setup; no Blood index publication claimed.

Initial stage include >8MiB repeated zero data crossing a manifest page,
large random and duplicated files, binary bytes, Unicode path, executable
and literal/dangling links. 44 distinct raw envelopes / 144,710 transport
bytes. Subsequent stage 30 input records / 100,281 bytes; pack append
reuses 25 and publishes 5, then exact retry reuses 30 without new pack.
Deletion-only stage emits 1 merged tree envelope / 369 bytes. Source
selection and batch deterministic even when input order changes.
Unsafe/missing paths, ignored discovery not claimed, duplicate or
invalid deletion, FIFO, symlink ancestor and corrupt prior index refused
with no success bytes. No real user repositories accessed.

Final qualification: **24/24** disposable integration checks, 4/4 native
unit/property definitions, 64 deterministic native seeds and 1000 VM
fuzz property cases; zero lint findings.
