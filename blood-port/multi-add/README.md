# Bounded two-pack native add candidate

Isolated experiment on the pinned original Go Pebble contract
`b27e8fbd38d37e4f79c57dc45133321165f36f6e`. Not a new repository
format or a production-readiness claim. Only disposable fixtures used.

The previous native explicit add supported one full PBBATCH with up to
4096 distinct selected canonical object envelopes. The full external
checksummed PBADD and PBSTAGE-PLAN retain their exact frame/version,
root/meta identity, prior stage/head/base, full sorted typed ID list,
selection proofs, single prospective canonical index, and batch SHA.
Raise total stage transport/verification count bound to **8192**; retain
64 MiB transport and aggregate physical pack limits, 4096 records per
existing raw append, and all existing metadata/object graph restrictions.
No changes to Go on-disk journal or pack/index/catalog formats.

After verifying the durable complete bundle, reproduce current capture and
selection byte-for-byte against it. Before any publication, parse and
validate the entire sorted full batch, with typed-ID match to exact
canonical wire and strict global order rejecting duplicates even across
a partition boundary. Restrict to stage types 1 through 4. Deterministically
split into sequential <=4096 record physical batches. Their type order
is dependency order (chunk -> manifest page -> manifest -> flat tree).
An interrupted prefix contains only complete lower-level object closure
for its newly written records; no future pack or index is required for
that prefix's object dependencies. Verify before adoption via original
Go fsck at an actual inter-batch SIGKILL.

Each physical append still uses the existing guarded immutable raw
pack writer, exact dedup, conflict checks, complete physical checksum
verification, actual file/directory fsync and atomic publication.
No nested lock. Between batches recheck root/meta and external bundle
pins, exact staging fingerprint, symbolic HEAD/current ref and marker.
Final normal guarded stage publisher independently verifies the full
bundle set, full reachable graph closure, exact old index/head/marker
CAS and selected worktree proof, with durable barriers. There is no
partial staged index: one complete index CAS at the end. A cooperating
concurrent add can win in the gaps; stale operation must refuse and
preserve newer stage. Complete unreferenced prefix objects may remain;
do not roll them back/delete. Exact resume revalidates the durable
full intent, reaffirms/dedups prior pack records, then appends only
missing records. Existing append may replace catalog inode with same
canonical bytes on all-dedup retry; immutable pack/index inodes are
preserved. Once exact index installed, resume reaffirms without staging
later worktree changes.

This remains bounded raw-only storage, explicit selected leaves, Linux
native pre-alpha. A 64 MiB bundle can still fail aggregate physical
limits (record framing adds overhead). Existing workspace/metadata
bounds apply. Extra partition buffers and full parsing add overhead;
no performance claims. This does not provide an unbounded streaming
transaction or power-loss guarantee. No recursive add, compressed/mixed
write, native directory transitions, GC, or remote parity claim.

## Reproduce

`multi-add.patch` touches only stage-transport main/tests, stage-writer
main and add-workflow main/tests. Apply to an isolated populated Blood
workspace or after coordinated integration into the current source.
Use existing `blood-toolchain/activate.sh`. Native checks/lint/test
for pebble_stage_transport, pebble_stagewriter, pebble_addworkflow.
Build release `blood build --release pebble.addworkflow.main -o
multi-add/pebble-multiadd` from workspace. Do not overwrite previous
measured binaries. Existing add-workflow/test_integration.py accepts
`--binary multi-add/pebble-multiadd`. The additional scripts accept explicit portable binary paths:
```sh
python multi-add/test_multi_add.py --go /path/to/pinned-go-pebble \
  --init repo-foundation/pebble-repo --add multi-add/pebble-multiadd \
  --commit commit-workflow/pebble-native-commit \
  --fast-go /path/to/separately-qualified-go-candidate
python multi-add/test_race.py --init repo-foundation/pebble-repo \
  --add multi-add/pebble-multiadd
``` Only generated synthetic
temporary fixtures. The large original-Go fsck can take minutes;
qualification is untimed. 

The full bounded old Go fsck timed out at 600s on the raw two-pack
fixture, although the interrupted raw prefix fsck, exact original Go staging
index/status and all 4,252 original loose wire comparisons passed. The
separate independent synthetic closure verifier is deliberately *not* a
generic fsck; it checks physical raw pack/index/catalog checksums, each
exact typed canonical envelope, all dependency references and all 66
complete expected file images. It supports only this initial flat tree /
one-commit regular-file fixture with no unreachable objects.

`verify_fixture_closure.py --repo ./synthetic-repo --expected ./original-fixture --mode staged|commit`
