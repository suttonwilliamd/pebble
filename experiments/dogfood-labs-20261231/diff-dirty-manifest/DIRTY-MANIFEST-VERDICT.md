# Dirty DIFF: fresh verified manifest reuse, not adopted
Candidate after isolated 278c283: reuse freshly authenticated manifest within same-mode dirty worktree DIFF. Original logical budget charged and page/chunk reads and independent touched-object final repin unchanged. Original materialize wrapper delegates; isolated DIFF binary only. Initial Blood checker convention error retained, subsequent view-borrow build passes. 108 exact timed observations, 24 differential hostile policy cases pass, 8 separate actual libc diagnostics pass.

| Workload | Prior ms | Candidate ms | Git ms | paired candidate/prior wall | paired CPU | wins vs prior |
|---|---:|---:|---:|---:|---:|---:|
| Flat clean |35.95|41.26|41.76|1.182|1.243|3/9|
| Flat all dirty |84.34|87.55|68.35|0.807|0.843|5/9|
| Nested clean |57.67|46.80|51.71|0.800|0.800|6/9|
| Nested all dirty |103.43|90.80|67.59|1.092|1.110|4/9|

Dirty flat candidate/Git paired 1.117, 2/9 wins; nested 1.354, 0/9 wins. Exact diagnostic dirty in both layouts: pack openat 4009→3009, pread 10840→8840, bytes flat1110610→962610 and nested1125610→977610. Reduction in observed logical libc calls is real; timing is variable and mixed rather than an established win across layouts. Do not adopt this variant yet. Preserve code and negative/mixed evidence. Continue qualification of the independently successful dirty-read directory proof onto qualified 7fc40d5 without unadopted switch changes.
