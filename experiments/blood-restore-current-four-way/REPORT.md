# Current four-way workflow after exact packed restore checkpoints

Blood source f87b68aeaf41b370746ae84c360a3c0282451134, source-only tree 96b179bafa29111b92a5dc31b65a96404c286896. Separate opt-in larger-chunk tree 352787fb6716ff420400108862026c842dabe4f2; only native add differs from default. Go frozen reference 5e32fde099115f7ed3b3e0471e2812c6f0ead01b.

Three randomized serialized trials per lane with 16 MiB random binary +64 source files +one config; initial plus four edits. All 12 histories, exact restore, actual full fsck and 3,960 historical file hashes; three 432 noncommit exact Go/opt-in parity checks. No censoring. Storage includes complete retained recovery data, no optional cleanup enabled. Git loose before separately untimed GC.

| Lane | First add+commit (s) | Repeat add+commit (s) | Repeat add (s) | Repeat commit (s) | Restore (s) | Full fsck (s) | Retained bytes after restore |
|---|---:|---:|---:|---:|---:|---:|---:|
| blood-default | 5.437863 | 12.318751 | 6.462595 | 5.983928 | 4.867983 | 0.435396 | 137214035 |
| blood-large | 2.944908 | 6.845558 | 4.116654 | 3.041741 | 4.128741 | 0.342103 | 135125429 |
| go | 1.014702 | 1.764073 | 0.863622 | 0.928912 | 4.963624 | 1.039342 | 17446375 |
| git | 0.686162 | 0.731738 | 0.636598 | 0.092136 | 0.034460 | 0.395163 | 83966917 |

Medians; repeated metrics 12 observations, other timings three fresh histories. Separate independent fresh workflow, with materially varying controls; no isolated cross-run attribution. Three separately qualified matched native optimizations: 29.4% lower add latency, 30.5% lower commit latency, 51% lower HEAD restore latency. Those are paired isolated tests, not claims about this entire workflow. Current opt-in restore median 4.13 s versus Go 4.96 s and Git 34.5 ms, different recovery contracts; full fsck 342.1 ms versus Git 395.2 ms with differing verification semantics and observed ranges. Add/commit/restore still substantially trail Git. No default policy or cleanup change.
