# Optional Stage/Commit exact-pin experiment

## Scope

A narrowly scoped Go experiment on the **five-patch** graph-stream candidate, excluding optional candidate5 restore-pin. No master/branch/publication or live repository change. Two one-line behavior changes (with explanatory comments) use existing `r.indexAt(head,base)` under the existing worktree guard, rather than `r.index()` which obtains another independent current HEAD verification; Stage validates staging against the exact selected base, Commit against its exact selected parent. All actual `WriteIndex` and `UpdateRef` closure validation, expected HEAD/ref checks, working-file ownership checks, barriers, journal/prepared commit, and error paths at publication remain. No across-checkpoint cache, no canonical-format or object-ID change.

A separate proposed optimization (same-operation ReadIndex root sharing) is **not implemented**. Although union graph accounting with original-root limits/depth fallback can be made resource-safe, on the ordinary mutable store one cannot establish exact previous sequential failure semantics if shared nodes mutate between originally distinct walks. Do not claim equivalence absent protected immutable generation.

## Baseline evidence before changing code

Diagnostic instrumented five-patch run of one extra deterministic 4KiB edit + one appended line on prior five-history 16MiB synthetic fixture (diagnostic timings, not release). Stage took 1.3777s inclusive, with two current/GetRef totaling .2866s, four graph verifies .4708s, CreateManifest .5944s, WriteIndex .4729s, 210 Put .4518s, one make-durable .2872s. Neutral ReadIndex negligible. Commit .8851s inclusive, with two current/GetRef totaling .3101s, one ReadIndex .1640s, nine graph verify .8059s, two WriteIndex .2367s, UpdateRef .1689s, make-durable twice .0674s. Nested spans overlap; don't add. Duplicate initial current/GetRef estimated one ~.14–.16s from those counters. The narrow change keeps prior single Index read and fresh publication verification. Raw profiling counters in `runs/paired/profiles`; binary CPU profiles are not included.

## Paired release results (no broad claim)

Fresh independent copies of identical completed five-history synthetic fixture, one additional identical 4KiB edit at fixed offset and one source-like line append. One warmup per implementation then n=5 randomized interleaved pairs; both binaries Go 1.24.4 with -trimpath -buildvcs=false, same host, no CPU pin or page cache eviction. Actual command timings include process startup. Status before add; post-commit new HEAD and prior HEAD asset/source independent hashes, clean status and fsck; identical noncommit canonical records/IDs, neutral HEAD/index/format checks and equal add stdout across every pair. Profile uses separate instrumented binary, excluded from timings.

| Operation | Five-patch median | Pin candidate median | Median delta |
|---|---:|---:|---:|
| Repeat add | 1.2308s | 1.0591s | 14.0% lower |
| Repeat commit | .8659s | .7292s | 15.8% lower |
| Combined | 2.0616s | 1.7982s | 12.8% lower (1.15x) |

All five-sample ranges overlap: add old1.092–1.261s vs new.815–1.464s, commit old.831–.916s vs new.666–.976s, combined old1.967–2.177s vs new1.481–2.332s. 4/5 paired combined runs lower, not decisive or universal. This is a sixth revision on a previously completed fixture and not identical to previous fresh 4-edit workload or a Go/Git comparison. Keep as optional independent experiment. Do **not** update previous broad benchmark headline.

## Qualification

New focused 4 adversarial scenarios PASS (.418s): stale index after external store HEAD update rejected before processing for both Stage and Commit; direct external HEAD changes at `index-publish` / `commit-publish` after initial processing refused by actual publication checks, preserve prior main branch, original staged bytes, working bytes and externally selected HEAD. Broad native/store/CLI regression logs follow after completion. No hardware/cross-platform claims.

## Reproduce

```sh
patch -p1 < candidate7-stage-commit-pin.patch # apply after five-patch source
GOFLAGS=-buildvcs=false go build -trimpath -o pebble-pin ./cmd/pebble
GOFLAGS=-buildvcs=false go test ./internal/repository -run '^TestStageCommitPin' -count=1 -v
python3 compare_stage_commit.py --source <five-patch-run>/fresh-end-to-end/pebble-1 \
 --baseline <five-patch-release> --candidate ./pebble-pin --out runs/paired-new --runs 5
```

Files: two changes `internal/repository/index.go`, new `internal/repository/stage_commit_pin_test.go`; harness imports existing reproducible benchmark digest helper. Paired report `runs/paired/report.json`. No additional code planned pending Blood first end-to-end and scope review.

Final exact candidate qualification: complete storev2 suite PASS 18.125s; broad repository staging, prepared interruption, stale/old consumer, process/fault recovery, filesystem mutation/ownership, explicit revision restore tests PASS 42.593s; actual built CLI checkout/status/staging/revision/filesystem regression PASS 9.378s. Logs `profiles/{store-tests,repository-tests,cli-tests}.txt`. These are Linux native/synthetic tests, not hardware power-loss or non-Linux qualification. No proposed default or updated site headline.
