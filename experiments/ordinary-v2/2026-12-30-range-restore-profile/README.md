# December 30, 2026: matched range-read and restore profiling

Synthetic workloads only. Isolated diagnostics and candidate; no active source changes or adoption. Native baseline 344b5a8935a60900b82a7240d87e7c9b95ea8724; optimized Go reference 5e32fde099115f7ed3b3e0471e2812c6f0ead01b default loose; Git 2.56.1. Three cyclic-order uninstrumented trials; independent exact state checks. Different storage and recovery contracts, no claim of full durability equivalence.

16 MiB sixth-edit ordinary add+commit medians Git 0.673319 s, Go 2.514166 s, Blood 5.313881 s; 1 MiB long history Git 0.04406 s, Go 1.088 s, Blood 1.130 s. The separate native instrumented ADD/commit exact pack range repeat fractions are 95.23% and 93.51% for 16 MiB. Counts are returned libc bytes, not physical I/O or guaranteed eliminable work.

Fresh 16 MiB restore HEAD wall Git .029226 / Go 3.598640 / Blood .782642 s; historical .022756 / 5.265522 / 2.427910 s. 1 MiB long history HEAD .007579 / .909274 / .110664 s; historical .004365 / 1.469820 / .481584 s. Native retains both original dirty preimages, Go clears completed journals, Git differs. Separate candidate historical restore matched baseline speedup 4.02x and 5.73x with same 20 fsyncs and exact outputs. HEAD CPU qualification unresolved; no adoption. See HISTORICAL-RESTORE.md.

Unpack evidence.tar.xz for source harnesses, instrumented raw text traces, full machine-readable reports and test results. Synthetic test bundles and compiled binaries intentionally excluded.
