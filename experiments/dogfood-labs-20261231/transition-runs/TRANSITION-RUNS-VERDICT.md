# Grouped transition reauthentication: rejected
Date: 2027-01-01. Native source e2d750d9ea41b664510a769e7f9a42b3d799c106; control b27420b753086f0518b98dd413bdb03b65936d49. No adopted change.
The candidate reused bounded contiguous exact old-touched record header/wire SHA verification after proving exact old pack and index identity, preserving loose probes, original touch order and new-record full decoder. Actual nine-helper build and workspace check passed. Six rotating matched triples per workload (54 workflows) on one host CPU 2, disposable repos, raw/native/Go fsck and exact staged/committed object fingerprints and history, installed retry and unchanged source/worktree all passed.

Median combined ADD+COMMIT ms:
| Workload | Baseline | Runs | Git | Paired runs/base wall | Paired CPU |
|---|---:|---:|---:|---:|---:|
| 16 MiB initial | 1529.333 | 1556.132 | 586.316 | 1.0528 | 1.0343 |
| 16 MiB edit | 1360.746 | 1388.139 | 546.200 | 1.0599 | 1.0610 |
| 1 MiB long history | 123.199 | 136.510 | 50.224 | 1.1326 | 1.1388 |

16 MiB edit commit-only paired wall .9373, offset by add paired 1.1156. Combined regressed consistently in all three, especially long history; no useful general normal-path gain. Do not promote. Full standalone hostile/598 gates not run for this rejected variant. Stock Git remains faster; all claims confined to measured workloads.
