# Full rebuilt candidate ordinary whole-worktree DIFF confirmation
Full native 9-helper build of fd6bf8eaefdcdc28ced9ed27bd431b62ac6071bb, exact qualified baseline b27420b. 108 actual samples, 9 rotating triples per workload, pinned CPU2. Candidate exact native output SHA and independently reconstructed old/new selected text, immutable source/worktree/all native bytes and exact raw/native/Go full audit outside timing. Git logical mode/path/OID index verified; disposable stat refresh allowed. Different display formats, not equal audit policy. No default or migration. Full rebuild correctness evidence 729d4d6b16d3eae444b3d562e0b2b03864725772. Small read and ordinary ADD+COMMIT controls still running.
   
| Workload | Native baseline ms | Candidate ms | Git ms | Paired candidate/base | Paired candidate/Git | Candidate wins/Git |
|---|---:|---:|---:|---:|---:|---:|
| flat clean | 1894.433 | 37.743 | 47.826 | 0.0236 | 0.7516 | 6/9 |
| flat dirty | 1685.957 | 38.934 | 57.464 | 0.0270 | 0.8529 | 8/9 |
| nested clean | 214.088 | 41.822 | 96.596 | 0.2207 | 0.5494 | 8/9 |
| nested dirty | 168.560 | 60.844 | 54.618 | 0.2920 | 1.2947 | 4/9 |

Whole-worktree gain strongly reproduced. Candidate observed medians lower than Git in three cohorts, nested single-dirty slower; no universal win. Await selected reads and codegen-sensitive ordinary write controls before promotion.
