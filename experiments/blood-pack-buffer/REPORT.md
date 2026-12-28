# Blood native pack validation: measured profile and isolated buffering experiment

Baseline is the qualified integrated Blood prototype at ec469aac7afb30e5cdcfb4355dc68153bb586d44. This is not the full Pebble product, and this is not a language comparison. Workload is a 1MiB deterministic binary, 64 source files and same selected ignore config, actual explicit-selection add and native commit (including intent process, batch framing/write, append and guarded commit), initial commit + four localized changes, three fresh randomized before/after pairs. No setup that is required for a logical operation is hidden. Both variants use same ROCK parameters, same storage format and durability/recovery steps. No changes to upstream or shared integration. See sibling blood-native-first for original Go/Git comparisons, not mixed into this paired native result.

## Observed baseline profile

On a separate extra localized edit after five commits, the original release binaries were profiled with LD_PRELOAD libc call counters after strace was denied. Wrappers preserve arguments, real call and result, errno; numbers are observed libc calls and bytes, not all syscalls or device I/O. Direct or hidden libc paths are not counted, and inclusive wrapper time is not necessarily time in kernel. Instrumentation and an independent uninstrumented full control give byte-identical pack, record, refs, HEAD/index and history. Instrumented timing is diagnostic only; fault-hook prefix runs are cumulative estimates including startup/failure handling, not disjoint exact phase timings.

| Phase | Pack bytes read | Original pread calls | Buffered pread calls |
|---|---:|---:|---:|
| Add | 201,495,281 | 122,106 | 76,465 |
| Commit intent | 43,176,594 | 26,836 | 17,989 |
| Commit pack append | 1,336,205 | 22 | 22 |
| Guarded commit | 120,932,258 | 70,836 | 53,106 |

Same content, exact same observed byte counts and original pack opens after change. Original add also did 37,394 physical pack opens and 36,843 loose-object opens (all missing), 6,294,960 working-file read bytes and 90 fsyncs, accounting for ~43ms observed inclusive sync time. Original guarded commit did 26,232 pack opens, 25,992 failed loose-object opens and 38 syncs (~14ms). The original uninstrumented extra-edit phase runtime was .538s add, .090s intent, .012s pack append, .276s guarded commit. Repeated validation dominates over the tiny framing step and is not primarily fsync time here. Add recaptures staged/working input and checks the graph/namespace before distinct publication boundaries; commit similarly verifies current pins/catalog/graph at distinct mandatory durable boundaries. Old data must continue to be validated according to the actual existing model, not silently downgraded.

## Narrow isolated candidate

Only format/pack.blood changed: scan_pack reads through a bounded 32KiB sequential cursor and hashes each filled block once. It parses record headers from the very bytes committed to the digest, consumes/skips stored bodies without copying them, and retains existing type/length/count/order/bounds/framing/footer checksum/name and initial/final ordinary-file stamp validation. Complete body exhaustion required. No whole-pack buffer or cross-scan cache. read_packed_record, per-object opens/stamps/logical hashes, loose or physical duplicate detection, graph and raw manifest validation, all durability/lock/intent/recovery steps unchanged. On malformed/truncated files the first failure label may differ if read-ahead hits an I/O/truncation error earlier; corruption remains a rejection. Exact diff is buffered/pack-buffer.patch, full source buffered/src/format/pack.blood.

## Paired uninstrumented release results

Medians below; initial n=3 fresh runs; repeat n=12 localized edits per variant (four correlated edits on each of three fresh repos, not twelve independent runs). This is a modest sample and results are observational rather than a claim of statistically guaranteed speedup.

| Phase | Original seconds | Buffered seconds |
|---|---:|---:|
| Initial add | .120522 | .095919 |
| Initial full commit | .095748 | .094754 |
| Initial add + commit | .214801 | .193185 |
| Repeat add | .343347 | .331857 |
| Repeat full commit | .265691 | .250803 |
| Repeat add + commit | .617071 | .572797 |

