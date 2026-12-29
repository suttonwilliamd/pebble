# Native nested restore checkpoint-local identical-forest snapshot

Source: exact Blood 5a1ecb5797f3b996aab6f6788a6b4bb9f5e7bb74 tree aa6bf77ec5e880b368a6968db3a14380b70cacd4 + the previously qualified four-file opt-in larger-file policy + prior one-line same-root select patch. This separate second candidate changes exactly `format/restore_session.blood` (new) and `nested-restore/main.blood`. Build pinned Blood 0.0.26/Clang19 with existing workspace, `blood check --offline pebble.nestedrestore.main` and `blood build --release --offline pebble.nestedrestore.main` in nested-restore. Only nested helper binary changed; baseline and candidate bundle SHA manifests included. No branch/default switch.

## Proof and scope

Original nested `snapshot` invokes `read_head(path)` and `list_refs(path)` via `catalog`, both recursively verifying the entire current history. When staging index is canonical neutral, loose object dir empty, and exact symbolic HEAD identifies the only canonical branch ref, both graph root vectors are literally identical `[current]`. Share the identical original `verify_roots` traversal inside *one* snapshot invocation only. No general multi-root union, so independent graph object/edge/metadata/byte/depth limits and semantic traversal ordering unchanged; no weaker limits or false-negative union budget. No per-root result cached across journal phases. Different historical source `select` retains its original independent proof. Every other shape (loose/mixed, multiple refs/tags, staged/prepared/consumed index, missing current) returns to original strict path; malformed required metadata fails, never silently ignored.

`restore_single_root_session` opens anchored root/.pebble/objects/refs descriptors and matches caller's anchor identity; initial marker/HEAD/index exact expected bytes, canonical branch ref exact bytes and typed commit ID, raw all-ref enumeration, pack namespace stamps and complete physical scan. Original `verify_roots` unchanged, including every object typed SHA, all duplicate/loose absence checks, raw file-manifest SHA reconstruction and existing graph bounds. At end, re-open path and verify all anchor identities, exact metadata bytes, empty loose namespace and same pack name/stat list, complete pack scan including derived index/catalog checks, all-ref enumeration still exactly same single branch, exact raw branch bytes, marker/HEAD/index/branch identity stamps. Caller additionally rechecks its originally anchored marker/HEAD/index ordinary leaf identities and full bytes before constructing Snapshot. This is a cooperating-writer and descriptor-anchored checkpoint proof, not an OS immutable snapshot or guarantee against a hostile filesystem mutating and restoring contents between reads. No across-checkpoint stat-only trust. All transaction independent journal-publish/retain/install/head/complete pins still call fresh snapshot; exact target bytes, journal, move tickets, worktree CAS/preimage, file/dir sync, rollback and recovery unchanged. Active journal is intentionally allowed in this helper: its existing separate verification remains mandatory.

## Qualification

- Actual old pinned-Go/native v4 nested restore integration 49/49 (including reverse Go recovery, named faults, SIGKILL, parent identity races, unsupported paths and file modes).
- 37 focused native checks: 22 baseline/candidate ordinary/fallback or corruption cases, 15 deterministic mid-proof race injections at third `.pebble` open, i.e. final reanchor, not a fabricated test hook in production. Neutral HEAD and HEAD~1 exact restores, multi-ref same and distinct target fallback, valid mixed-store duplicate fallback, staged/prepared/consumed fallback, corrupt duplicate/pack/ref refusal. Races: corrupt pack data/index/catalog, hidden malformed pack name, introduced loose duplicate, branch target and same-bytes identity changes, extra valid ref, HEAD change, index content and same bytes identity changes, format change, metadata/refs/objects directory rebind. Each failed before journal creation or target mutation, and exact expected metadata after external mutation was unchanged by candidate. Source and raw results `check_snapshot.py`, `session_pause.c`, `focused-results.json`.
- 12 previous exact same-root journal and large-asset checks re-run baseline versus candidate: HEAD/HEAD~1 exact, pack corruption after journal-publish/retain/complete seams refused with correct preimage or retained journal; restored original physical bytes before recovery, all exact. Same copied six-revision 16MiB asset returned expected SHA, metadata unchanged, no active journal. `check_recovery_and_counts.py` and `corruption-checkpoint-counts/results.json`.

## Diagnostic I/O counts only, matched same six-revision synthetic fixture

| Wrapped libc metric | Previous same-root candidate | Snapshot candidate | Reduction |
|---|---:|---:|---:|
| Pack data bytes | 2,215,496,534 | 1,504,990,400 | 32.1% |
| Pack preads | 84,376 | 63,544 | 24.7% |
| Pack opens | 26,732 | 16,316 | 39.0% |
| fsync calls | 20 | 20 | 0% |

Counts are lower bounds (wrapper cannot observe direct syscalls/hidden libc; no physical disk throughput or CPU claim). Previous original large-policy baseline before either restore experiment 2,558,154,990 wrapped pack bytes; second candidate 41.2% less than that diagnostic, not a latency claim. A paired HEAD-only release timing was subsequently completed (below). No claim of general restore improvement, Git superiority, or storage win. No active source changed. Archive patch, exact source files, report, raw focused/diagnostic outputs, tests and SHA manifests only; omit disposable repos/build binaries/compiled shim.

## Approved exclusive paired native public HEAD restore only

Exact previously qualified 5-revision 16MiB asset fixture, same opt-in larger ROCK policy and same-root select source as baseline. Three fresh randomized interleaved copies per candidate; full required public operation timed; verification and input preparation outside timing. No other operations compared or timed. All six verified exact restored SHA, full snapshot repository metadata unchanged except permitted completed worktree artifacts, and no active journal.

| Variant | Three fresh samples (s) | Median (s) |
|---|---|---:|
| Same-root select baseline | 4.663153173, 3.641208458, 3.919228143 | 3.919228143 |
| Neutral single-root snapshot candidate | 3.556002324, 3.053286379, 2.825760557 | 3.053286379 |

Median reduction 22.09%; every matching pair candidate lower. Raw six-run `paired-restore/report.json` contains exact samples, full bundle SHA, verification; copied harness scope label corrected to identify this second candidate, no numeric result changed. No measured Git/Go here, no multiplication of separate benchmark speedups or claim of other workloads. This is a separate qualified candidate, not integrated.
