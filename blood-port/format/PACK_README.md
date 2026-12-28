# PB-BLD-04: read-only packed object reader (Linux)

This side-by-side Blood milestone extends the loose-object graph reader with
the pinned Pebble Go format-2 physical pack grammar. It is a reader, not a pack
writer, index repairer, inventory/fsck, or publication protocol. Source of truth:
commit `b27e8fbd38d37e4f79c57dc45133321165f36f6e`, especially
`internal/storev2/{pack.go,pack_test.go,pack_recovery_test.go,store.go}`.
No actual user repository was accessed or modified.

## Reproduce

```sh
blood check pv2 pv2_cli
blood test pv2
blood lint pv2 pv2_cli
(cd ../format-cli && blood build --release -o ../format/pv2-codec)
go build -o go-fixture go_fixture.go
go build -o go-pack-fixture go_pack_fixture.go
python3 check_packs.py --report pack-results.json
python3 check_graphs.py --go-fixture ./go-fixture --report graph-results.json
python3 check_goldens.py --report golden-results.json
blood test --engine native --seeds 64 -k 'zlib bounded'
blood test --engine vm --fuzz 1000 -k 'zlib bounded'
# Optional streaming memory smoke (requires gcc on Linux):
python3 bench_pack_memory.py --out pack-memory-results.json
```

Reader commands (synthetic/disposable roots only until hardening is complete):

```sh
./pv2-codec copy-object /path/to/repo pv2:chunk:sha256:... > object-envelope.bin
./pv2-codec verify-graph /path/to/repo pv2:commit:sha256:...
```

The original `copy-loose` command remains an alias to the logical object reader,
which now validates every present matching physical representation, loose or
packed. It does not imply dependency closure; use `verify-graph` for closure.

## Exact physical semantics

- `PBPACK\0\1`: 12-byte header, count 1–100,000, sorted unique typed ID records
  with 50-byte header, codec 0/raw or codec 1/zlib, bounded raw/stored lengths,
  exact body exhaustion, 32-byte SHA-256 footer and matching lowercase file name.
  Maximum pack size is 1 GiB. Every discovered pack's physical bytes are hashed.
- `PBINDX\0\1`: exact count/pack digest/58-byte index entries with verified checksum,
  raw/stored/codec/offset equality with the actual scanned record headers.
  Missing, oversized, stale-offset or checksum-invalid derived index triggers
  **in-memory** logical validation of all pack records, matching Go recovery.
  No repair, loose regeneration, or metadata publication occurs.
  An inaccessible/nonregular index or orphan index is rejected.
- `PBCATL\0\1`: bounded exact count, sorted distinct pack names, checksum and
  membership verification. Absent or lagging catalog is permitted; references to
  missing packs, malformed bytes, count/checksum errors are refused.
- Native Blood stdlib zlib decoder uses both a hard expected raw-size cap and an
  explicit compressed-block bound derived from stored size; checks Adler32,
  exact decoded length and exact consumed compressed bytes. Compressed trailing
  bytes or concatenated streams, unsupported codecs, size bombs, bad checksums
  and wrong logical IDs are rejected.
- A valid loose copy never hides a corrupt physical pack, and a valid pack never
  hides a corrupt loose copy. Every packed representation of a requested typed
  ID is validated. With valid matching index, unrequested logical object bodies
  are not independently decoded, just as in Go; physical checksums/framing are
  checked for the entire pack. When index recovery is needed, every logical
  record is validated before accepting the derived index failure.
- Raw Linux directory cursors enumerate bounded 32 KiB chunks, counting before
  collecting entries and checking raw byte prefixes. Malformed UTF-8
  `pack-* ` namespace names cannot be silently skipped. Pack leaves, catalog and
  index use descriptor-relative no-follow ordinary-file reads, and the root
  path and metadata chain reject symlink traversal.

## Streaming and batching experiment

A top-level operation scans each physical pack once in 32 KiB positioned reads,
checks framing/footer/name and stores a bounded entry table. It then binary
searches each pack's entries for requested IDs, reopening only matching packs,
checking the saved dev/inode/stat metadata before and after the bounded record
read, rechecking the 50-byte record header, and verifying logical address and
schema. This avoids rehashing a pack from scratch for each chunk in a graph.
Logical object bodies are not cached; compressed input and decoded output for one
record are bounded by the upstream per-object limits. This is not a full
transactionally pinned snapshot of concurrently hostile changes.

Synthetic raw-pack memory smoke: five native wait4 repetitions each, warm
filesystem cache, same 1 MiB requested object, stdout discarded:
| Physical pack bytes | Median wall | Median peak RSS |
|---:|---:|---:|
| 4,194,600 | 6.46 ms | 3,132 KiB |
| 33,556,492 | 28.89 ms | 3,132 KiB |

8× physical pack bytes did not increase median observed peak memory. This is a
single implementation streaming measurement, not a speedup claim versus Go or
Git, nor a cold-disk/durable-publication benchmark.

## Verification and remaining limits

- **65/65** read-only pack cases pass using independent Go-generated raw/zlib
  packs plus exact synthetic adversarial physical checksums/footer names.
  Pack-only graph/copy, mixed and duplicate representations, derived metadata
  recovery, catalog and physical corruption, raw non-UTF8 namespace attacks,
  symlink files, oversized sparse file, zlib bomb/trailing/concatenated/bad Adler,
  and eight graph-only canonical failures in packed form.
- Existing **124/124 graph** and **164/164 codec** regression cases pass.
  Ten Blood tests pass, lint reports zero findings, and zlib consumed-boundary
  property passed 64 native seeds and 1,000 VM fuzz cases. The original Go
  writer's test suite remains the interoperability oracle; this harness adapts
  its read-only cases and does not claim Go fault-publication tests executed.
- All successful fixture snapshots and corruption/recovery snapshots remain
  byte/path unchanged. Only the independent fixture generator writes temporary
  synthetic test repositories. The reader never publishes or repairs.

Remaining: write-side pack/index/catalog durability, exact inventory validation
of all unreachable logical copies, writer locks, secure transaction/race/fault
tests, bounded streaming logical chunk decoding and restoration, Windows support,
Git migration and remote protocol. The pre-alpha Blood SHA/crypto stack still
requires independent production audit. Session-scoped pack scan reuse assumes
cooperating immutable writers; saved stat checks catch ordinary file changes but
are not a cryptographic snapshot against hostile concurrent metadata manipulation.
Keep the original Go implementation and existing repositories intact.