Initial combined 10.1% lower (ranges .210–.247 original and .185–.198 buffered). Repeat combined 7.2% lower (ranges .413–.770 original and .405–.783 buffered): overlapping distributions, not every revision improved. Repeat commit intent .068123→.059595; pack append .011718→.011460; guarded writer .183305→.179510. The medians of independently measured components need not sum to the total median. In the separate instrumented extra-edit diagnostic the add pread count drops 37.4% but wall time rises .471→.606s; one instrumented sample is noisy and not a release speed result. The candidate reduces physical calls, not actual validated bytes or mandated scans.

## Qualification

14 native definitions, zero lint, 65/65 pack cases, 124/124 graph cases, 114/114 ref cases, 10/10 independent original/candidate buffer-boundary fixtures (including header crossing 32KiB, raw and compressed multiblock, exact body boundary, missing index, valid duplicates, invalid/trailing/truncated records and corrupt duplicate). Native add 59/59; guarded commit 41/41 including fault/kill/retry and reverse Go recovery. Exact canonical records and physical pack bytes, HEAD/index/refs and every typed add/commit batch of six timed repos identical to the independently old-Go-qualified deterministic histories. All six native heads/graphs revalidated; extra-edit instrumented outputs also exact. Independent original Go additionally read candidate HEAD and HEAD~1 (4 asset/source hashes) and passed fsck. Final paired report verified=true. All fixtures synthetic; no live repositories touched.

## Next optimization candidates, ranked

1. Reduce graph-local per-object physical reopen and tiny header+payload reads. Physical scan already runs once per graph, so merely saying “one scan per graph” is not a new optimization. Consider contiguous bounded reread of header+stored record in the same anchored ordinary fd, with current stamp/header/address/hash checks, exact physical duplicate checks and no namespace bypass. Then bounded graph-local descriptors or pre-indexed scanning may cut open/stat overhead, but prove fresh namespace/catalog/pack validation at graph begin/end, detect replacement/corruption/duplicates, preserve explicit limits and no reuse across mutation checkpoints. Treat descriptors as references to specific objects, not proof names remain bound. Test corrupt nonneeded data, missing/added packs, concurrent leaf replacement, duplicate mismatches and crash boundaries before benchmarking.
2. Avoid repeated same-pin same-operation validation only where the existing protection and failure order are demonstrably preserved. Snapshot and prove exact identities, and reconsider caller architecture around required boundaries rather than assume mtime proves immutability. Native graph still re-verifies many old objects across independent safety checkpoints. Reuse of a graph across checkpoints is not safe by default.
3. Reuse captured working-file bytes only under a provable unchanged identity/content/transaction scope without dropping post-publication guards. The observed six reads of the selected bytes are a useful lead, not grounds to remove revalidation. Bundle/intent/test architecture may be consolidated for a single in-process native command eventually.
4. Optimize fsync only through a separately qualified transaction design, never remove barriers. Not top measured bottleneck on this host. Real disks may differ. Tiny Python framing is not significant (.2ms-ish median).

## Reproduction and raw data

Original binaries are pinned by SHA in runs/frozen-1m-repeat/report.json and original benchmark. Diagnostic sources io_profile.c and profile_native.py; gcc -shared -fPIC -O2 -o io_profile.so io_profile.c -ldl (no ptrace needed). Candidate copied source workspace buffered/src with dependency layout unchanged. Build using installed Blood toolchain, preserving measured binaries in buffered/bin. Test outputs under buffered/tests; check_buffer_boundary.py contains additional differential cases. For a new timing use compare_buffered.py --approved-timing --out runs/NEW, then --verify-existing --out same exact directory (old Go verification untimed). Existing paired raw data buffered/runs/paired-1m/report.json. Native benchmark scripts and fixture generator are in sibling blood-native-first. Set `PEBBLE_BLOOD_PORT` to the measured baseline build directory, `PEBBLE_GO_BINARY` to the original Go executable, and optionally `PEBBLE_FIRST_BENCH` to the reproduced first benchmark directory. Use exclusive timing windows, same host and explicit exact fixture for comparison.
