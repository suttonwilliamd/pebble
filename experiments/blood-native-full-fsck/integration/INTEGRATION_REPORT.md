# Native full fsck integration qualification

Exact base GitHub commit f0560f189c93876256f3fd608f11a82c601b1056, tree 6ac079e262185ee5a6fa77e5ed6ffb3547c4c954. Authorized connector recursive tree verified 788 blobs, no truncation. Reconstructed a fresh isolated checkout from the already verified staged source (743 exact blob hashes, including all 283 Blood files) and 45 newer archive-only files whose local bytes match each remote Git blob SHA1. The complete local git write-tree equals exact remote base tree. No upstream commit, push or source changes outside isolated copy.

Applied original qualified full-fsck patch cleanly. Local staged delta exactly 3 paths:
- blood-port/format/fsck.blood (new)
- blood-port/format/main.blood
- blood-port/public-cli/main.blood

Local integrated Git tree 1c0b272d07d89941d212b77f6379d29def0a701c. Exact byte match to independently qualified source files; no unstaged tracked changes; integrated patch and three-file manifest included. Existing reconciliation receipt, retention receipt, hunt graph, staging and historical capture proofs remain source-identical, no workspace membership, CLI route, Go code or workflow script change beyond adding fsck and fsck-inventory to existing public dispatcher.

## Full actual native CI

Executed unmodified blood-port/ci/qualify-native.sh with Blood 0.0.26 and Clang19 Linux, new private cache, exact current workspace. Exit 0. 30 workspace members, 26 executable roots, 25 test-containing packages, **66/66 actual native definitions passed**, no skip/refusal/failure, full check passes, lint retains unchanged existing reconciliation Copy advisory only. All 26 release executables built via declared manifest modes, including exact closure-reduced roots. 164/164 codec, 37/37 initialization, 42/42 durability native disposable scenarios. Installed public bundle runs and help includes fsck and fsck-inventory; prior route text preserved. CI script's external Go variants deliberately skipped by its design, and separately executed focused external tests below. No hosted CI verdict claimed.

## Exact integrated external qualification

- 69/69 full native fsck tests re-executed using current integrated public bundle and Go oracle, independent raw inventory/reachability checks, real current native add/commit histories, all corruption/unsupported state gates.
- 18/18 deterministic observed final-checkpoint races reject changes without writes.
- 44/44 existing actual public CLI mutation/recovery/status/diff/ref tests and 46/46 public checkout tests passed with pinned original Go executables and exact recovery helper.
- Actual integrated release codec SHA256 badbd93d2bfbfb4453ed2ca36f7d2219d878eb5277c6d3b0b28f6631effe2cae and launcher d7617104897653cace5b1f0f5dfee262020197dbc2236e1198d4633299daefc5 match isolated full-fsck qualification bytes exactly. Entire 11-binary installed bundle hashes in BUNDLE_SHA256SUMS.
- Native full verification scope is previous qualified bounded v2 scope: all physical published copies and semantic closures incl unreachable, references and staging roots, no repair/GC/working-tree inspection; v2 has no reflogs and known unexplained reflog namespace fails closed. Existing full 16 MiB three-history untimed independent correctness evidence is applicable to byte-identical codec binary. No broader production, arbitrary hostile mutation or power-loss claim.

CI log normalized only local isolated/cache paths; CI_RAW_SHA256 preserves untouched original log digest. JSON and focused console output unchanged; no private machine paths in public artifacts. Source and evidence frozen before any paired fsck timing. Timing harness prepared separately to compare actual integrated Blood public CLI and exact adopted Go on byte-identical raw packed disposable copies, plus Git full fsck on equivalent five-revision logical history after Git GC. Original 4295-record cohort is distinct from optional 437-record experimental large-policy raw packed fixture. No timing executed or claimed as of this integration qualification.
