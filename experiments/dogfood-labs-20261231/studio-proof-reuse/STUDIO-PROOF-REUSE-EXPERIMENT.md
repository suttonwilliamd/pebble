# Studio exact proof reuse experiment, preliminary matched result
Jan 1 2027 UTC. Baseline qualified Studio 7c39e7a, exact final codec 1f042a4. Candidate isolated codec 7f5ca71, other helpers copied byte-identical. Source changes only fsck.blood and studio_read.blood: first full strict audit returns invocation-local graph/packs; original fsck wrapper returns identical result. Reuse fully authenticated graph instead of redundant middle selected scan+verify. Fresh actual selected commit/tree object loads, typed content SHA, outer guard/ref/namespace pins and independent final full fsck retained. No persistent cache/format migration. More conservative remaining whole-audit graph budget for selected read may refuse some larger states; no weaker acceptance claimed. 17 actual policy groups, 6 actual final-covering-read mutation refusals (baseline 11 covering reads; candidate 8) and 7 recreated strict audit cases, actual 400-file exact tree/review all PASS.

Actual 400-file fixed seed, second disposable commit with three real changes. Same host CPU2, 6 alternating paired base/candidate runs on 5 commands; 60 observations. Exact stdout equality and unchanged repository files each pair, unchanged original seed. Distinct untimed libc diagnostics. No equivalent Git comparator for this full audit schema.
| Query | Base median ms | Candidate median ms | Paired wall ratio | CPU ratio | Candidate wins |
|---|---:|---:|---:|---:|---:|
| commit-meta | 119.19 | 82.35 | 0.683 | 0.667 | 6/6 |
| full-fsck | 46.63 | 50.28 | 1.203 | 1.193 | 1/6 |
| review | 119.27 | 107.17 | 0.907 | 0.880 | 4/6 |
| tree-first | 105.67 | 77.62 | 0.758 | 0.757 | 6/6 |
| tree-middle | 110.30 | 82.85 | 0.759 | 0.763 | 5/6 |

Separate actual logical metadata/pread wrappers on pv2-codec: commit-meta 29,566→21,824 preads, 38,002,249→27,807,182 bytes, fstat 14,122→9,478. Tree/review approximately same savings. Full fsck all observed call counts and bytes EXACT unchanged; nevertheless paired full-fsck wall 1.203, so do not promote yet. Independently repeat full-fsck control to distinguish run variation vs wrapper/binary layout. No universal speed claim.

Independent full-fsck-only confirmation: 18 matched actual pairs, 36 observations, exact output and no mutation. Guarded Studio median 51.30ms, candidate 56.83ms; paired wall 1.056, CPU 1.077, 8/18 candidate wins. All logical wrapper counts/bytes exactly identical (10,902 preads, 13,903,272 bytes). The unqualified global replacement is held: evidence does not justify a default fsck regression even though exact Studio query time and read volume improved substantially. Next independent optional reader helper will preserve the original qualified codec for all other operations.
