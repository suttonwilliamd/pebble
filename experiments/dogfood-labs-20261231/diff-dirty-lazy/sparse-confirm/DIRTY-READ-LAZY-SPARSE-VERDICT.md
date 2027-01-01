# Adaptive materialization: stronger sparse control, hold
Exact isolated candidate b18291c3d856fb729104b7a03755d0832a4d49bc versus 7fc40d5, same helper bytes as prior 216-sample lab. 27 rotated triples per layout per clean/single dirty, 324 real observations, exact native output/history/full audits and Git equivalent. Only benchmark sample limit raised, source unchanged. Separate 8 actual untimed wrapped-libc diagnostics. No claims of physical IO.

| Workload | Base median ms | Candidate median ms | Git median ms | paired candidate/base wall | paired CPU | wins vs base | paired candidate/Git wall | wins vs Git |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Flat clean |41.46|43.02|49.82|.971|.980|16/27|.881|21/27|
| Flat single dirty |50.11|42.48|52.50|.793|.793|17/27|.831|20/27|
| Nested clean |49.11|44.81|53.59|1.058|1.081|12/27|.888|17/27|
| Nested single dirty |47.36|50.22|47.29|1.102|1.109|6/27|1.024|13/27|

Flat common edits beat Git in 20/27 pairs on this fixture. Nested single dirty retains ~10% paired slowdown vs qualified base and is near Git, despite IDENTICAL actual interposed libc read, pread, fstat/fstatat and path classes in all four matched cases. Original sparse read route retained; code layout/compiler and host variance remain possible causes. Not broad superiority. Strong flat all-dirty gain from prior experiment remains credible. Keep recommended 7fc40d5 while exact full build (and controls if other helper bytes change) is examined. No main/default change.
