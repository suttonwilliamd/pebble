# Same-tree branch switch full-build qualification (2027-01-01)
Candidate source 0b9cdcd3ff6297c1a9dd5099485ace37f721dc1c; reference qualified guarded DIFF 7fc40d53f288230540bdff3f26d150d796c5bf3f. Nine helpers rebuilt and hash-matched to isolated candidate; CLI and DIFF helper unchanged. All 32 integrated correctness groups pass, including 13 actual large-switch policy groups, 20 direct DIFF policy cases, hostile paths, kill/recovery, exact inventory, independent native/Go/raw checks and smoke. 54 actual same-tree switch timings; 90 exact add+commit control workflows. 1,000 paths; warm local Linux CPU2, rotated paired triples, disposable repositories, real Git  operations and verified workflows, not simulated timings or Windows measurements.

| Workload | Base median ms | Candidate median ms | Git median ms | paired candidate/base wall | paired candidate/base CPU | paired candidate wins |
|---|---:|---:|---:|---:|---:|---:|
| Flat switch |3615.16|93.57|12.09|0.025|0.025|9/9|
| Nested switch |408.13|101.76|12.65|0.297|0.292|9/9|
| Small single edit add+commit |76.12|94.46|33.83|1.004|1.062|3/6|
| Small all edits add+commit |272.15|283.80|110.63|1.051|1.044|2/6|
| 16MiB first add+commit |2068.01|2539.65|759.48|1.102|1.086|3/6|
| 16MiB edit add+commit |1976.90|2037.95|681.05|1.046|1.038|1/6|
| 1MiB 20 revisions then add+commit |196.41|202.94|81.91|1.068|1.025|3/6|

Full source has large verified switch gain; Git still wins all 18 switch pairs. All controls preserve exact staged/final fingerprints, history and pack equality; write controls lean slower, 0.4–10.2% paired wall median and 2.5–8.6% CPU, noisy six-pair samples including reversals. Do not claim no cost or broad speed parity. This qualifies an opt-in experimental build, not a format migration, default change, or production claim. Original interrupted long1 partial and failed retry setup assertion retained alongside successful clean rerun. No repeat measurement of identical DIFF/CLI binaries. Raw logs and JSON follow.
