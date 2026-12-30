# Historical prepared selection: isolated experimental qualification

Source baseline: `344b5a8935a60900b82a7240d87e7c9b95ea8724`, exact archive; Blood 0.0.26 #9278c48e / Clang 19.1.7. Only `pebble-nestedrestore` was rebuilt in a copied 11-helper native bundle. Its isolated source patch is `source.patch`. No active source/branch or release modification.

## Correctness

- All-workspace native type-check passed.
- Focused native codec/nestedrestore: 23/23, zero skipped.
- 33 dedicated exact historical cases, including four actual SIGKILL recoveries, three named checkpoint raw pack corruption cases, eight observed mid-proof pack/index/catalog/branch/index-inode/refs/objects mutation or rebind races.
- 45 inherited native/Go v4 nested regular restore transactions (optional external Go process-helper was not supplied; inherited helper-dependent cases not claimed).
- 37 inherited HEAD selection, strict fallback and mid-proof race cases.
- Every timed and diagnostic native restore validates full worktree selected result and unrelated tracked/ignored/untracked contents, immutable canonical metadata and both original dirty archived file images; active journal absent after success.

## Matched exact historical fast path

| Fixture | Baseline wall median | Candidate wall median | Baseline child CPU | Candidate child CPU | Pack read bytes (diagnostic) | fsync |
| --- | ---: | ---: | ---: | ---: | --- | ---: |
| 16 MiB, 5 rev | 2.054367 s | 0.510821 s | 2.017490 s | 0.484130 s | 1,056,989,674 → 349,976,612 | 20→20 |
| 1 MiB, 20 rev | 0.465217 s | 0.081131 s | 0.443858 s | 0.064495 s | 169,758,365 → 34,062,348 | 20→20 |

Historical exact typed source only: 4.02x and 5.73x median wall speedup. All three pairs faster in each workload. Same downstream physical pin costs: redundant selected current/source graph validation before mutation is the removed work. Separate native libc diagnostics count lower-bound user-visible reads/calls, not physical disk I/O or full time. Native recovery reopens independent proof after process death.

## HEAD control (additional 8 interleaved pairs per fixture)

| Fixture | Baseline wall median | Candidate wall median | Baseline child CPU | Candidate child CPU | Paired median candidate/base wall | Paired median CPU |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 16 MiB, 5 rev | .611321 s | .558528 s | .580675 s | .527349 s | .9565 | .9563 |
| 1 MiB, 20 rev | .085972 s | .078422 s | .066035 s | .066773 s | .9754 | 1.0535 |

Each input copy, operation and all verification uses the same source and same compiler-bundle hashes; variable order alternates. 16 MiB HEAD candidate faster in 5/8 CPU and wall pairs; 1 MiB HEAD candidate faster in 4/8 CPU and 5/8 wall pairs. HEAD pack bytes and fsync counts agree exactly (349,972,867 B / 34,058,498 B and 20 fsyncs). Initial smaller HEAD cohort showed noisy conflicting 16 MiB medians; later expanded control does not show consistent regression but long-history child CPU control is not conclusive (two candidate outliers). Keep isolated; do not adopt on ambiguous HEAD authority or claim HEAD speedup. An additional more controlled run or mechanically independent historical-only implementation may close the gate.

All measurements are uninstrumented wall+child process CPU timing on same synthetic host, preparation and verification outside time; no cache flushing, no cross-host comparisons. The diagnostic runs are separate. No adoption or production safety claim, no claim of beating Git overall.

See `candidate-paired16/report.json`, `candidate-paired1long/report.json`, `head-control-paired16/report.json`, `head-control-paired1long/report.json`, `targeted.json`, `head-regression.json`, native/build/legacy test logs and `DESIGN.md`. Source-only comparison versus actual stock Git and optimized Go is separate in sibling `../triple16/report.json` and `../triple1long/report.json`.
