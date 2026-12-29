# Four-way workflow after commit inspection consolidation

Three fresh trials per lane, identical deterministic 16 MiB asset + 64 source files and configuration, five revisions, serial randomized execution. All 12 histories, 3,960 historical file hashes, actual full fsck, and restored bytes verified; all three opt-in Blood/Go trials match 432 noncommit records by canonical address/payload digest. No skipped trials. Go is a frozen reference, not a development target. Opt-in large-file policy is not the default. No explicit recovery compaction used.

Blood source: `51723be6366eb26abcd6f829ca08011afdcdeb4d`; exact source tree `f8193e3780698732987253c20cf0665a1a1725a2`; opt-in tree `db4b70e63b2b3d5ce3bab5dd8bfbb7a7b7f31885`. Go: `5e32fde099115f7ed3b3e0471e2812c6f0ead01b`. Git git version 2.56.1. Full provenance, per-executable digests, raw timings, scope and trial verification in result.json; preflight.json is the separate initial qualified check.

| Operation (median seconds) | Git | Go reference | Blood default | Blood opt-in |
|---|---:|---:|---:|---:|
| init | 0.006523 | 0.008807 | 0.017969 | 0.011535 |
| initial_add_commit | 0.915373 | 0.539341 | 5.483923 | 3.045189 |
| repeat_add_commit | 0.856051 | 2.401951 | 13.029400 | 8.086598 |
| repeat_add | 0.748800 | 1.270828 | 8.041121 | 5.687439 |
| repeat_commit | 0.116733 | 1.096416 | 4.555765 | 2.830329 |
| status_dirty | 0.079430 | 0.231709 | 0.799593 | 0.451917 |
| status_clean | 0.005063 | 0.382482 | 1.525358 | 1.045296 |
| restore | 0.043935 | 7.572682 | 4.884429 | 3.498691 |
| fsck | 0.545360 | 1.236058 | 0.534439 | 0.328967 |

| Retained metadata after restore (bytes) | Git | Go reference | Blood default | Blood opt-in |
|---|---:|---:|---:|---:|
| Repository + external intents | 83966919 | 17446375 | 137214035 | 135125429 |

Git still wins most latency tests; both Blood variants beat Go restore and opt-in Blood wins full fsck against Git in this scoped fixture. Verification and recovery contracts differ. Storage counts all retained recovery payloads; explicit cleanup is not used here, and untimed Git GC is reported separately. No cross-run causal inference: the isolated matched commit inspection experiment independently measured 24% lower median latency in seven paired tests (all faster, and all three initial pairs faster). This fresh benchmark measures the complete current source, not a direct pre/post comparison.

Reproduce with scripts and exact policy source hashes included. Use the pinned executable/bundle requirements in the report; do not run on a real repository. The independent Python verifier is scoped to this fixture, not a general fsck implementation.
