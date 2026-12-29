# Large-policy native remaining overhead and same-root restore candidate

Basis: exact 5a1ecb5797f3b996aab6f6788a6b4bb9f5e7bb74 tree aa6bf77ec5e880b368a6968db3a14380b70cacd4 plus independently qualified four-file opt-in 1 MiB/64–256 KiB ROCK policy. No branch change; same source as preceding paired report. Diagnostic copied a synthetic 16 MiB five-revision history, modified 4096 bytes, committed revision six, modified worktree and restored exact SHA. Ptrace is unavailable in this environment; existing libc interposer used instead (real functions and errno preserved, hidden libc/direct syscalls not measured). Instrumented timings not compared. No timing claim.

| Wrapped events | Add | Commit | HEAD nested restore |
|---|---:|---:|---:|
| Pack data bytes pread | 2,711,784,719 | 2,764,799,725 | 2,558,154,990 |
| Pack preads | 108,552 | 107,640 | 99,536 |
| Pack opens | 31,633 | 32,353 | 30,280 |
| Working regular-file bytes read | 100,663,296 | 0 | diagnostic target |

Add selected exactly one 16 MiB asset, read six file-equivalents (the multi-pass strict capture/revalidation path). Anonymous spool written 33,600,592 bytes and reread 67,201,344. Pack data reads dominate amplification even after reducing object fragmentation. Recorded fsync counts/elapsed wrapped events are in `add.json`, `commit.json`, `restore.json` but timing is contaminated by instrumentation and concurrent build activity; no claim durability is costly. All three commands succeeded, and restored bytes SHA matched. These are diagnostic lower bounds, not block-device physical I/O or CPU samples. Large policy not switched by default.

## Narrow candidate: identical current/source root inside nested selection

`nested-restore/main.blood::select` currently performs `entry_list(path,s.current)` and `entry_list(path,source)`; each independently reruns full typed strict closure, pack duplicate/header/address checks, raw manifest checks and imports tree entries. If source and current typed IDs equal, the selected entry must be identical. Reuse the already verified entry *only inside that one invocation*. Index-tree independent selection unchanged, distinct source selection unchanged. No cross-checkpoint/persistent caching, and `start`, `verify_journal` each obtain fresh proof. Every journal-publish/retain/install/head/complete `pins` checkpoint and worktree preimage, target materialization, slot proof, CAS, ticket, locks, data/dir sync, rollback/recovery paths unchanged. Noncooperating pack corruption at future checkpoint still fails; no claim a hostile mutable filesystem has an atomic snapshot. Full history bitrot detection at each original mutation checkpoint remains; a redundant, second identical selection proof at the same read checkpoint is removed. The candidate is limited to nested restore only; root-level restore not altered.

One isolated source patch `same-root-select.patch` (actual change 1 statement + comments), no format/wire or history change. Baseline release native nested helper SHA a2ffc7a87e4df67a82dff514a1ee72b21c69a6a11bb77da3b507189a83f85abc, candidate e0a5f744a21fde5cdff0eafe8293324c81dabc2f5eb27f2b2f2ea6dc4058564e. All other public helpers identical, see manifests. Rebuild pinned Blood 0.0.26/Clang19 via existing workspace `blood build --release --offline pebble.nestedrestore.main` under nested-restore directory. Actual original Go pinned native interop and reverse v4 recovery: 49/49 existing nested transactions passed. New focused actual native both baseline/candidate 12/12 test cases including HEAD and HEAD~1 exact target bytes/mode, unrelated file/marker/index/ref/pack hashes unchanged; corrupt packed bytes at journal-publish (prepublication no journal or live mutation), retain (journal stays, preimage unchanged) and completion (journal stays, target exact), recover after restoring original pack bytes. Same 16 MiB synthetic six-history copied input, exact restored SHA and unchanged metadata. No skipping later validation.

| Wrapped events, exact same six-revision history | Baseline | Candidate | Reduction |
|---|---:|---:|---:|
| Pack bytes | 2,558,154,990 | 2,215,496,534 | 13.4% |
| Pack preads | 99,536 | 84,376 | 15.2% |
| Pack opens | 30,280 | 26,732 | 11.7% |
| fsync calls | 20 | 20 | 0% |

Raw wrappers in `qualification2/{old,new}-restore.json`; `qualification2/results.json` complete 12 cases and exact counts; `io_profile.c` reproducible interposition code. `check_same_root.py` reruns all targeted tests and same-source diagnostic. `paired_restore.py` ran during an approved exclusive window on fresh copies of the exact previous 5-revision/16 MiB large-policy history. No other workload timed. All six public operations verified exact target SHA and invariant metadata outside timer. No claim Git defeated.

## Next architecture, not implemented here

Pack proof remains centric: 2.5–2.8 GB of wrapped reads for a ~17.5 MB store in each command with five/six revisions. Both add/stage and commit collect full catalog and independent HEAD/staged closures multiple times; nested snapshot loads `read_head`, index tree/base/next when present, then `list_refs`. A conservative follow-up is one bounded, descriptor-anchored proof scope for canonical HEAD/index/catalog roots at *each* independent checkpoint (packed-only initial scope, loose/mixed fallback). Reuse pack validation inside checkpoint but not across mutation; exact metadata bytes, namespace pin, ordinary fd identity, independent typed SHA, duplicate, raw manifest SHA, closure depth/edges/limits and tag bindings. Preserve per-root acceptance rules, not merely union-budget false negatives; re-run cold refs/catalog checks and corruption injection between independent checkpoints. Current stage-session code is precedent but restoring journal-specific proof should be tested separately. No persistent stat-only trust. Bigger durable transport optimization requires explicit versioned intent design if full batch replaced by existing-object references; retaining exact old payload and physical validation means memory/framing alone won't eliminate most of the profile. User storage priority addressed separately by retention agents, not this patch.

## Exclusive uninstrumented paired restore result

| Same-source large-policy variant | Three fresh run samples (s) | Median (s) |
|---|---|---:|
| Baseline | 4.393685930, 4.579240215, 4.376511826 | 4.393685930 |
| Same-root select candidate | 3.800081576, 3.796211486, 4.324326252 | 3.800081576 |

Median reduction 13.51%; candidate lower in all three matched trials. All six `verified`: exact restored asset SHA, snapshot metadata byte hashes unchanged, no active worktree journal. No other operations timed; no fresh Git or Go comparison; do not substitute this isolated result for previous full workflow. Distinct source still receives original separate proof and measured result is only HEAD nested restore. Raw six-run report `paired-restore/report.json` includes exact public binary hashes and samples.
