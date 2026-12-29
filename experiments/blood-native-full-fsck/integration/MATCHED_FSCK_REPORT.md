# Matched full fsck: Git vs adopted Go Pebble vs native Blood Pebble

Two separate verified 16 MiB, 66 selected-file, five-revision synthetic history cohorts. The original baseline (4,295 typed objects, original ROCK policy) is the main current native history. Optional experimental large-file ROCK policy created a separate independent canonical history (437 typed objects), not automatically enabled by this native full-fsck source integration. The verifier reads either existing v2 representation; do not conflate their object-count/storage policy.

Exact adopted Go Pebble source 23f47b5f6d09a8f87269a2e0e76fe79ccc5b32a0, binary SHA256 436fe2bc2593242fcc23900170c9e8acbc86dee25ba534a3b90ef181e0b8d0bb. Native Blood integrated source base f0560f189c93876256f3fd608f11a82c601b1056 plus exact three-file full-fsck patch, qualified integrated Git tree 1c0b272d07d89941d212b77f6379d29def0a701c; actual native public launcher and full verification helper equal the earlier independently qualified binary digests. Entire bundle digests in raw report. Git 2.56.1 and exact executable hash recorded.

## Actual timed medians (seconds), n=3 each

| Logical workload and physical store | Git fsck --full packed | Adopted Go fsck raw-packed | Native Blood fsck raw-packed |
|---|---:|---:|---:|
| Original ROCK, 4,295 Pebble objects | 0.580494 | 2.716825 | 0.383460 |
| Experimental large ROCK, 437 Pebble objects | 0.410578 | 1.102685 | 0.200875 |

| Cohort / tool | Samples seconds | Min–max seconds |
|---|---|---|
| Original Git | .490433, .580494, .668730 | .490433–.668730 |
| Original Go | 3.049185, 2.716825, 2.657576 | 2.657576–3.049185 |
| Original Blood | .383460, .391210, .380646 | .380646–.391210 |
| Experimental Git | .375898, .431921, .410578 | .375898–.431921 |
| Experimental Go | 1.102685, 1.214478, 1.000826 | 1.000826–1.214478 |
| Experimental Blood | .200875, .180103, .223285 | .180103–.223285 |

For the measured original-policy full verification operation, native was 1.51x faster than Git and 7.08x faster than exact adopted Go (identical raw Pebble store layout). Separate large-policy native measured 2.04x faster than Git and 5.49x faster than adopted Go on that exact smaller-object-count physical history. These are limited observational speedups with three fresh trials per tool, not broad system-wide throughput, production or universal Git-superiority claims.

## Method and proof

Each of three paired trials clones the corresponding previously verified native-created raw packed history twice, once for Go and once for Blood. Complete directory tree byte/mode digests identical to original and between the two Pebble clones. The Git reference is its previously verified equivalent logical 66-file five-revision history after separately untimed default Git GC; the same three Git history sources reused as fresh clones in the second cohort and actually separately timed, not reused timing results. Git 94 objects, five commits in each. Same selected working file hashes across all representations (16 MiB asset +64 source files + configuration). The earlier source reports independently validated all five historical images and are bound by digest. The Go/Blood comparison controls physical packed layout exactly within each pair; Git uses a different object model and verification semantics.

Seeded randomized serialized order per cohort/trial on exclusive machine window. New CLI process each operation, no cache eviction or CPU pinning. Timed only complete actual full fsck including CLI startup/public native executable dispatch. Copy/setup, file hashing, independent typed object inventory, and all final verification excluded. All 18 measured processes succeeded (no timeout, failed, skipped or censored sample). Each native and Go stdout exactly matches expected stored object count. The independent raw parser verifies all inventory IDs and native verified reachability (4,295 or 437; none unreachable in these two datasets). Every disposable clone's complete file tree digest before/after identical, and the untimed post-verification inventory run also leaves native clone unchanged. Generated redundant clone copies were discarded only after complete successful qualification; original generated source fixtures and raw report unchanged.

Git full fsck validates Git object/connectivity integrity; Pebble full fsck also validates typed physical copies, graph/ordered reconstructed manifest hashes and reference/index validity. This is not identical logical validation coverage or equal physical representation against Git. Neither timed operation verifies arbitrary dirty working tree files; separate untimed byte checks do. Native scope remains bounded v2, no reflogs/unsupported active recovery, no repair/delete. All earlier correctness and race gates passed on the byte-identical native verifier before timing.

## Reproduce

See benchmark_matched_fsck.py for exact command line and input checks. Input is previously qualified generated 16 MiB benchmark parent (source report, independent raw audit, three native/Git repositories), exact built integrated bundle, exact adopted Go executable and Git executable, optional separate qualified experimental large-file-policy candidate root (new-i/repo, source report), three-file exact patch source. Explicit approved timing flag requires a quiet machine. Optional discard-clones applies only to fresh disposable output copies after full verification. Raw result and source report digests in matched-fsck-run/report.json; SHA256 manifest for archived report and harness.
