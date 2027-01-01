# Materialization over-cap fallback: actual scan reduction, mixed speed, hold
Isolated DIFF-only source after full base 2a4085c (source a75f949). Negative admission hint only for declined/unadmitted directory names-only original fallback; admitted proof and both hash epochs unchanged, no persistent cache. 144 exact real-source timings and 30 actual differential hostile cases PASS, including actual 80-dir cap, late static alias and actual mid-materialization alias in unadmitted path both lanes refuse. 8 untimed actual diagnostics.

| 569-file workload | Full base median ms | Candidate ms | Git ms | paired candidate/base wall | CPU | candidate wins vs base | paired candidate/Git wall | wins vs Git |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|Nested clean all cohort|78.65|63.80|98.76|.698|.705|5/6|.672|6/6|
|Nested all dirty|236.00|290.53|163.96|1.212|1.200|2/6|1.733|1/6|
|Flat clean all cohort|33.69|51.02|83.10|1.253|1.251|1/6|.564|5/6|
|Flat all dirty|165.47|124.91|120.37|.778|.778|4/6|.843|4/6|
|Nested clean single cohort|100.81|100.70|88.69|.894|.919|4/6|1.082|3/6|
|Nested single dirty|72.82|85.82|96.05|.984|.969|3/6|.770|4/6|
|Flat clean single cohort|39.60|36.68|91.29|.920|.918|3/6|.347|5/6|
|Flat single dirty|41.30|44.06|81.57|1.296|1.295|2/6|.497|5/6|

Real nested all-dirty actual fstatat 48,435→37,277 (-11,158), fstat15,545→14,713, pread and read identical. Flat actual all counters unchanged. Logical calls reduced but timing worsened for target nested all cohort; do not adopt based on calls alone. The exact actual source corpus has 90 distinct directory prefixes including root and only ~659 immediate directory entries. Original cap is64, so initial/final scans also fall back on ordinary 90-dir trees. A bounded 128-dir admission experiment while retaining 32768 aggregate names / 8MiB bytes / per-directory bounds is a more direct next candidate. No weakened authentication or default changes.
