# 16 MiB Pebble restore-only comparison on identical Go-origin stores

This is a **separate restore-only lane**, not the fully native 1 MiB
history and not a claim that current Blood ingestion can build the
entire original 16 MiB fixture as one batch. Blood and Go restore
independent copies of the exact same previously qualified optimized
Go-origin loose-object history. Git creates an independent stock
repository from the same seed, selected files, edit sequence, and
ordinary committed HEAD. All inputs synthetic and disposable.

Baseline Blood source a77344fad3bc69a00ab3636d99464f8b1ee17bb4;
candidate is the isolated materialization session described in
session-candidate/REPORT.md. Original Go source is
b27e8fbd38d37e4f79c57dc45133321165f36f6e; timed Go is the exact
five-patch graph-stream candidate previously used for the public
16 MiB Git/Go comparison (not a newly unqualified Go version).
Linux x86_64, Git 2.56.1, native Blood 0.0.26 / Clang 19.
Every actual public native Blood invocation includes native launcher
exec plus the matching release nested restore helper and complete
restore transaction. Only candidate nested restore helper differs.

| Tool | Median | Range | Three samples (seconds) |
|---|---:|---:|---|
| Git (fresh stock) | 82.913 ms | 37.385–86.792 ms | .037384558, .082913395, .086791702 |
| Optimized Go Pebble | 2.985778 s | 2.937312–2.990309 s | 2.990309402, 2.937312158, 2.985777540 |
| Frozen Blood restore of Go-origin store | 3.786897 s | 3.384305–3.974704 s | 3.974703811, 3.786897453, 3.384304911 |
| Session Blood restore of Go-origin store | 3.420343 s | 3.413185–3.646515 s | 3.646515491, 3.420342908, 3.413184550 |

On this shared loose-store workload, candidate median is ~9.7% lower
than frozen Blood. Ranges overlap, so do **not** claim a conclusively
demonstrated speedup here; no language or universal superiority claim.
Optimized Go still has the faster observed median. This lane is not
the same representation as native Blood raw-packed 1 MiB history,
where the same candidate reduces repeated whole-pack physical read
cost and measured 2.79× median improvement in a separate paired run.

## Method

Seed 20261228; deterministic random binary 16,777,216 bytes at
assets/scene.bin, 64 source-like files and shared ignore config,
initial commit plus four revisions with a localized 4096-byte binary
edit and one changed source line per revision; five commits. Three
paired trials; each Go-origin copy from corresponding previously
qualified independent five-patch Go synthetic history. Git fresh
stock histories, same expected content, global/system configuration
disabled; no post-commit gc. A single disposable dirty byte flipped
before each ordinary restore to final committed HEAD. Timings are
serialized randomized interleaved wall-clock including process
startup, output and actual durability barriers; setup, dirty edit,
hash and independent historical verification excluded. No cache
eviction or CPU pinning. The complete matched source repository
canonical history and working files are independently verified outside
the timer with pinned original Go and stock Git; all three Pebble
variants operate on exact same loose-object physical and logical
history. All twelve restored bytes exact; immutable metadata
unchanged and no active journal for every Pebble restore. Final report
verified=true: all 120 independent historical content hash checks, clean
status and fsck passed; pinned original Go verified 437 stored objects and
all references for each of the nine Pebble repositories. Final restored
asset SHA-256 dafa01f55442753f7790648453cf6b55741b0161af3b36401329b150e1050ef5.

The current native Blood bounded stage transport was separately
preflighted on the exact native 16 MiB fixture. Full initial 66-file
selection rejects batch-count; asset-only selection succeeds with
4,057 records and 17,162,679 bytes under the 4,096-record cap. Splitting
staging into two explicit adds could permit actual native history
creation, but it was not claimed or timed here. Native raw-packed
16 MiB restore baseline repeated whole pack scans were not run merely
to fill a table. This separate compatible-store test does not hide
the native transport limitation.

## Reproduce

Need reproducible previously verified five-patch Go 16 MiB history
directory (three pebble-1 to pebble-3 repos, its seed.bin and report.json),
the baseline native bundle produced by benchmark_restore.py, and
qualified isolated candidate nested helper. Existing five-patch report
describes actual same-seed Go creation and source patches. No machine-
specific path required. All paths explicit args; timers only after
exclusive reservation.

```sh
python3 benchmark_go_origin_16m.py --prepare \
  --out new-go-origin-16m --baseline /path/to/reproduced/run-1m \
  --origin /path/to/qualified/five-patch/16m-run \
  --candidate-helper /path/to/pebble-nestedrestore \
  --go-original /path/to/pinned/original/go-pebble \
  --go-optimized /path/to/qualified/five-patch/go-pebble
python3 benchmark_go_origin_16m.py --approved-timing \
  --out new-go-origin-16m --baseline /path/to/reproduced/run-1m \
  --origin /path/to/qualified/five-patch/16m-run \
  --candidate-helper /path/to/pebble-nestedrestore \
  --go-original /path/to/pinned/original/go-pebble \
  --go-optimized /path/to/qualified/five-patch/go-pebble
python3 benchmark_go_origin_16m.py --verify-only \
  --out new-go-origin-16m --baseline /path/to/reproduced/run-1m \
  --origin /path/to/qualified/five-patch/16m-run \
  --candidate-helper /path/to/pebble-nestedrestore \
  --go-original /path/to/pinned/original/go-pebble \
  --go-optimized /path/to/qualified/five-patch/go-pebble
```

The parent baseline portable harness benchmark_restore.py and fixture
helper benchmark_native.py must be colocated with this harness.
No changes to any upstream or actual user repo.
