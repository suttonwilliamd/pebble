# Full budget-guarded DIFF candidate: large ordinary ADD/COMMIT controls complete
Full source a75f949, base qualified 7fc40d5. 54 actual paired same-host workflows (six triples each), exact native staged/final typed fingerprints and pack bytes, raw/strict/Go/native integrity and historical recovery witnesses. No source changes since full qualification. This section completes the prior ordinary control report; actual fixed source DIFF corpus still pending.

| Workload | Base total median ms | Candidate total ms | Git total ms | Paired candidate/base combined wall | CPU | Candidate wins vs base |
|---|---:|---:|---:|---:|---:|---:|
| First 16 MiB |2260.51|2190.58|763.08|1.002|1.003|3/6|
| 16 MiB edit, 5 revisions |1891.89|1935.79|614.69|.975|.973|3/6|
| 1 MiB edit, 20 revisions |202.56|188.52|71.84|.984|.976|4/6|

No established meaningful combined large-write regression; Git remains several times faster on these workflows. Selected focused 16MiB staged diff has prior measured +12.2% paired wall (~1.7ms median absolute) and 0/6 wins, retained explicitly. Direct flat single-dirty DIFF 16/18 wins against Git, nested 11/18, all-dirty not broadly faster. No main/default migration, do not treat pass-only correctness as a speed win. First actual source fixture attempt completed clean observations then failed on a harness variable shadow: `changed` list was overwritten by Git metadata differences, causing subsequent native edit attempt to target `.git/index`; no real repository was affected, no candidate defect inferred. Partial report and exact traceback preserved, corrected variable and reran from fresh disposable fixture. No real corpus result yet.
