# Full budget-guarded candidate: direct DIFF and completed controls (interim)
Exact source a75f9491d7ca5b38b077f446da2ff9f8f95489fc, actual full DIFF binary hash 69548a1407668ea8e45990deefb31696abe02b1c91d78121448fa6cb81f0ea2a; current qualified base 7fc40d5. Full 32 groups passed. 324 direct ordinary whole-worktree timings, 180 selected large read timings, 36 small ADD/COMMIT workflows, all verified. Large write and real-source corpus still pending. No adoption.

| Workload | Base median ms | Candidate ms | Git ms | paired candidate/base wall | paired candidate/Git wall | Git wins by candidate |
|---|---:|---:|---:|---:|---:|---:|
| Flat clean all-edit cohort |58.24|44.20|47.95|.817|.940|7/9|
| Flat all dirty |250.39|106.18|81.18|.353|1.244|0/9|
| Nested clean all-edit cohort |46.29|36.01|47.30|.913|.807|8/9|
| Nested all dirty |107.50|78.32|79.80|.763|1.029|4/9|
| Flat clean single cohort |44.92|36.28|56.01|.780|.625|16/18|
| Flat single dirty |37.08|30.22|47.93|.782|.716|16/18|
| Nested clean single cohort |45.61|37.25|45.70|.843|.894|12/18|
| Nested single dirty |40.73|40.84|50.28|.986|.829|11/18|

Flat full all dirty fails to surpass Git despite large improvement over previous Pebble. Strong common single-file dirty win on flat; nested candidate beats Git 11/18, essentially equal to prior. Small single ADD+COMMIT paired 1.011 wall /1.023 CPU, all-edit 1.050/1.037, mixed. Large selected reads: 1 MiB/20 revisions clean .738, log1.082, pair1.031, staged1.110, unstaged .903 (paired wall ratios); 16MiB/5 revisions clean1.249, log1.032, pair .874, staged1.122, unstaged .987. Selected large staged 16MiB median 8.76→10.46 ms, 0/6 wins and paired CPU1.123, so note unrelated-workload penalty. Larger write control and actual source-corpus validation not yet available. No broad win or production claim.
