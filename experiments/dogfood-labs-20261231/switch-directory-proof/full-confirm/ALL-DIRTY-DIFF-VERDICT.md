# 1000-file all-dirty DIFF bottleneck (2027-01-01)
Original baseline b27420b vs qualified 7fc40d5 (DIFF helper also identical to switch full candidate), stock Git; six rotated triples for each clean/dirty layout, exact native full text + independent raw/native/Go results. 72 actual observations. No new source here.

| Workload | Base median ms | Qualified median ms | Git median ms | Paired qualified/Git wall | Git wins |
|---|---:|---:|---:|---:|---:|
| Flat clean |1731.52|48.38|44.95|1.029|3/6|
| Flat all dirty |2085.26|315.30|66.13|4.547|6/6|
| Nested clean |172.01|48.52|50.06|1.069|3/6|
| Nested all dirty |296.08|103.23|81.07|1.384|6/6|

Separate instrumented untimed libc calls, 8 exact runs, flat candidate clean vs dirty: fstatat 12,117→20,117; fstat 8,094→16,094; pack openat 1,009→4,009; pread 2,840→10,840; leaf openat 2,000→3,000. Nested corresponding changes +8,000 fstatat, +8,000 fstat, +3,000 pack openat, +8,000 pread. These are actual interposed libc calls, not physical IO. Inspect repeated per-file immutable pack materialization and worktree witness. Preserve full bytes, corruption refusals and independent directory proofs, no trusting metadata or weakening safety to manufacture a win.
