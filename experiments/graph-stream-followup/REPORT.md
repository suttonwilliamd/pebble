# Graph-local manifest streaming follow-up

## Scope and evidence

This is an isolated Go candidate on the exact four-patch combined experiment (large-file chunk policy, identical-object durability, read forest, empty-pack proof; excludes optional restore-pin candidate5). Base upstream commit b27e8fbd38d37e4f79c57dc45133321165f36f6e. Linux amd64 / Go 1.24.4. No production branch, real user data or remote repo mutation.

The existing DFS validates each unique typed Chunk as a graph node, then Manifest reconstruction reads chunks again to validate the whole-file raw digest. Repeated chunks must appear in exact reference order, including repeated shared page IDs. In baseline instrumented combined restore on 16MiB binary + 64 source-like files, five revisions:

- 4.047s wall, 3.86s CPU samples; hardware SHA256 block 2.67s / 69.17%, syscall 0.84s / 21.76% flat.
- 15 graph verifications, 23,105 object loads. 4,185 first DFS chunk validations contain **260,568,795 payload bytes** (~248.5 MiB).
- Reconstruction (all paths, including staged output and any link checks) reads 16,539 ordered chunks, **1,275,631,381 payload bytes** (~1216.5 MiB).
- The candidate aims to remove at most those unique DFS payload reads (not raw manifest hashes and not repeated chunks). Every remaining manifest occurrence still hashes its typed envelope and raw body. Diagnostic counters and wall/CPU measurements include nested intervals; do not sum inclusive times.

