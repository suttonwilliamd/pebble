# GPV01: guarded resident packed semantic view (ordinary v2)

**Qualified experiment; rejected for performance adoption.** This is ordinary native Pebble Blood v2, not the earlier authority-root prototype. No source adoption, default policy change, production migration or Git speed claim.

The candidate makes the already strictly decoded raw pack images the single owner of immutable bytes during one guarded stagewriter operation. Typed offsets plus aggregate physical duplicate charges replace the second copied per-ID map. The current reference forest and prospective staged tree each get independent strict semantic validation and read budgets over a bounded <=32 MiB view, with fresh full raw pack/index/catalog byte and identity, namespace, loose-absence and guard/metadata observations before/after each proof. Existing old staging/index inspection, all selected worktree recapture, final CAS, every flush, recovery and full fsck remain unchanged. Above 32 MiB actual legacy strict semantic path remains available. This is the documented cooperative dual-guard contract, not a guarantee of detecting an arbitrary hostile transient mutation that occurs and disappears between observed boundaries.

## Actual correctness

231 focused native/script checks passed: 5 native raw-view unit vectors, 54 writer integration, 58 regular recapture, 59 public ADD, 23 independent packed graph/ref golden checks, 31 real diagnostic boundary checks, and one >32 MiB strict fallback. Actual 36,701,682 raw pack bytes fallback produced identical 12-file/4-directory sync acknowledgement, exact stage bytes and 14 typed objects verified by both native and frozen original Go. Three actual independently matched public 1 MiB+source revisions produced identical stage index/PBBATCH/PBCOMMIT, history, all physical pack/index/catalog bytes and native/Go full fsck, with dirty post-stage and unselected bytes excluded. Persistent same-mtime corruption, same-byte identity swaps, namespace/loose mutations refused at observed boundaries; a valid ref before initial catalogue capture was observed as part of that graph, and a transient loose entry created and removed before the next observation was not claimed detectable.

## Actual same-host 16 MiB sixth-edit diagnostic (not latency)

| Counter | Ordinary v2 | GPV01 |
|---|---:|---:|
| ADD physical pack bytes read | 1,100,077,108 | 963,038,391 |
| ADD pack opens | 97,354 | 64,367 |
| ADD total read bytes | 1,348,117,494 | 1,211,079,418 |
| ADD bytes written | 51,559,953 | 51,559,953 |
| ADD fsync / renameat2 | 96 / 5 | 96 / 5 |
| Commit physical pack bytes | 809,388,104 | 809,388,104 |
| Commit fsync / renameat2 | 73 / 7 | 73 / 7 |

Successful Linux libc interposition coverage, not a kernel-trace or wall-latency measure. ADD pack bytes -12.46%, opens -33.88%, total read bytes -10.17%; no writes/syncs removed. Raw wait4 ADD peak RSS 123,388→135,068 KiB. Unchanged commit executable and identical I/O nevertheless report 84,808→135,068 KiB, with the same later high-water value repeated across children; inherited parent high-water confounds RSS, not robust memory evidence.

## Three matched uninstrumented pairs, all retained

| Pair/order | Baseline ADD | GPV ADD | Baseline ADD+commit | GPV ADD+commit |
|---|---:|---:|---:|---:|
| 1 baseline then GPV | 4.651 s | 4.994 s | 7.049 s | 7.203 s |
| 2 GPV then baseline | 6.196 s | 4.756 s | 8.641 s | 6.885 s |
| 3 baseline then GPV | 4.557 s | 4.541 s | 6.207 s | 6.972 s |

Paired median ADD ratio 0.99648 (only 0.35% faster; separate medians 4.651→4.756 s, 2.27% slower). Paired median whole ADD+commit ratio 1.02187 (2.19% slower; two losses). Even the unchanged commit helper ranged widely, with paired ratios 0.9212, 0.8708, 1.4736. Noisy host and mixed results do **not** establish a reliable wall-speed gain. Do not adopt this candidate as a performance optimization.

All eight diagnostic/timed trial rows preserve original independently verified workload outputs including the exact 4,060-record PBBATCH, staged index, canonical commit identity/wire, 330 old-history+66 staged and 396 final historical hash checks per trial, independent native and original Go full checks, exact physical output, unchanged dirty/unselected worktree, and inclusive retained repository plus external intent storage. Full raw rows, source/preimages, test-only overlays, harness, independent historical oracle and manifests are in the exact evidence archives. No binary or fixture repository published.
