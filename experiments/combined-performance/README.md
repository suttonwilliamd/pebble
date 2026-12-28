# Combined Pebble performance experiment

This is an isolated Go prototype from `b27e8fbd38d37e4f79c57dc45133321165f36f6e`. It does **not** represent the original/master branch or the Blood port. No user repository modified. Retain the original implementation and recovery guarantees. Both experimental changes separately measured and tested before combining:

1. `large-policy.patch` changes local regular-file staging only: ≥1MiB files use ROCK min64KiB/max256KiB/window48 (same hash/mask/prime). Small files and symlink targets retain default 512B–8192B. New boundaries/IDs may differ for identical bytes; existing canonical readers decode both. Crossing the threshold can lose incremental reuse; candidate shouldn't become a default without policy/versioning decisions.
2. `durability.patch` (the performance agent's qualified candidate2) validates existing and exact incoming immutable object bytes, reuses the same verified anchored Linux inode, and still fsyncs file and directory before acknowledging. No persistent verification cache, removal of required barriers, unchecked stale refs, or change to pack/non-Linux fallback/new-object publication. New source is Linux-specific; existing other-platform behavior is retained. Fault tests are not hardware-power-loss qualification. No candidate3 status/fsck changes included.

## Reproduce

Apply the two patches to a **separate** checkout of the pinned original Go source, build and run:

```sh
git apply /path/to/large-policy.patch
git apply /path/to/durability.patch
go build -trimpath -buildvcs=false -o ./pebble-combined ./cmd/pebble
go test ./internal/storev2 -count=1 -run 'Reaffirm|Duplicate|Durab|Exact|Packed|Corrupt|IngestFile'
python3 benchmark.py --pebble ./pebble-combined --out ./new-run --size-mib 16 --revisions 4 --trials 3
python3 verify_compatibility.py --original /path/to/unmodified-go-pebble --baseline-run /path/to/stock-pebble-run --candidate-run ./new-run --out ./compatibility.json
```

`benchmark.py` alternates actual Git 2.56.1 and actual combined Go CLI (three fresh paired trials; 12 edit timings per tool). Go 1.24.4/Linux amd64, freshly compiled with stated flags. Same deterministic seeded 16MiB binary plus 64 source-like Python files as earlier baseline. Initial commit, four 4KiB in-place asset edits and one appended source line per revision. Working directories freshly copied before timed commands; no page-cache eviction; no CPU pinning, no guarantee on host-level load. Git uses stock defaults, no global/system config, no hooks; matching identities. Git gc tested separately *after* normal operations and metadata measurements. Pebble's format2 CLI has no equivalent pack/gc command. All histories of both modified files were hash-verified, restores checked and fsck completed. Old original Go CLI separately recovered all 30 historical file contents via `show`, confirmed clean status, and verified all 437 stored objects and all refs in each combined repo. Combined targeted store tests passed (`targeted-tests.txt`).

## Results

| Median operation | Fresh paired Git | Combined Go candidate | Earlier stock Go Pebble |
|---|---:|---:|---:|
| Initial add + commit | 0.64710s | 1.62886s | 16.22891s |
| Initial add | 0.63824s | 1.36598s | 8.88485s |
| Initial commit | 0.00886s | 0.36056s | 7.56654s |
| Repeat edit add + commit | 0.64383s | 1.49315s | 18.18027s |
| Repeat edit add | 0.57018s | 0.61937s | 9.11111s |
| Repeat edit commit | 0.07364s | 0.81601s | 9.08331s |
| Dirty status | 0.05458s | 0.26420s | 0.74288s |
| Clean status | 0.01617s | 0.40626s | 1.20843s |
| Restore | 0.06665s | 4.34377s | 11.52156s |
| fsck | 0.31832s | 2.64281s | 7.06243s |

Initial individual samples range Git 0.567–0.778s vs combined 1.493–2.085s. Repeated edit samples range Git0.547–0.774s vs combined0.912–2.155s. Add and commit medians are computed independently; their sum is not the combined operation median. Initial ~9.96x and repeated ~12.18x faster than **earlier** stock Pebble measured on this host, which was not temporally interleaved with this combined run; combined still loses compared with **fresh paired Git** (2.52x initial, 2.32x repeated). Repeat add alone differs by ~8.6%, but median status/fsck/restore still substantially slower. No end-to-end faster-than-Git claim warranted.

| Metadata measurement | Git (loose, pre-gc) | Combined | Git after gc |
|---|---:|---:|---:|
| Logical bytes | 83,966,525 | 17,446,375 | 16,858,579 |
| Allocated bytes | 84,774,912 | 18,849,792 | 16,998,400 |

Metadata excludes working files; allocation includes dirs. Historical growth after initial commit across four edits: loose Git 67,138,735 bytes, combined 607,894 bytes, earlier stock Pebble 242,960 bytes. The larger chunks create ~2.50x the incremental byte overhead versus small chunks (as expected) but reduce unique stored chunk objects from 4,134 to 279 and allocated metadata by about 40.7%. Combined final logical size is ~79.2% lower than loose Git in this deliberately chunk-friendly workload, but Git after stock gc is ~3.4% smaller than combined. This is not a benchmark of all real assets, compressed re-encodes, insertions, remote speed or storage under production usage.

Detailed raw paired samples: `run-16m/report.json`; original Go reader results and object counts: `compatibility.json`. Hashes for patch/source/report/binary provenance in `SHA256SUMS`; binary hash is for verification, no requirement to commit built binary. Do not publish transient repositories, generated assets, caches or toolchain contents.

## Changed source files

- `internal/repository/worktree.go`
- `internal/storev2/store.go`
- `internal/storev2/reaffirm_linux.go`
- `internal/storev2/reaffirm_linux_test.go`
- `internal/storev2/reaffirm_other.go`

Next: independently qualify and measure candidate3 verified-read/forest optimizations; introduce a transactional durable pack ingestion model to reduce true new-object sync costs; profile journal/restore and status. Distinguish genuine safety requirements from redundant work; never remove fsync, digest and ref checks merely to improve chart numbers.

