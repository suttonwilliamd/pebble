# All-dirty worktree DIFF: independent materialization namespace proof
Source parent e5b464f988289343a2b64ea4848339217c3d658c; experiment only changes incremental_worktree.blood. Isolated actual DIFF helper rebuilt using exact closure, other binaries unchanged; actual baseline helper identical to qualified 7fc40d5. 6 rotated triples x 2 layouts x clean/1,000 changed paths = 72 real timings and exact output bytes, raw history, Go/native checks. 24 large actual differential policy cases pass, including a real second successful leaf open (materialization epoch) alias mutation on both original and candidate, both refuse with no stdout and metadata unchanged. All leaf reads retain exact stamps and SHA; independent final selected witness and stored payload verification unchanged. This is not a full-source qualification or default migration.

| Workload | Previous ms | New ms | Git ms | Paired new/previous wall | Paired new/Git wall | New wins vs previous/Git |
|---|---:|---:|---:|---:|---:|---:|
| Flat clean |53.94|45.51|41.03|0.838|0.909|4/6,4/6|
| Flat all dirty |277.00|97.28|81.98|0.364|1.164|6/6,0/6|
| Nested clean |40.21|42.56|56.31|0.934|0.782|3/6,4/6|
| Nested all dirty |119.08|93.27|68.57|0.711|1.298|4/6,2/6|

Clean differences mixed/noisy. Flat dirty is established large improvement; Git remains faster in all six paired flat dirty trials. Nested dirty two wins against Git, not broad superiority. No claims about Windows, unrelated payload authentication, or different workloads. Next profile separate immutable record materialization and exact repin cost. Guarded recommended dogfood branch remains 7fc40d5; switch full candidate separate due write controls.
