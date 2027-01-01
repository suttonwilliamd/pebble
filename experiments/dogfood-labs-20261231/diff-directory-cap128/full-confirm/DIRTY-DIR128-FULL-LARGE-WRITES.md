# Full cap128 large write controls complete
Exact cap128 full source a5d6fe3 vs guarded 7fc40d5 and stock Git 2.56.1. 54 actual matched workflows complete (6 triples per case), exact native typed/physical fingerprints and recovery witnesses.

| Workload | Guarded total ms | Full cap128 total ms | Git ms | Paired candidate/guarded wall | CPU | Wins vs guarded |
|---|---:|---:|---:|---:|---:|---:|
| First16 |1935.8|1901.6|660.6|1.010|1.010|2/6|
| Edit16 / 5 rev |1883.4|1999.3|834.8|1.006|1.002|3/6|
| Long1 / 20 rev |250.4|193.8|75.7|.726|.723|4/6|

Large writes do not establish broad regression; Git substantially faster. Actual 569-file write controls found flat all commit +30% paired and flat single total +19.7% paired. Full cap128 source remains optional lab, no guarded promotion. Actual read/write results report and handoff contain details; do not transfer unrelated medians.
