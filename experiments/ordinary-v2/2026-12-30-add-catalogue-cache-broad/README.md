# Broad qualification of guarded ordinary ADD catalogue cache
**Decision: do not adopt universally.** No active source or policy change.

This follows the [guarded ADD experiment](../2026-12-30-add-catalogue-cache/README.md), which measured an ordinary ADD-only median paired wall improvement of 14.37% and CPU improvement of 14.23% on the default 16 MiB sixth edit. The same exact three-file candidate was tested on additional histories and the explicitly opt-in [large chunk policy](../../blood-native-large-policy/large-policy.patch). No Git comparison is implied.

| Workload | Median paired wall change | Median paired CPU change | Wall wins/losses | Separate diagnostic pack bytes |
|---|---:|---:|---:|---|
| Default, 1 MiB, 21st edit | -3.21% | -12.75% | 3/3 | 133,950,445 → 114,349,903 |
| Large policy, 16 MiB, sixth edit | -1.56% | -1.70% | 3/3 | 1,094,838,124 → 1,028,314,428 |
| Large policy, 1 MiB, 21st edit | **+25.08%** | **+11.33%** | 1/5 | 228,195,135 → 210,719,538 |

Six balanced paired uninstrumented runs per row, with a separate diagnostic pair. The 1 MiB default workload improved CPU all six times but wall time was mixed. Large-policy diagnostic CPU reductions did not predict the paired results. Fixture formation and subsequent commit/audits excluded from timing, same-host AMD EPYC 9V74, same pinned Blood 0.0.26 and Clang 19.1.7. Explicit large policy applied identically to both baseline and candidate; each typechecked and passed 30/30 native format/ingest/ADD tests. Original source patch and fixture helpers unchanged. Frozen old-Go full fsck timeout on earlier 16 MiB fixture is not a pass; this run used verified independent Go session verifier revision 5e32fde099115f7ed3b3e0471e2812c6f0ead01b (binary hash recorded) alongside native fsck and independent raw auditor.

All 18 timed pairs plus three diagnostic pairs preserved exact staged PBBATCH, physical packs/index/refs, canonical commit ID, original source and unselected/ignored dirty files. Raw checks per 21st-edit row: 1,320 prior historical files, 66 staged files, 1,386 final historical files; sixth-edit row 330/66/396. These checks are outside timed ADD and are not end-to-end latency claims. The parent already contains 12/12 guarded fault/recovery cases. Keep the cache isolated until an independent workload-specific gate is justified and qualified.

The three original harnesses and logs are preserved. The compact reports retain every original field, factoring out byte-equivalent JSON audit maps and IDs repeated across all 14 runs in each dataset. Reconstruct the exact raw JSON with `python compact_report.py unpack long1-report.compact.json long1-report.json` (similarly large16 and large-long1); the original SHA-256 is checked automatically. Pack/unpack was roundtrip verified against all three raw reports. Reuse parent fixture.py, verify_raw_history.py and io_stage_commit.c in the same harness directory, with separate disposable run folders, the exact parent source patch and binary layout from the scripts. No fixture contents, real user data, binaries or credentials included.
