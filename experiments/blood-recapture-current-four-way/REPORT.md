# Current four-way workflow after exact regular-file stage recapture

Blood source df4241b34f1361eff2c48ff21f4b0077f2d8dda0, source-only tree b0f3016ac3ce3356de55c1b135068deb3319e961. Separate opt-in larger-chunk tree fefab7456d5ada7624e5f81463876335ff926d05; only native add helper differs from default, byte-identical to previously qualified opt-in candidate. Go frozen reference 5e32fde099115f7ed3b3e0471e2812c6f0ead01b.

Three randomized serialized trials per lane, 16 MiB random binary +64 source files +one config, initial commit + four localized changes. All 12 histories, exact restores, actual full fsck and 3,960 historical file hashes passed; three 432-record exact Go/opt-in noncommit parity checks. No censored trial. Storage includes full retained recovery artifacts; optional compaction not enabled. Git loose before separately untimed gc.

| Lane | First add+commit (s) | Repeat add+commit (s) | Repeat add (s) | Repeat commit (s) | Restore (s) | Full fsck (s) | Retained bytes after restore |
|---|---:|---:|---:|---:|---:|---:|---:|
| blood-default | 5.418590 | 12.851899 | 6.681225 | 5.823942 | 9.868950 | 0.954285 | 137214035 |
| blood-large | 3.654132 | 7.881110 | 4.075898 | 3.736829 | 4.620540 | 0.326059 | 135125429 |
| go | 0.592532 | 2.027904 | 0.654565 | 1.208232 | 5.271456 | 1.224830 | 17446375 |
| git | 0.935117 | 0.881155 | 0.760787 | 0.094655 | 0.035162 | 0.338998 | 83966918 |

Medians; repeated operations 12 observations, other timings three fresh histories. This is a fresh independent workflow replay. Absolute control times vary substantially across separate runs; do not attribute cross-run shifts to new code. Separately matched stage recapture candidate lowered add latency 29.4%, and prior separately matched streaming commit reduced commit latency 30.5%. Those are isolated paired tests, not end-to-end claims. Opt-in full fsck median 326.1 ms versus Git 339.0 ms (1.04× measured median, different verification coverage); ranges in raw report, not broad superiority. Add/commit/restore remain slower than Git. No default policy adoption or production cleanup.
