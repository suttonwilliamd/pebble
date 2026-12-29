# Four-way workflow after strict single-root commit proof

Three fresh trials per lane, identical deterministic 16 MiB asset + 64 source files and configuration, five revisions, serial randomized execution. All 12 histories, 3,960 historical file hashes, actual full fsck, and restored bytes verified; all three opt-in Blood/Go trials match 432 noncommit records by canonical address/payload digest. No skipped trials. Go is a frozen reference, not a development target. Opt-in large-file policy is not the default. No explicit recovery compaction is enabled in this workload.

Blood source: `39ecbb22f6285234f92ca82ef73335130e987ebf`; exact source tree `5f2ad0441cdadb26d8d32be5a46e8c0eeca71cd2`; opt-in tree `2c7c540e08ac2e6aa3a35b03771b69f6fbde3717`. Go: `5e32fde099115f7ed3b3e0471e2812c6f0ead01b`. Git git version 2.56.1. Full provenance, per-executable digests, raw timings, scope and trial verification in result.json; preflight.json is the separate initial qualified check.

| Operation (median seconds) | Git | Go reference | Blood default | Blood opt-in |
|---|---:|---:|---:|---:|
| init | 0.006638 | 0.012428 | 0.004435 | 0.004641 |
| initial_add_commit | 0.922028 | 0.652468 | 4.464548 | 3.371158 |
| repeat_add_commit | 0.779134 | 1.927132 | 13.439451 | 8.245863 |
| repeat_add | 0.672627 | 0.997409 | 7.273215 | 4.568045 |
| repeat_commit | 0.081866 | 0.899113 | 6.305761 | 3.399146 |
| status_dirty | 0.071791 | 0.204755 | 0.582419 | 0.445928 |
| status_clean | 0.004459 | 0.301971 | 1.110329 | 0.671776 |
| restore | 0.041709 | 5.218194 | 5.007264 | 3.717852 |
| fsck | 0.436296 | 1.633496 | 0.514686 | 0.306782 |

| Retained metadata after restore (bytes) | Git | Go reference | Blood default | Blood opt-in |
|---|---:|---:|---:|---:|
| Repository + external intents | 83966920 | 17446375 | 137214035 | 135125429 |

Git wins most latency tests; opt-in Blood wins scoped full fsck against Git and both Blood variants beat Go restore. Recovery and integrity contracts differ. Storage counts all retained recovery payloads; explicit cleanup is not used here, and untimed Git GC is reported separately. No cross-run causal inference: the isolated matched single-root proof experiment (in the previous commit) independently measured ~8.4% lower commit latency, with overlapping ranges. This fresh benchmark measures the complete current source, not a direct pre/post comparison.

Reproduction scripts and exact policy-source hashes are included. See the script CLI/help and result conditions for the pinned executable and bundle requirements. The independent Python verifier is scoped to this fixture, not a general fsck implementation.
