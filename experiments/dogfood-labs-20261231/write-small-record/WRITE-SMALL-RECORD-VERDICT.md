# Exact adjacent small raw-record read: measured verdict
2027-01-01 UTC. Exact source 0a151804ab8b93e013425a909f7b2c7809c90327, guarded baseline 7fc40d5, stock Git 2.56.1. Isolated ADD/COMMIT helper builds; same fixed real 569-file source 4,426,190 bytes at 77068da; same host CPU2, six rotating matched triples per cohort. All 108 actual writes passed exact staged, final history and physical witnesses; 32 dense policy and 79 actual hostile/recovery cases passed. Candidate reads exact adjacent validated header/raw bytes only (<=512 raw codec 0), no unrelated payload; same per-object logical authentication and fd stamp. Large/compressed records unchanged.

| Layout / selection | Op | Git median ms | Guarded median ms | Candidate median ms | Paired wall ratio | CPU ratio | Wins |
|---|---|---:|---:|---:|---:|---:|---:|
| flat / all | add | 169.0 | 488.0 | 582.7 | 1.166 | 1.175 | 1/6 |
| flat / all | commit | 38.6 | 120.0 | 154.4 | 1.323 | 1.362 | 2/6 |
| flat / all | total | 201.4 | 594.2 | 737.1 | 1.217 | 1.207 | 1/6 |
| nested / all | add | 214.9 | 682.9 | 772.6 | 1.093 | 1.089 | 1/6 |
| nested / all | commit | 34.3 | 119.6 | 126.7 | 1.060 | 1.050 | 2/6 |
| nested / all | total | 253.3 | 801.7 | 911.8 | 1.084 | 1.092 | 1/6 |
| flat / first | add | 181.3 | 525.3 | 527.2 | 1.076 | 1.083 | 2/6 |
| flat / first | commit | 14.0 | 108.8 | 128.2 | 1.179 | 1.211 | 2/6 |
| flat / first | total | 194.9 | 651.3 | 652.2 | 1.055 | 1.057 | 2/6 |
| nested / first | add | 206.1 | 660.5 | 597.4 | 0.899 | 0.899 | 4/6 |
| nested / first | commit | 26.0 | 112.3 | 118.9 | 0.912 | 0.916 | 4/6 |
| nested / first | total | 235.8 | 779.0 | 716.7 | 0.982 | 0.985 | 3/6 |
| flat / single | add | 6.7 | 44.4 | 45.1 | 0.839 | 0.829 | 4/6 |
| flat / single | commit | 29.1 | 25.8 | 21.4 | 0.762 | 0.755 | 5/6 |
| flat / single | total | 37.6 | 69.9 | 66.3 | 0.811 | 0.802 | 4/6 |
| nested / single | add | 5.9 | 69.4 | 69.7 | 0.976 | 0.985 | 3/6 |
| nested / single | commit | 32.3 | 29.9 | 26.8 | 0.888 | 0.900 | 3/6 |
| nested / single | total | 38.2 | 103.8 | 96.5 | 0.999 | 1.001 | 3/6 |

Hold: flat all combined 1.217 and nested all 1.084 paired, flat first 1.055, although flat single .811 and nested first .982. The extra copy / data-path layout and host variance may offset reduced calls; not a robust target improvement. No broad speed claim, no promotion, no default or storage format change.

Eight separate actual libc wrapper diagnostics passed. Same read bytes and fsync counts, fewer calls only:
| Selection | Op | pack preads guarded → candidate | pack bytes each | total read bytes each | fsync each |
|---|---|---:|---:|---:|---:|
| all | add | 34,767 → 31,016 | 45,970,072 | 100,311,344 | 29 |
| all | commit | 26,827 → 24,295 | 28,668,734 | 34,972,946 | 37 |
| single | add | 10,823 → 10,814 | 1,464,539 | 6,231,337 | 29 |
| single | commit | 8,683 → 8,674 | 919,887 | 4,468,171 | 37 |

All-edit ADD calls -10.79%, COMMIT -9.44%; sparse ADD/COMMIT only nine fewer. No extra physical bytes in these logical read wrappers (not physical disk measurements). Actual all-edit elapsed is worse, so not promoted.
