# Explicit metadata-only STATUS experiment
2027-01-01. Native source under test d16383d4bcbfea7d8253bb251fb99f5ec4a4da16, same-host freshly rebuilt qualified b27420b753086f0518b98dd413bdb03b65936d49. The explicit v2 read-only fast-status-summary-lab authenticates current ref/index/tree, canonical manifests and actual touched wire bytes; it deliberately does NOT audit the staged manifest child payload graph. The command emits a warning. Normal status, ADD, COMMIT, resume and full fsck unchanged. No cache option, default change, migration, adoption or release. Not equal corruption-detection semantics.

All six actual policy groups passed: healthy exact output, staged child corruption explicitly deferred by summary while normal status and fsck refuse, staged manifest/tree corruption and loose duplicate refused, v1 marker refused. Each test-owned corrupted fixture was restored and verified. 72 actual healthy-worktree status comparisons, 6 balanced triples for each condition, normal vs explicit summary vs stock Git, CPU2 pinned on recovered host, exact status text/staged/unstaged and unchanged native source/worktree; independent raw/native/Go fsck outside timed invocation. First 16MiB setup attempt Go baseline reader timed out at 180 seconds before any timing; raw failure preserved and rerun unaltered harness with exact optimized Go reference source pebble-performance-experiment 5e32fde099115f7ed3b3e0471e2812c6f0ead01b, Go1.24.4, SHA256 4037d77d9f42e14344c7056e55af3d3a0db0bbc7be74ea1da0b2de6b94af47da. No audit skipped. 

| Workload | Normal ms | Explicit summary ms | Git ms | Paired wall | Paired CPU |
|---|---:|---:|---:|---:|---:|
| 1 MiB clean | 8.944 | 6.588 | 3.177 | .9115 | .8985 |
| 1 MiB staged and dirty | 19.975 | 6.752 | 3.383 | .3673 | .3481 |
| 16 MiB clean | 36.165 | 31.470 | 4.608 | .7901 | .8010 |
| 16 MiB staged and dirty | 197.131 | 33.599 | 3.783 | .1650 | .1608 |

Paired median reductions about 63% and 83.5% on staged/dirty cases. Git remains faster. Explicit opt-in disposable Linux experiment only, with demonstrated policy difference; not a normal-status equivalent, general qualification, or production recommendation. Keep ordinary status and default behavior unchanged.
