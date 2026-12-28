# Pebble's ROCK: Go and Blood experiment

Standalone ports of the actual ROCK content-defined chunking core from Pebble commit `b27e8fbd38d37e4f79c57dc45133321165f36f6e`. This is not a full VCS implementation. Both ports use the same default policy and stream input, emitting offset, chunk length and lowercase SHA-256 as tab-separated rows.

- `literal/`: literal Blood port.
- `optimized/`: Blood version avoiding repeated scans of overlapping 64-byte zero-transition windows while preserving hash-before-lookahead behavior.
- `go-oracle/`: CLI calling the original Go ROCK library.
- `go-optimized.patch` and `testdata/boundary_optimization_test.go`: equivalent optimization and randomized test for a separate copy of Go. Not applied to Pebble itself.

## Results (December 28, 2026)

Blood 0.0.26, Clang 19.1.7, Go 1.24.4, Linux x86-64/glibc 2.41. Each of four paired experiments used 59 compatibility/error cases, including byte-exact successful outputs and independently verified SHA-256 and complete coverage. Both Go versions passed upstream ROCK tests; optimized Go passed 5,000 randomized checks against its original boundary function. Optimized Blood passed 5 tests, zero lint findings, 64 native property-test seeds and 1,000 VM fuzz cases.

Seven warm-cache randomized/interleaved timing runs per workload; peak RSS measured using Linux wait4. End-to-end includes input reads, chunking, SHA-256 and TSV formatting, not VCS/store operations. Error cases verify the commands fail without emitting rows, not byte-identical error text.

| Synthetic workload | Original Go vs literal Blood (MiB/s) | Original vs optimized Go (MiB/s) | Optimized Go vs optimized Blood (MiB/s) |
|---|---:|---:|---:|
| 8 MiB random | 173.8 / 181.8 | 176.2 / 270.3 | 328.2 / 368.2 |
| 8 MiB text | 30.5 / 35.0 | 30.5 / 274.3 | 281.4 / 314.3 |
| 8 MiB mixed | 42.6 / 57.7 | 42.4 / 305.1 | 268.7 / 329.2 |
| 4 MiB zeros | 21.6 / 32.8 | 21.4 / 254.1 | 199.1 / 293.6 |

These are separately paired runs, not a single three-way benchmark. Optimized Blood leads optimized Go by roughly 12–47% in these medians. The ranges overlap, and the dramatic earlier speedup is mostly an algorithmic improvement that also works in Go. Optimized Go peak median RSS 2,068 KiB; Blood 916–924 KiB. Unstripped executable sizes: 2,550,141 versus 192,944 bytes. See raw samples in `results/`.

## Reproduce

From the root of this experimental branch on Linux, with Go >=1.21, Blood 0.0.26, Clang >=16, GCC and Python 3:

```sh
E="$PWD/experiments/blood-rock"
go test ./internal/rock
go build -trimpath -buildvcs=false -o "$E/go-original" ./experiments/blood-rock/go-oracle
(cd "$E/literal" && blood check && blood test && blood build --release -o "$E/blood-literal")
(cd "$E/optimized" && blood check && blood test && blood lint && blood build --release -o "$E/blood-optimized")
python3 "$E/compare.py" --go "$E/go-original" --blood "$E/blood-literal" --out "$E/comparison-literal.json" --runs 7
python3 "$E/compare.py" --go "$E/go-original" --blood "$E/blood-optimized" --out "$E/comparison-optimized.json" --runs 7

CONTROL="$(mktemp -d)"
git worktree add --detach "$CONTROL" HEAD
git -C "$CONTROL" apply "$E/go-optimized.patch"
cp "$E/testdata/boundary_optimization_test.go" "$CONTROL/internal/rock/"
(cd "$CONTROL" && go test ./internal/rock && go build -trimpath -buildvcs=false -o "$E/go-optimized" ./experiments/blood-rock/go-oracle)
python3 "$E/compare.py" --go "$E/go-original" --blood "$E/go-optimized" --go-label 'original Go ROCK' --blood-label 'optimized Go ROCK' --out "$E/comparison-go-control.json" --runs 7
python3 "$E/compare.py" --go "$E/go-optimized" --blood "$E/blood-optimized" --go-label 'optimized Go ROCK' --blood-label 'optimized Blood ROCK' --out "$E/comparison-language-control.json" --runs 7
```

Generated inputs and compiled binaries are intentionally excluded. The ports accept the default Go mask/prime/target and valid custom size policies, but not arbitrary mutation of Go's exported mask, prime or target. This experiment does not verify Pebble storage, authentication, repository restoration, or remote protocol. Blood is pre-alpha and its crypto implementation is unaudited; verify it independently before relying on it for actual repository integrity. No existing repository implementation or data is changed by this experiment.
