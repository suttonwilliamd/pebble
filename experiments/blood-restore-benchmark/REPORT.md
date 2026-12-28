# Native Pebble Blood public restore: matched 1 MiB fixture

Actual serialized uninstrumented release measurements. Three trials per
tool, fresh disposable synthetic repositories, identical selected files
and edit sequence. Separate 1 MiB dataset, **not** the existing 16 MiB
Git/Go comparison. Blood is the experimental branch at
`a77344fad3bc69a00ab3636d99464f8b1ee17bb4`, built with native Blood
0.0.26 and Clang 19, Linux x86_64. Original Go source
`b27e8fbd38d37e4f79c57dc45133321165f36f6e`; five-patch optimized Go is
the qualified candidate6 used for the earlier 16 MiB comparison, now
measured again on this 1 MiB dataset. Git 2.56.1.

| Tool | Median wall time | Range | Raw trials (seconds) |
|---|---:|---:|---|
| Stock Git | 5.200 ms | 4.111–6.022 ms | .006022035, .004110838, .005199713 |
| Original Go Pebble | 0.740017 s | 0.641796–0.804409 s | .740017336, .804409284, .641796452 |
| Optimized Go Pebble (five patches) | 0.269149 s | 0.250009–0.279398 s | .269148574, .250009493, .279397647 |
| Native Pebble Blood public CLI | 1.067564 s | 0.980581–1.346653 s | 1.067564439, .980581034, 1.346652926 |

Blood is slower for this operation in this build, approximately 3.97× the
optimized Go median. These are observed wall-clock medians, not language
benchmarks or universal rankings. They include process startup and the
public native launcher/helper exec, full ordinary restore and durability
journal publication/cleanup. No fixture creation, initial staging/commit,
history verification or dirty-byte preparation included in the timer.
No cache eviction or CPU pinning. Randomized serialized interleaved
tool order; no instrumentation in timed trials.

## Matched workload and qualification

Seed 20261228, one deterministic 1,048,576 byte random binary at
`assets/scene.bin`, 64 generated source-like files and common ignore
config, initial commit plus four localized 4,096 byte edits and one
source line appended each revision. All histories created from identical
bytes; native Blood uses actual native public init/add/commit with
explicit intent directories and exact fixed metadata. Original Go and
Git use stock defaults; optimized Go uses its different >=1MiB chunk
policy. Restore a dirty one-byte edit to HEAD of the final committed
asset. No unrelated working files changed.

Initial asset SHA-256:
`782a0fd12f955501aac9e075eacede5fde42dd12bc9986cb4511142797494e81`.

Final HEAD / restored asset SHA-256:
`13a10dcfb3e86753a6e840dedf0a4c8df143b4c5afffe414f5b87e926b802ad0`.

All twelve restores returned correct bytes. All twelve histories passed
an independent old Go/Git reader for both changed files at each of five
revisions (120 historical content hash checks), clean status and fsck.
Each Blood repository verified 500 stored objects and references in
unchanged original Go. Logical marker/HEAD/index/ref and immutable packs
were unchanged across each Blood/Go restore; no active journal remained.
A separate actual public Blood restore with injected failure after
durable journal publication recovered exact bytes through
`recover-nested` and again passed original Go fsck (500 objects).
`run-1m/report.json` contains every sample, exact hashes of all ten
matching Blood bundle executables and other binaries, verification
results, machine/kernel, and verified=true.

The implementation is still a bounded native experimental single regular
nested-leaf restore, not general checkout, directory restore, merge, or
an equivalent all-feature Git replacement. No real user repositories,
network services or production data were used.

## Reproduce

Build exact pinned native workspace and original/optimized Go binaries
using their respective checked-out documentation; use stock Git. The
optimized Go candidate is original source plus qualified large-file
ROCK policy, duplicate object durability, graph read-forest, anchored
empty-pack proof, and graph-local manifest streaming patch; its
binary hash is recorded. The copied `benchmark_native.py` is the
existing deterministic fixture generator/utility harness from the first
native three-way benchmark. It is identical to that source. Paths are
explicit arguments, no environment-specific absolute path needed.

```sh
python3 benchmark_restore.py --approved-timing \
  --out new-disposable-1m --source /path/to/blood/source/checkout \
  --go-original /path/to/pinned/original/pebble \
  --go-optimized /path/to/qualified/five-patch/pebble
```

Only use --approved-timing after reserving an exclusive measurement
interval. The original Go packed history oracle is deliberately untimed,
and may take several minutes. The script refuses an existing output
directory, installs matching prebuilt helpers and makes synthetic
histories under that output. Raw report is `new-disposable-1m/report.json`.
