# PBP01: measured ordinary native Pebble Blood v2 phase profile

**Diagnostic only; no production source change or wall-speed claim.** This profiles the qualified ordinary v2 default baseline (not GPV01 or any authority-root variant) on the same already audited 16 MiB sixth-edit fixture. Exact source overlay emits nested phase markers, actual CPU and I/O counters and aggregate raw work counters without polluting the in-language PBBATCH/sidecar capture. Both diagnostic helpers and interposer built; actual two-revision small independent public baseline/diagnostic test proved byte-exact capture, stage, commit, physical output, history, native/original Go fsck and dirty exclusion. Both full 16 MiB profile runs retain exact previously qualified 4,060-record PBBATCH, stage and canonical commit/physical output, 330 original historical +66 staged and 396 final historical hash checks, independent full native/original Go fsck, inclusive storage and dirty/unselected worktree. Every phase marker matched a nested closure; supported libc forwarding probe passed, including failed I/O. Optional allocation wrapper was **not** executed. No intervention in real repos or upstream branch.

## Actual repeated deterministic work

| Counter per operation | ADD | Commit |
|---|---:|---:|
| Actual returned bytes read (libc coverage) | 1,348,117,494 | 818,944,407 |
| Actual physical pack bytes read | 1,100,077,108 | 809,388,104 |
| Physical pack opens / pread calls | 97,354 / 375,371 | 35,483 / 217,442 |
| Actual bytes written | 51,559,953 | 1,602 |
| fsync / renameat2 | 96 / 5 | 73 / 7 |
| Independent logical graph calls | 12 | 8 |
| Graph actual raw bytes hashed + decoded | 394,115,039 | 140,284,172 |
| Manifest payload bytes fed to digest | 939,972,395 | 788,833,369 |
| Graph virtual read charge | 1,150,159,697 | 930,023,947 |
| Manifest calls | 880 | 606 |
| Manifest cache hits | 182,331 | 190,407 |

Counts were exactly repeated in both runs. Raw physical pack/index opens/preads and returned bytes match prior independently verified ordinary control diagnostics, as do read/write byte totals and fsync/rename. Instrumented total successful opens/closes differ by -89 ADD/-67 commit only outside those physical pack/index counters; no causal interpretation. Graph actual raw hash/decode volume is measured through actual load budget deltas (excludes virtual cache re-use); manifest payload volume is actual digest input, not CPU-time attribution to SHA specifically.

## Actual exclusive process CPU attribution

Nested diagnostic phase user/system CPU snapshots, inclusive child contributions subtracted. These are instrumented **CPU phase measurements**, not normal end-to-end wall latency. Marker overhead and host variation remain. Two same-host actual profile runs:

| Exclusive phase | ADD #1 | ADD #2 | Commit #1 | Commit #2 |
|---|---:|---:|---:|---:|
| `format.graph` | 2.027 s (52.0%) | 2.111 s (54.1%) | 1.492 s (71.5%) | 1.464 s (70.8%) |
| `format.scan_packs` | 0.428 s (11.0%) | 0.408 s (10.5%) | 0.330 s (15.8%) | 0.346 s (16.8%) |
| `pack.select` | 0.126 s (3.2%) | 0.122 s (3.1%) | negligible | negligible |
| Whole measured phase CPU | 3.895 s | 3.906 s | 2.086 s | 2.068 s |

Actual `format.graph` CPU under `staging.inspect_add` alone: nine calls, ~1.30/1.27 CPU seconds; under `staging.inspect_commit`: six calls, ~1.17/1.15 CPU seconds. ADD pack selection has 4,052 reused records versus eight kept, but is not the dominant CPU phase even with redundant hypothetical pack construction. Synchronous flush wait spans in these diagnostic runs were variable (ADD 0.147/0.056 s, commit 0.052/0.047 s), not the measured dominant CPU path. Raw wait4 peak memory is retained with prior caveat: inherited parent high-water/exec can confound RSS; no allocation or memory optimization claim.

**Discriminator:** actual current ordinary-v2 graph semantic verification dominates. Ordered manifest digest payload is ~940 MB per ADD and ~789 MB per commit in this fixture, plus actual typed object decode/hash. The next experiment should identify exact repeated manifest identities/ordered chunk sequences and preserve full corruption, physical identity and operation-boundary proof while avoiding demonstrably redundant digest work. No speculative optimization of `pack.select` has been adopted.

Exact diagnostic source overlays/preimages/closure manifest, independent prior fixture/historical oracle source, C interposer and strict phase parser, actual raw traces, two small preflight and two full profiles, source/helper SHA identities and deterministic archive manifest included. No production binaries, fixture repos, paths from real users or unsupported tracing workaround published.
