# Same-phase add inspection consolidation

Linux native Blood 0.0.26 / Clang 19; exact baseline core 51723be6366eb26abcd6f829ca08011afdcdeb4d. Reuse the already completed initial stage inspection in the same unchanged phase: candidate_matches -> capture_bundle -> stream_stage -> plan_stage, and guarded writer's first verify_plan. No across-phase proof cache. Validate exact canonical index fingerprint and tree envelope before reuse; independent final full inspection compares HEAD, current revision, tree, state, every entry ID/path/mode/length, index fingerprint and capabilities. Retain actual selected file planning and recapture, marker and deletion checks, independent stream post-recapture inspection, exact physical equality, all publication/mutation/recovery and fsync checkpoints. The later stage-writer symlink fallback still independently replans. Standalone public wrappers obtain their own fresh initial snapshot.

## Real repeated public add, same opt-in large policy

Actual sixth revision from identical fresh copies of the verified 16 MiB five-revision native fixture: a 4,096-byte deterministic binary edit plus one appended source line, explicitly add both selected files. Time includes external intent directory creation and actual CLI execution. Balanced serial randomized pairs; no commit time and no Git comparative claim. Actual full native and frozen optimized Go fsck, independent raw history and staged tree (330 historical + 66 staged file hashes/trial), exact full metadata and inner sidecar/batch hashes, selected worktree bytes and identical acknowledgment outputs. All 20 timed trials verified.

| Group | Baseline median | Candidate median | Faster pairs |
|---|---:|---:|---:|
| Initial, 3 pairs | 7.347184 s | 6.844931 s | 3/3 |
| Independent, 7 pairs | 7.361752 s | 6.657333 s | 6/7 |

Independent median elapsed reduction 9.57%, median paired ratio 0.90546; user CPU medians 4.968629 -> 4.163351 s. Ranges overlap and one candidate was slower. First group one essentially tied, median paired ratio 0.93164. Not a Git win or a whole-workflow speed claim. RSS samples include parent process high-water marks; no memory claim.

Separate real libc wrapper diagnostic, exact same paired workload and verification: pack bytes 2,358,357,356 -> 2,085,274,898 (11.6% fewer), preads 88,419 -> 76,877, opens 25,558 -> 22,460. Pack/directory fsync 31/12 unchanged. Actual worktree read bytes 83,888,915 and pread bytes 16,777,783 unchanged exactly. Wrapped events are diagnostics, not physical disk reads. No data-retention changes.

Default candidate release hash 8c0df5e54ed41944a3f857693d62cc6773b86e5896e5313910525ea326c2129a; opt-in tested e90308693c655d11108f42d1bc3d655628dba6d1ffae54804129e9198c65cf85 (baseline opt-in a7b09b42e23601a1193687433fdf032d42c39194a285464897bda9d98fc1c038). Exact same other public helpers. Opt-in is not default. Paired harness calls the independent fixture/raw verification scripts from the preceding verified four-way report. No actual user repositories used.

## Full release qualification

87/87 native test definitions, 37 members, 33 release roots, 164/164 codec vectors, 1,204 canonical proof-oracle checks, 37 repository init and 42 durability scenarios. Exact rebuilt default add SHA matches candidate above; only four release roots change (staging planner, transport, stage writer, add workflow). Actual 44/44 public CLI, 59/59 focused add (faults, recovery and contention), 37/37 standalone staging, 24/24 exact transport, 54/54 mixed-symlink stage writer and 58/58 regular-only recapture scenarios. Matched full default 16 MiB + all source files stage uses two pack frames; 66 independent staged file hashes and full native/Go fsck pass, exact installed intent retry after later worktree change leaves stage untouched. The transport comparison uses pinned stock Go default policy: the optimized large-file Go reference mismatches the stock transport oracle on the 8 MiB fixture for both baseline and candidate; stock Go passes 24/24 on both. No Go feature changes. First CI attempt hit compiler cache disk full after all 87 native tests; official cache prune freed regenerable cache, clean full rerun succeeded. No source change to bypass failure.

Evidence includes raw paired results, diagnostic, exact executable hashes, qualification logs and reproducible scripts.
