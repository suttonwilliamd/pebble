# Sealed snapshot lab: verified opt-in experiment
2027-01-01. Source: 7eeaf24b7ef6546fc68178e68aa94d01ac276937 (tree 2beb87a8433a9fba85cdd1ef4b18ad94945de02e). Unchanged qualified normal baseline: b27420b753086f0518b98dd413bdb03b65936d49.

**Disposition:** Qualified for disposable opt-in Linux experimentation, not adopted as the default or merged into the dogfood baseline. The separate explicit fresh `fast-add-snapshot-lab` stages an authenticated captured snapshot after its durable seal; a later worktree edit remains dirty. Ordinary ADD and strict cross-process resume preserve previous semantics. No deletion support or migration. See FIRST-RESULT.md and SEALED-SNAPSHOT-CONFIRMATION.md for exact policy and measurements.

## Independent large-file race
Six rotating matched triples per workload (54 actual workflows), native workflow helpers, same host CPU 2, with fresh disposable repos; exact typed and committed file content, independent raw physical pack/index/catalog, strict/native and Go fsck, installed retry, and unchanged worktree/source verification. Git stock. Median wall ADD+COMMIT in milliseconds, matched ratios per-pair.

| Case | Bounded normal | Explicit snapshot | Git | Paired wall | Paired CPU |
|---|---:|---:|---:|---:|---:|
| First 16 MiB | 1467.15 | 1234.47 | 580.13 | .8362 | .8578 |
| 16 MiB edit (5 prior commits) | 1477.44 | 1307.95 | 604.20 | .9512 | .9463 |
| 1 MiB edit (20 prior commits) | 132.87 | 128.80 | 59.77 | .8556 | .8654 |

The old ROCK scope string and comment/assertion labels in the reused large harness and JSON are stale. The actual snapshot lane explicitly invokes fast-add-snapshot-lab with this build, not ROCK changes. Raw results unmodified. The precise paired ratios show edit16 is a relatively small gain; do not infer it from ratio of medians.

## Explicit recovery
All 13 explicit recovery cases passed: 12 actual SIGKILL interruptions on a multibranch existing-history fixture, strict ordinary resume (or fresh explicit retry before intent exists), exact physical state vs uninterrupted lab reference, independent raw/native/Go audit, unchanged unrelated dirty work and installed retry preserving later edits. Initial eight explicit/strict policy mutation groups also passed. All 598 original normal-mode gates passed. 189 actual timed workflows total (54 initial small, 81 independent small, 54 independent large); they were stable-worktree comparisons, not equal concurrent modification semantics.

This is not power-loss, Windows/WSL, hostile-kernel or real-project migration qualification. Stock Git remains ahead in all these measured median combined workflows. Keep the default untouched until the project owner decides whether captured-snapshot-after-seal semantics are appropriate.
