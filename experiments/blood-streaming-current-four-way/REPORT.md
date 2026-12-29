# Four-way current integrated streaming-commit workflow

Blood source 18ad5ed03ff5f03c05616fa8c82a793a9e8bdc08, source-only tree 543868c3bb39e3fc4585b69e32de4fa6de0f7d0b. Separate opt-in larger-chunk tree 582075f6812f244dde6d452e2bfac2af1bfe3bed; only the native add helper differs from the default build, byte-identical to previous separately qualified opt-in. Go frozen reference 5e32fde099115f7ed3b3e0471e2812c6f0ead01b.

Three serialized randomized trials per lane, 16 MiB random binary plus 64 source and one selected config file, initial commit + four localized changes. All 12 histories and exact restores, full public fsck, 3,960 historical file hashes and three 432-record noncommit exact Go/opt-in Blood parity checks passed. No censored trial. Storage includes complete retained recovery artifacts; no automatic compaction. Git loose before separately untimed GC.

| Lane | Initial add+commit (s) | Repeat add+commit (s) | Repeat commit (s) | Restore (s) | Full fsck (s) | Retained bytes after restore |
|---|---:|---:|---:|---:|---:|---:|
| blood-default | 4.071010 | 11.947158 | 4.927365 | 7.388952 | 0.416440 | 137214035 |
| blood-large | 3.510412 | 7.721918 | 3.312526 | 5.102816 | 0.244188 | 135125429 |
| go | 0.588129 | 1.528844 | 0.734544 | 5.331816 | 1.173545 | 17446375 |
| git | 0.567822 | 0.705564 | 0.077930 | 0.025220 | 0.545992 | 83966919 |

All times medians; repeat metrics 12 observations, other timings three fresh histories. Results reflect full exact current build and the actual measurement environment. Absolute elapsed varies across separate benchmark runs, including the unchanged Git and Go controls; do not interpret cross-run shifts as isolated impact of the commit candidate. The separately matched streaming commit candidate had 30.5% lower latency at similar memory; see its report. Current opt-in fsck is 2.24× Git by median under different verification contracts. Add/commit/restore remain slower than Git; larger chunk policy is optional, no default adoption.

Raw timings, ranges, binary hashes, storage counts and independent verification in result.json.