Raw diagnostic profile: `profiles/cpu.pprof`, `profiles/chunk-profile.json` (two payload counters normalized to explicit payload_bytes fields from instrumentation's generic numeric field). The instrumented binary is not the release benchmark binary.

## Candidate6: one physical first read, same ordered proof

Inside a graph's existing fresh zero-pack namespace proof only, the Manifest's bounded page/chunk subwalk performs first logical Chunk validation and supplies its payload to the raw file SHA in **the same read**. Previously encountered chunks are still physically read and validated on every ordered occurrence. There is no payload cache. All metadata, nodes, edge counts, deepest-path audit, exact per-root logical read budget (including notional original extra read), state, closure and subsequent durability dependencies are recorded identically. Reconstructing a complete manifest still checks page totals, canonical partition, actual chunk lengths, typed addresses, envelope EOF, raw whole-file checksum, context cancellation. Output/checksum from an invalid object remains provisional and the graph fails.

Standalone Chunk and ManifestPage roots use the original DFS. Nonempty physical pack namespaces retain original DFS and physical duplicate checks. Existing pack proof must be established/rechecked fresh; newly published or corrupt pack/catalog namespace fails as before. Missing loose objects still take standard load fallback and fail if no valid source. Separate Inventory physical validation is unchanged. No subsequent independent history/recovery validation call is skipped. The preexisting cooperating-immutable-store assumption remains; this is not an atomic snapshot against arbitrary external mutation after an object's final read. Later checkpoints freshly verify current physical bytes.

## Same-host paired uninstrumented read evidence

Exact same completed synthetic repo copied independently, cold process startup, warm filesystem, one warmup each, three randomized-interleaved runs per binary and operation. Restore flips a byte first; every run checks exact asset hash, full canonical metadata hash, same stdout and no active journal. Candidate binary and four-patch binary built with `-trimpath -buildvcs=false`.

| Operation | Four-patch median | Fused graph median | Result |
|---|---:|---:|---|
| Clean status | 0.1869 s | 0.1888 s | no demonstrated gain |
| fsck | 0.7834 s | 0.6929 s | 1.13x, 11.6% less time |
| Plain restore | 3.3605 s | 2.8514 s | 1.18x, 15.1% less time |

Ranges in seconds: status old .1847–.2143/new .1724–.1964 (overlap); fsck old .7721–.9158/new .6916–.7042 (nonoverlap); restore old 2.96336–3.51214/new 2.84110–2.96305 (barely nonoverlap; no universal guarantee). `runs/paired/report.json` records all samples. Direct same-host before/after evidence; not a claim that this release beats Git.

## Qualification

Focused test family compares fused and generic DFS exact nodes, state, graph metadata, edges, depth, remaining logical read allowance for multi-root and shared/repeated full pages/chunks, empty file, standalone page/chunk roots; exact threshold/read-boundary behavior; resource limits for object count, metadata, edges, depth, read budget; raw checksum/page/chunk length/partition corruption; malformed/truncated/trailing/misaddressed/absent chunk; fresh graph corruption; nonempty packed-only and good-loose-plus-corrupt-packed duplicate. First focused test pass 0.500s; with explicit object-count case 0.377s. Full storev2 suite PASS 19.059s including all existing pack, fault/durability and golden tests. Native recovery and CLI qualification details follow.

## Source and reproduce

Only `internal/storev2/graph.go` and new `internal/storev2/graph_stream_test.go` modified. Apply `candidate6-graph-stream.patch` following the four exact earlier patches, without optional restore-pin candidate5.

```sh
patch -p1 < candidate6-graph-stream.patch
GOFLAGS=-buildvcs=false go build -trimpath -o pebble-five-patch ./cmd/pebble
GOFLAGS=-buildvcs=false go test ./internal/storev2 -count=1
python3 compare_graph.py --source <synthetic>/run-16m/pebble-1 \
 --baseline <four-patch-binary> --candidate ./pebble-five-patch --out runs/paired-read-new --runs 3
python3 benchmark.py --pebble ./pebble-five-patch --out runs/fresh-end-to-end --size-mib 16 --revisions 4 --trials 3
python3 verify_compatibility.py --original <original-go-pebble-binary> --baseline-run <stock-run> \
 --candidate-run runs/fresh-end-to-end --out compatibility.json
```

Native targeted repository recovery/fault/process-kill/race and restore/preview suite PASS (37.497s), actual built CLI regression suite PASS (7.671s). Logs `profiles/recovery-tests.txt` and `profiles/cli-tests.txt`. These are Linux native and injected failures, not physical power-loss or cross-platform qualification. Full combined end-to-end and old reader check follow.

## Fresh five-patch complete Git/Go benchmark

The exact qualified candidate source (excluding optional candidate5), same harness as the earlier experiment, fresh paired Git 2.56.1 vs five-patch Go, n=3 each. Seed 20261228; 16MiB binary + 64 generated source-like files; four localized 4096-byte edits and one line append per revision, five commits total. Normal Git compression/defaults, global/system config disabled. Alternating fresh repo order, process startup included, generated inputs outside timer; no page-cache eviction, CPU pinning, or isolated hardware guarantee. Each repo independently verified both changed historical files in all five revisions, exact restore result and fsck. Raw data `runs/fresh-end-to-end/report.json`.

| Median operation | Fresh Git | Five-patch Go | Earlier 4-patch Go* | Earlier stock Go* |
|---|---:|---:|---:|---:|
| Init | 0.00406s | 0.01626s | 0.01395s | 0.01784s |
| Initial add + commit | 0.56851s | 1.07898s | 1.56132s | 16.22891s |
| Initial add | 0.52069s | 0.92617s | 1.31435s | 8.88485s |
| Initial commit | 0.00941s | 0.19390s | 0.26755s | 7.56654s |
| Repeat edit add + commit | 0.61836s | 1.19758s | 1.35889s | 18.18027s |
| Repeat edit add | 0.52556s | 0.51061s | 0.63798s | 9.11111s |
| Repeat edit commit | 0.08525s | 0.69525s | 0.79132s | 9.08331s |
| Dirty status | 0.04867s | 0.11427s | 0.13856s | 0.74288s |
| Clean status | 0.05063s | 0.21856s | 0.22391s | 1.20843s |
| Restore | 0.07308s | 3.40785s | 3.90913s | 11.52156s |
| fsck | 0.33626s | 1.06377s | 1.08193s | 7.06243s |

*Earlier columns are separate prior sessions, so absolute differences can reflect host variation. The same-session read comparison above isolates candidate6's contribution. Add/commit medians computed independently, so their sum need not equal combined median. Fresh sample ranges: initial combined Git .455–.596s, Go .972–1.296s; repeated combined Git .453–1.033s, Go .648–1.782s. Repeat add median is slightly smaller for Go, but Git .425–.679s vs Go .308–.958s ranges overlap substantially; **no demonstrated Git speed win**. Git is faster on all other measured medians for this workload. Five-patch Go's initial/repeated combined medians are ~15.0x/~15.2x lower than the separately measured original Go stock values, not a same-session language comparison and not a claim of universal performance. The prior prototype's much larger reduction comes primarily from earlier write/chunk-policy changes, not the fused graph alone.

| Final metadata | Git loose | Five-patch Go | Git after default gc |
|---|---:|---:|---:|
| Logical file bytes | 83,966,522 | 17,446,375 | 16,858,578 |
| Allocated filesystem bytes | 84,770,816 | 18,853,888 | 16,998,400 |

Go canonical metadata size unchanged vs four-patch source (same chunk policy and logical format). Packed Git remains ~3.4% smaller than Go logical metadata; Git loose metadata much bigger on this fixture. Larger chunk policy still changes new object IDs relative to original small chunk policy; candidate6 itself changes no IDs, persistent bytes, durability, or format. No remote benchmarks. No claim about production use.

Prior four-patch qualification/source remains available separately. This exact five-patch source passed all storev2 and targeted native/CLI gates listed above, and actual fresh five-history run tests. The candidate is suitable for separate review without merging to master; user may decide how/when to adopt. Experimental binary hashes document provenance only and should not be published as portable releases.

### Original-reader compatibility and canonical object identity

The unchanged upstream Go CLI, pinned to the original source, successfully opened all three five-patch synthetic repositories, retrieved both altered files for all five historical revisions (30 independent hash comparisons total), reported clean status and verified all **437** stored objects and references with fsck in each. In all three corresponding histories, every noncommit canonical object address and record SHA256 also matched the four-patch source exactly (432 records per repo). Commit IDs are intentionally excluded from this separate comparison because commit timestamps differ across fresh runs. Each five-patch repo contains 279 chunk objects, versus 4,134 with original small-file chunk policy. See `compatibility.json`.

Reproducibility checksums are in `SHA256SUMS`. The benchmark report contains no customer paths or real data. Source, patches, harnesses, exact logs and JSON reports are separate from transient binaries and generated repository contents. No upstream publication performed here.

The same-policy noncommit equality check is independently reproducible:
```sh
python3 compare_canonical.py --before <four-patch-run> --after runs/fresh-end-to-end --out canonical-compatibility.json
```
