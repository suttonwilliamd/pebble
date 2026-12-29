# Strict nested restore checkpoint optimizations integrated

Exact preimage is current status-adopted 3d85 code-equivalent local tree **277d9ba061b685f62e00790c987cb3a71a284e7f**. Reconstructed all tracked source and archive files into independent clean checkout, matching exact base Git tree in new local index. Applied the two already published/qualified candidate patches sequentially (same-root selection SHA256 5d1875898bfbe3980528b68d23a59dc3de1551e178401eddff06e157a96de19e and snapshot SHA256 ae24662ba18455c37fab28a3dde5b4887cccf22b605f77d5eb8120b26a948651). Both resulting production source byte images exactly match the previously qualified combined snapshot source. Exact new local staged tree **10ab446f40f824950498d8d1a0ec065adab0340b**, only two files (82 insertions, three deletions):

- blood-port/format/restore_session.blood (new, 66 lines)
- blood-port/nested-restore/main.blood

The optional large-ROCK writer policy is **not** applied. All prior source, retention, status, writer, planner, reconciliation, root restore, public routing and CI unchanged. Root may layer these exact files on latest branch after checking preimages; separate new retention changes can coexist. No upstream push. Git diff check clean, no unstaged tracked modifications.

## Scope and unchanged guarantees

Selection: within one nested selection call, when source typed commit ID exactly equals current, the already strictly verified current-tree leaf is reused; staged index and distinct source still independently verified.

Snapshot: only packed-only, canonical neutral staging index and exact one canonical branch matching symbolic HEAD. The original HEAD graph and full ref-catalog graph in this case have identical root vector. Reuse one complete same-root graph traversal inside that checkpoint, not across any mutation step. Preserve complete anchored raw initial/final pack framing/checksums and namespace, canonical exact marker/HEAD/index/ref bytes, typed object and duplicate checks, manifest reconstruction/checksum, independent graph limits, ref and directory identity checks. A separate fresh proof per journal/retain/install/head/complete checkpoint; unchanged worktree/write guards, preimage/target/move-ticket/namespace/durability and journal v4 recovery. Strict fallback for multi-ref/tag, loose/mixed, staged/prepared/consumed or otherwise unsupported shapes; invalid metadata fail closed. No new cache, format, storage or restore path policy change. Existing Linux/cooperating-writer constraint and bounded verification; does not promise a hostile filesystem atomic snapshot. No root leaf or general checkout change.

## Full actual native CI, current source

Unmodified native CI script, Blood 0.0.26 #9278c48e / store vintage #33f2e756, pinned Clang19, offline, new private compiler cache and BLOOD_NO_VERDICT_CACHE=1. Exit 0: **70/70** actual native definitions, no skips/refusals/failures, **28/28** native release executable roots, full workspace check and existing lint advice only (reconcile Entry copy size and retirement-inspect ID unmarked copy), original codec164/init37/durability42 smoke, 11-binary public install/help. No hosted CI claim.

Final exact installed public bundle differs from previous status-integrated manifest **only** in nested helper. Previous strict nested SHA256 a2ffc7a87e4df67a82dff514a1ee72b21c69a6a11bb77da3b507189a83f85abc. **Fresh integrated optimized helper SHA256 65db5c76d4d93a28a8424fbc5c20515fdaa434183131cf09edbdb79e518846f5**. Original archived opt-in same-root/snapshot codegen hash 7af29b3b64912d83f05767548456514bf03d1457db49a969935146bfbe49277a differs despite exact matching two source files, because integrated source context changed. Accordingly all affected focused/large tests were rerun using actual newly rebuilt 65db... helper; no inference from source equality alone. Preliminary archived-helper proof retained separately for transparency, not counted as final qualification. Complete final bundle byte-identical to rebuilt-test bundle for every executable; public launcher and full fsck unchanged; all three experimental retention helper executable hashes byte-identical previous qualified status integration, recorded separately.

## Actual rebuilt 65db... helper verification

