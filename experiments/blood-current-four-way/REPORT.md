# Current four-way 16 MiB workflow comparison

Current Blood source: `30f2aa63db7325beddc6409900eb9ebc9f5d82c8`; source-only tree `cba1359f1d8c888d8de2316c27473459f6e3826e`. Opt-in four-file larger-chunk candidate tree `e87aacf0c73ceb8143464b3e6d2ea18fecf36395`; not default. Go reference: `5e32fde099115f7ed3b3e0471e2812c6f0ead01b`.

Three serialized trials per lane, 16 MiB random binary asset, 64 source files and one config, initial plus four localized changes. All 12 histories, restores, timed full fsck operations and 3,960 historical file hashes verified. Three paired Go/large-Blood noncommit canonical comparisons exactly match (432 records each). First trial timing was interrupted before the Git audit; the remaining audit and trials resumed using identical executable and seed hashes. No failure or censored trial.

| Lane | Initial add+commit (s) | Repeat add+commit (s) | Clean status (s) | Restore (s) | Full fsck (s) | Retained bytes after restore |
|---|---:|---:|---:|---:|---:|---:|
| blood-default | 3.578183 | 11.602557 | 0.707197 | 5.107902 | 0.364241 | 137214035 |
| blood-large | 2.307398 | 6.959275 | 0.429646 | 3.170938 | 0.206517 | 135125429 |
| go | 0.381798 | 1.069128 | 0.199804 | 3.494205 | 0.779456 | 17446375 |
| git | 0.590533 | 0.572208 | 0.002805 | 0.023488 | 0.342697 | 83966920 |

All durations are medians; repeat add+commit uses 12 pairs, other timings three trials. Raw individual samples and ranges are in result.json. Large-policy Blood wins full fsck vs Git by 1.66x on these different verification contracts; original policy is slightly behind Git on this run. Add/commit and restore remain clear gaps. Go is a frozen compatibility/reference lane, not an active competing development target.

Storage includes complete recovery intents and retired dirty preimages; explicit compaction is NOT enabled. Thus prior verified optional-compaction storage reduction is a separate result, not a default behavior claim. Git is measured loose before separately untimed gc. Git and Pebble verification/durability/recovery contracts are not identical; no generalized Git speed claim. No user data was used.

The harness, raw verified data, preflight and source/binary checksums accompany this report. The resume helper records the interrupted audit and reuses exact hashed binaries.
