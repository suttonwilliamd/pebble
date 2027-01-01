# Exact batched manifest status: rejected
2027-01-01. Source under test 257ef725f66c76237b988d46cca46aacd6ea1cf6 versus qualified b27420b753086f0518b98dd413bdb03b65936d49 on the restored cloud host. Prior host timing logs were lost before archive and are not claimed. Same-host fresh exact source builds, 72 actual native and Git status workflows: six matched triples for each clean and mixed staged/dirty flat and nested 1000-file fixture. Exact staged/unstaged/native output, unchanged source/worktree and independent raw/Go/native fsck. Candidate only batches reads of exact manifest wires with same canonical decode and SHA, loose object checks and final pin; no changed graph proof removed. 15 targeted actual groups passed, including threshold31/32/256, selected manifest corruption in multiple packs, loose duplicate refusal, live file change, external cache and post-edit equivalence.

Median wall times (ms), paired candidate/base wall and CPU:
| Workload | Baseline | Candidate | Git | Paired wall | Paired CPU |
|---|---:|---:|---:|---:|---:|
| flat clean | 23.288 | 23.326 | 5.447 | .9844 | 1.0066 |
| flat mixed | 27.334 | 26.989 | 7.021 | 1.0504 | 1.0542 |
| nested clean | 17.454 | 18.320 | 5.196 | 1.0049 | 1.0159 |
| nested mixed | 16.971 | 16.963 | 4.622 | 1.0186 | 1.0194 |

No robust improvement across conditions (CPU not improved). Git remains faster. Do not adopt. Full general 598 qualification not repeated for rejected status change. Keep qualified baseline and separate precise benchmark/evidence. 
