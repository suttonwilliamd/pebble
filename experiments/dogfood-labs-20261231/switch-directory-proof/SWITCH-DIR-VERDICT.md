# Guarded same-tree branch-switch scoped directory proof — isolated candidate
Parent guarded experimental DIFF adopted 7fc40d53f288230540bdff3f26d150d796c5bf3f, full native DIFF bundle. Candidate source only adds operation-local directory proof path to incremental_clean_tracked_at when >=128 regular tracked leaves; every per-leaf nofollow content hash/authenticated manifest comparison and existing pre/post durable intent/HEAD guard and pin remain. Fresh independent proof each caller/epoch, no persisted cache, small selections preserve original path. Full source check and isolated commit helper rebuild SHA256 2fc265de81ac7bab4bbec0bf9aa305afe828446ac7aa5650e37c4fa7f8bdbfa9; remaining helpers copied exact DIFF full bundle. No full source qualification or adoption yet. 

30 actual baseline observations (five rotating triples per layout, previous b27420b vs adopted DIFF full build and stock Git), then 36 actual isolated candidate observations (six rotating triples per layout). All actual ordinary branch-switch clean tracked tree and same commit, native HEAD-only exact updates/immutable refs and raw typed pack inventory, untracked bytes preserved, full native/Go audit and exact installed resume + reverse. Git ordinary switch semantics/durability differ; candidate slower vs Git. No general branch checkout/readiness claim.

| Workload | Prior native ms | DIFF full ms | Git ms | Paired full/prior |
|---|---:|---:|---:|---:|
| flat | 5209.510 | 4841.659 | 19.746 | 0.9555 |
| nested | 459.003 | 351.690 | 12.277 | 0.7560 |

| Workload | DIFF full ms | Switch candidate ms | Git ms | Paired candidate/base | Paired candidate/Git |
|---|---:|---:|---:|---:|---:|
| flat | 4821.547 | 123.414 | 9.712 | 0.0257 | 10.5375 |
| nested | 612.922 | 136.948 | 13.000 | 0.2226 | 10.5392 |

13 actual >=129-tracked policy groups pass both baseline and candidate (26 total). Actual mid-proof alias injection: baseline caught after durable intent existed, exact HEAD/metadata unchanged; resume with alias refused and retained exact pending intent; after removing test-owned alias resumed HEAD-only. Candidate caught earlier before intent; removed alias then fresh exact HEAD-only success. Initial invalid assertion that all concurrent faults occur before intent retained as failure and diagnostic, corrected by explicitly verifying both safe outcomes and recovery. Seven actual kill/resume seams each, dirty/missing/different-tree refusal, stale ref refusal, native fsck, Unicode fallback, case alias. No broad product win. Full source build and regression/performance control before promotion.
