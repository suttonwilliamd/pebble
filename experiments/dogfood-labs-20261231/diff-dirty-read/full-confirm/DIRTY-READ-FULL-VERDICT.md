# Full-source dirty DIFF confirmation on guarded 7fc40d5 (hold)
Candidate applies only the independent materialization proof from 278c283 to exact qualified 7fc40d5 source; excludes both switch optimization and manifest reuse. Nine helpers rebuilt, actual DIFF helper byte-identical to isolated candidate; CLI/repo same, seven other helpers differ (including code layout and DIFF), so integrated correctness and performance checks matter. 32 regression groups PASS, including 24 large direct DIFF, 13 large switch groups, 53 SHOW file cases, all hostile/recovery and smoke. 180 real paired exact DIFF observations. No default promotion. Raw JSON/logs included.

| workload | base ms | new ms | Git ms | paired new/base wall | paired CPU | wins vs base |
|---|---:|---:|---:|---:|---:|---:|
| flat clean (all-edit cohort) |52.53|39.13|58.67|.789|.839|7/9|
| flat all dirty |340.27|96.02|79.27|.285|.283|9/9|
| nested clean (all-edit cohort) |58.94|59.46|57.77|1.158|1.129|4/9|
| nested all dirty |98.62|94.45|66.86|.891|.905|7/9|
| flat clean (single-edit cohort) |41.07|42.81|61.00|.999|.988|3/6|
| flat single dirty |41.47|58.88|64.75|1.557|1.549|2/6|
| nested clean (single-edit cohort) |57.33|71.16|59.37|1.238|1.226|1/6|
| nested single dirty |42.81|50.86|50.76|1.134|1.124|3/6|

Flat all-dirty robust improvement, Git wins six of nine aligned trials. Ordinary single-edit regression is meaningful, especially flat (extra full namespace proof for only one materialized path). Hold before unrelated selected-read or write controls: try lazy materialization proof admission after a bounded number of actual dirty reads, not solely based on number selected. Keep the unmodified qualified dogfood 7fc40d5 while investigating.