- **49/49** native nested existing-parent regular restore transactions and original pinned Go v4 recovery: reciprocal process interruption recovery, native retry, named faults, SIGKILL, directory pins and unsupported path/mode refusals.
- **37/37** focused proof suite: 22 old/current ordinary/fallback/static refusal cases, 15 actual observed final-reanchor mutations before journal creation. Correct neutral HEAD and HEAD~1, multi-ref same/distinct fallback, mixed duplicate, staged/prepared/consumed fallback, corrupt pack/duplicate/ref refusal; raw corrupt pack/index/catalog, hidden pack, introduced loose data, ref target/identity/catalog, HEAD/index/marker and metadata/refs/objects directory rebound. Exact unchanged later external metadata and dirty file. Raw result `results/rebuilt-snapshot-focused.json`.
- **12/12** checkpoint corruption/exact restore tests, baseline and actual rebuilt helper; original two 12-case archived harnesses were byte-identical so combined rerun once. Correct HEAD/ancestor, corrupt pack during journal-publish/retain/complete checkpoints refused with precise uncertainty/preimage semantics, recover after original physical bytes restored; actual default-policy 16MiB original history exact HEAD restore and metadata. Raw `results/rebuilt-checkpoint-results.json`. Test-only libc counts below, not timings.
- **44/44** actual integrated public CLI, **46/46** public guarded checkout and original Go v5 recovery. No source mutation to unchanged commands. 

## Original default-policy 4295-object 16 MiB actual large histories (untimed)

Verified three actual previously independently audited default-policy native five-revision histories. For baseline strict old helper, six exact HEAD/HEAD~1 operations (all three histories). Actual freshly rebuilt integrated 65db... helper separately reran all six same source/revision cases. Also six archive helper operations completed before rebuilding; preliminary records separate, not substituted. For **every final old/new case**: original exact 4295 raw typed object graph at outset, expected target bytes SHA derived independently from deterministic fixture history, exact HEAD or parent SHA restored and mode preserved, unrelated dirty source and untracked file preserved, identical entire immutable metadata/objects/ref/index/HEAD and unrelated worktree bytes/inode/mode/size/mtime/ctime stamps. Existing completed archives unchanged and exactly one new completed archive with exact dirty original retained in before-000000. No active journal. Actual native full fsck afterwards exact “Verified 4295 stored objects and all references” and unchanged bytes/file stamps. Twelve final actual old/new restore results and 12 corresponding fsck checks; no native creation/timing in this suite. Fresh sequential disposable copies deleted after proof; original source fixtures unchanged. `results/original-policy.json` contains six baseline and six **archive** candidate cases; `results/rebuilt-original-policy.json` contains six **freshly rebuilt integrated** candidate cases and complete exact bundle SHA manifest. Distinct reports deliberately preserve helper identities.

Diagnostic wrapped libc events, actual first default-policy original five-revision history HEAD restore, baseline versus rebuilt integrated. Counts measured by existing authorized test-only LD_PRELOAD wrapper, lower bounds (not physical device I/O), while other qualification work may be running. **No wall-latency claim.**

| Wrapped metric | Previous strict | Integrated combined |
|---|---:|---:|
| Pack bytes | 2,288,077,685 | 1,361,379,667 |
| Pack preads | 1,103,266 | 657,634 |
| Pack opens | 426,962 | 229,940 |
| fsync calls | 20 | 20 |

40.5% fewer wrapped pack bytes; independent fsync count unchanged. No release timing performed. Previous opt-in 437-object same-root and snapshot timing archive is **not** a new matched current/default-policy timing, and codegen digest differs. Do not multiply independent speedups or relabel those old measurements as newly adopted current binary performance. Fresh approved timing can be scheduled separately.

## Reproducible artifacts

Exact two-file patch and staged tree, source preimage/final SHA manifests, installed and experimental executable SHA manifests, normalized full CI log with raw SHA separately, portable test outputs and independent large-history verification harness. `verify_original_restore.py` requires baseline/new public bundles and verified native16M benchmark directory, default runs both variants, --candidate-only supports requalification of new binary separately. Existing frozen archived check_snapshot.py, session_pause.c/.so and check_recovery_and_counts.py were reused, actual binary provenance documented. All source and output files without private paths; raw cache, executable binaries and temporary test copies not public artifacts. No new timings, upstream push or user repository modifications.
