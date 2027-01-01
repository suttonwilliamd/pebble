# Bounded directory admission 128: real nested improvements, flat mixed
Isolated DIFF helper on exact full a75f949 source (evidence head 2a4085c); only change cache.len()>=64→128. Per-directory 8192 names/2MiB, total 32768 names/8MiB, per-leaf reads, stamps and independent final witnesses unchanged. Verified 144 actual source-corpus timing observations on fixed 569-file/4,426,190-byte corpus 77068da349306d72fe6d4d7f5c76f50e782b5dec. Exact native bytes and Git semantic witness, stock Git 2.56.1. 34 hostile groups pass, including actual mid-materialization alias injection both lanes at 80 and 150 directory fixtures. 16 actual untimed profiles (8 per layout, 2 repeats each clean/dirty per lane).

| Workload | Full cap64 median ms | Isolated cap128 ms | Git ms | Paired candidate/base wall | CPU | Wins vs base | Paired candidate/Git | Wins vs Git |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Nested clean all cohort |100.75|66.55|80.40|.812|.834|6/6|.733|5/6|
| Nested all dirty |208.04|175.11|115.65|.888|.894|5/6|1.273|1/6|
| Flat clean all cohort |38.37|36.21|73.67|1.101|1.102|2/6|.554|5/6|
| Flat all dirty |168.34|141.24|160.64|.845|.801|4/6|.997|3/6|
| Nested clean single cohort |68.74|44.60|82.05|.688|.687|6/6|.573|6/6|
| Nested single dirty |70.91|55.39|94.43|.729|.727|4/6|.562|6/6|
| Flat clean single cohort |69.18|49.07|94.39|.892|.896|4/6|.516|6/6|
| Flat single dirty |39.93|44.73|83.56|1.197|1.192|2/6|.550|6/6|

Actual helper libc nested clean fstatat 30,971→9,603; dirty 48,435→16,383 (-66.2%); read/pread counts and bytes identical. Flat counters all identical. Paired versus exact cap64 build, not unrelated historic medians; timing noise on flat unchanged logical workload, especially single dirty. Different native full display vs Git compact context (nested all 9.17 MB vs 275 KB). Meaningful real nested improvement, significant target mixed; not adopted. Worth one exact full rebuild and direct qualified 7fc40d5 comparison; do not claim universal improvement or change default.
