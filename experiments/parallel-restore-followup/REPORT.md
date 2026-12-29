# Plain restore, bounded parallel graph verification experiment

Base source: user's published five-patch Go performance branch, commit
`3c68b654af4909eee5f3e27106af9787184ce770`. Exact local base file Git
blob addresses were checked against that commit; measured baseline binary
is the identical previous benchmark release. Isolated experimental
checkout only; no real repositories or production branches changed.

## Evidence

Actual plain `pebble restore assets/scene.bin` on the five-history
16 MiB mixed fixture (one dirty byte) profiled at 3.023 s wall and
2.79 s CPU. SHA256.blockSHANI 74.19% flat CPU; syscalls 18.64%.
Graph manifest verification 70.97%, GetRef 67.03%, inspectHistory
56.99%, inspectTransaction 74.19%, working-image hash 22.94%
inclusive. These nested figures must not be summed. It is a real
CPU-heavy integrity path, not primarily an fsync or output-write cost.
Earlier counter instrumentation found 15 graph proofs and over 1 GiB
of ordered reconstructed payload on this same logical workload.
No existing checkpoint will be skipped.

## Candidate

Large manifests (at least 1 MiB), under the existing verified empty
pack namespace, validate independent chunk occurrences with bounded
parallel workers (maximum four, at most 1 MiB temporary payload arena
and four 32 KiB scratch buffers). Each occurrence is physically
re-read, checked for typed envelope/address/length/EOF, then supplied
to the ordered raw SHA in exactly the original sequence. Logical
budget/metadata/depth/closure accounting unchanged. A fresh graph
still obtains and rechecks the empty namespace proof and no proof
or accepted bytes persist across graph calls. When resources do not
allow a batch, on one CPU, or for an oversized individual chunk,
the original serial path applies. Existing packed graphs stay serial.
No data model, object ID, serialized metadata, durability or external
CLI change. The prior immutable cooperating-store assumption remains;
no atomic snapshot is claimed against arbitrary other writes during
a proof.

## Qualification

- Dedicated graph test: 1.5 MiB repeated chunk IDs across batches;
  compares generic DFS with candidate graph nodes, state, depth,
  metadata, edges and read budget; exact and one-byte short read
  limits; arbitrary repeated roots; single-CPU fallback; corruption
  after earlier good proof; reconstructed bytes. PASS 0.087 s.
- Dedicated actual repository restore test: injected late physical
  chunk damage at retain-anchor refuses mutation, preserves dirty
  original and journal; repairing only the test-induced corruption
  allows recovery to exact original working target and HEAD. PASS
  0.257 s.
- Full storev2 suite PASS 6.326 s.
- Repository targeted crash/fault/process, foreign-write safety,
  transaction/corruption and filesystem race suite PASS 11.373 s.
- Targeted CLI actual restore/recovery/status/history/filesystem
  staging tests PASS 7.758 s.
- Native Linux/injected failures, not a claim of physical power loss
  or Windows qualification.

Changed files: internal/storev2/graph.go, new
internal/storev2/graph_parallel.go, new
internal/storev2/graph_parallel_test.go, new
internal/repository/restore_parallel_test.go.

Apply parallel-restore.patch in exact five-patch source followed by
`GOFLAGS=-buildvcs=false go build -trimpath -o pebble ./cmd/pebble`.
Profile commands and result under profiles/ and runs/profile/.
The fresh same-fixture benchmark is compare_restore.py, using
compare_graph.py for canonical metadata hashing. Run from this
directory with `--source <completed-history>/fresh-end-to-end/pebble-1
--baseline ./bin/baseline --candidate ./bin/parallel --out <newdir> --runs 3`.
Sibling git-1 fixture comes from the same prior deterministic paired
benchmark. The binary hashes establish exact benchmark provenance
and are not release downloads.

## Fresh paired actual restore results

Three independent timed runs per implementation, one untimed warmup each;
randomized interleaving, warm filesystem, cold CLI processes; only command
elapsed time measured. The fixture is the same 16 MiB mixed binary/source
five-history dataset for all three. A single dirty byte is introduced in
each action. Verification checks identical restored SHA256; both Pebble
copies also check canonical metadata hashes, exact stdout and no journal;
Git independently checks unchanged full five-commit history and clean
status. Git uses its normal default local loose representation, no
global/system configuration, and no page-cache eviction.

| CLI | Median | Min–max |
|---|---:|---:|
| Current five-patch Go | 2.962233 s | 2.876562–3.093069 s |
| Bounded parallel experiment | 2.600134 s | 2.594038–3.099892 s |
| Git | 0.033654 s | 0.032230–0.035338 s |

Raw sample data: runs/paired-restore/report.json. Candidate has
1.14x lower median latency (12.2% less time), but range overlaps
baseline and therefore does not establish a decisive speed win.
Git remains about 77x faster on this workload. This candidate does
not justify additional production concurrency complexity by itself;
recommend keep experimental only and do not update marketing figures
to imply a universal speedup. Existing Go correctness checks all passed.
A larger improvement needs a deliberate repository architecture design
for trusted locally immutable/checksummed storage or a documented
separation of normal restore checkpoints from full-history audit, rather
than silently skipping any currently promised proof.

### Reproduce the exact fixture

From the five-patch source build baseline with Go 1.24.4 and
`-trimpath -buildvcs=false`. Apply the isolated patch and build the
candidate identically. Git 2.56.1 was used. Generate the same fixture:

```sh
python3 generate_fixture.py --pebble /path/to/baseline --out fresh-end-to-end --size-mib 16 --revisions 4 --trials 3
python3 compare_restore.py --source fresh-end-to-end/pebble-1 --baseline /path/to/baseline --candidate /path/to/candidate --out paired-restore --runs 3
```

Profile hook is a separate instrumentation-only patch against the
unmodified baseline source (not the candidate). The CPU-profile text
and raw diagnostic timings are included; the measured candidate was
not instrumented. Public artifacts deliberately omit binaries,
absolute execution paths, and disposable repository contents.
