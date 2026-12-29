# Native Blood status: reuse facts within the existing first verified checkpoint

The qualified native source baseline is code-equivalent to 2d8f18d5 (exact integrated Git tree `1c0b272d07d89941d212b77f6379d29def0a701c`), with the opt-in large ROCK policy patch applied to the isolated source. The latter does not change the inspection helper's dependency closure. No upstream publish or actual user repository changes. Three production files only, `status-session.patch` (paths relative to blood-port/). Original and final source SHA256 manifests included. Built actual native Blood 0.0.26 / Clang19 release inspection helper using the supported dependency-reduced workspace; only `pebble-inspect` differs in the public bundle. Old helper SHA256 `2ce621c9a611fbbcfb823313b77bdea25821b2db1fc7198079c00641e8552545`, new `0d7f8221c30869c1ab7f86226cb4cb832e5bd9d9265d72eb1a26b49188a2bdc1`.

## Bottleneck, actual matched diagnostics

Wrapped libc calls during actual public clean status on one previously verified 16 MiB five-revision large-policy 437-typed-object native history. Instrumented wall time not compared (possible concurrent compilation; wrapper lower bounds only, not device physical I/O). Both exact same output and working bytes.

| Wrapped event | Old | Candidate |
|---|---:|---:|
| Pack data pread bytes | 1,460,675,187 | 272,802,178 |
| Pack data preads | 103,304 | 11,504 |
| Pack data opens | 3,844 | 3,096 |
| Pack index opens | 720 | 40 |
| Pack catalog opens | 72 | 4 |
| Working regular-file bytes read | 16,812,661 | 16,812,661 |

Baseline repeatedly opened and scanned all physical packs for the HEAD commit/tree and each distinct staged file manifest after first staging inspection. Candidate reduces wrapped pack data bytes 81.3%, calls 88.9%, catalog scans 94.4%; exact raw worktree hashing unchanged. Raw profile counts and interposer source archived.

## Safety and scope

Extend the existing pack-only staging inspection's status-only output with verified HEAD tree entries and stage-manifest logical length/checksum facts. Load facts from the already verified union graph; the graph's own typed and raw reconstructed manifest SHA checks and duplicate physical-copy checks are unchanged. For the same HEAD and stage tree copy exact already parsed paths; distinct HEAD tree is loaded from the same strict descriptor-bound pack proof and separately checked with the identical portable-path/alias/prefix rules. Extract facts before the existing final complete pack scan, exact marker/index/HEAD/ref and raw namespace/stamps/rebinding checks. No new cache file, no previous invocation's facts, no mtime-only working-file trust. Working file scan, byte hashing, stat stability, ignore handling, exact stage/HEAD comparisons, output ordering, modes, filters and worktree guard unchanged. The second complete independent `staging.inspect` after the worktree scan remains intact, including raw physical and closure checks and exact snapshot equality. The regular staging API still uses the original non-status entry point behavior; follows same proof and returns no additional facts. Loose and mixed stores retain the original strict fallback. Bounded graph, path, platform and cooperative locking constraints remain; no claim an adversarial mutable filesystem has an atomic snapshot. No mutation or new status policy.

## Qualification

- Actual full workspace Blood check; selected native format/staging/inspection definitions 28/28, zero skipped/refused/failed; workspace lint only the existing unrelated reconcile Entry copy-size advice.
- Existing native inspection suite 51/51, including original pinned Go behavioral output parity, malformed packed store, links, executable modes, ignored/untracked paths, directory transitions, locked guard, loose fallback and exact literal show.
- New independent actual public command tests 23/23: 9 parity states × 3 filters × baseline/candidate/original Go, including same manifest reused by multiple paths, neutral/unborn/staged distinct trees, prepared pending/consumed, same-size/same-mtime changed bytes, mode/untracked, mixed duplicate fallback. Six static corrupt/unsafe refusals in both executables. Eight deterministic externally observed race injections at first proof anchor or subsequent working-file open (pack/index/ref/guard/journal/working bytes changed). Both baseline and candidate reject with no stdout; exact later external changes preserved. No production fault hooks; test-only LD_PRELOAD pause shim. Native status read-only checks taken before original Go controls, which may refresh their own metadata.
- Existing separate historical capture regression 34/34 and both observed capture races unchanged. Capture is not a live status shortcut; this patch does not alter historical capture logic.
- Entire matched timed native histories unchanged after each status: exact file digests/modes and all existing file/dir inode/size/mtime/ctime stamps. All 66 logical selected file images match every variant before/after, fresh disposable clones only. All six dirty cohorts verify exactly two intended changes. Complete physical source histories already independently verified; no new fsck timings.

## Approved exclusive timing: 16 MiB, 437 records, five revisions

24 successful serialized randomized interleaved status operations, three samples for each variant × clean/dirty; fresh disposable copies of actual previously verified native synthetic pack histories (physical file-tree digest equal between Blood variants), corresponding verified Go loose histories and equivalent logical Git histories. Clean baseline; dirty exactly synthetic sixth 4096-byte asset XOR and one source-line append. Public native command, fresh process, filesystem warm, no forced eviction/pinning. Setup and verification excluded. Go source 23f47b5f6d09a8f87269a2e0e76fe79ccc5b32a0, exact Go executable hash 436fe2bc2593242fcc23900170c9e8acbc86dee25ba534a3b90ef181e0b8d0bb; Git 2.56.1 exact hash in report. Go and Git own differing storage/status semantics; not claims of identical physical verification rules across implementations.

| Complete status | Old Blood | New Blood | Go loose control | Git porcelain control |
|---|---:|---:|---:|---:|
| Clean median | 1.626131 s | 0.378651 s | 0.187567 s | 0.052619 s |
| Dirty median | 1.448493 s | 0.365460 s | 0.203928 s | 0.052928 s |

Clean native 4.29× faster / 76.7% less wall time. Dirty native 3.96× faster / 74.8% less wall time. New dirty samples 0.363594, 0.365460 and 0.704979 s: retain entire spread, no rejection or censoring. New still trails Go loose and Git logical controls. Large policy is opt-in; this cohort does not claim default original 4295-object timings. All outputs exact expected; Git clean empty porcelain, dirty exact two paths; both Blood and Go identical human output. No measured failures, excluded samples, or peak memory claim.

## Reproduction

Apply the archived patch from blood-port/ against exact verified code tree, and the separate qualified large-policy patch if preparing the matching fixture; existing histories may instead be reused without re-creating them. Activate pinned toolchain, run `blood check --offline`, `blood test pv2 pebble_stageplan pebble_inspection --engine native --offline`, and `blood lint` in existing workspace. Derive native executable-only closure with `python3 ci/check-layout.py --root . --closure inspection`; copy each named member's .blood files into temporary workspace and create Workspace membership accordingly. From its inspection/ directory run `blood build --release --offline pebble.inspection.main -o /path/to/candidate-bundle/pebble-inspect`. The matching public baseline bundle is otherwise copied unchanged. Do not build inspection directly as an executable in full dependency workspace because it intentionally serves library consumers.

Compile test pause shim with `cc -shared -fPIC -O2 status_pause.c -ldl -o status_pause.so`; invoke `test_status_session.py --baseline /path/to/old/pebble-blood --candidate /path/to/new/pebble-blood --go /path/to/original-go --preload /path/to/status_pause.so --report direct-results.json`. Existing inspection test_integration.py uses candidate inspector and the proven native component fixture helpers plus original Go. Historical capture tests from the separate qualified native capture archive use the candidate inspector with original Go and Go capture oracle. Compile `io_profile.c` with same standard shared-object flags; set LD_PRELOAD to interposer and PEBBLE_IO_PROFILE to output path, run each matching public command `pebble-blood status fixture-repo`. Profile code is diagnostic only, not production.

`paired_status.py --baseline-bundle /path/to/old --candidate-bundle /path/to/new --go /path/to/adopted-go --git /path/to/git --benchmark /path/to/qualified-native-16m-benchmark --policy-fixture /path/to/verified-large-policy-paired-fixtures --out /path/to/new-disposable-output --patch status-session.patch --approved-timing`. Existing qualified sources include seed, fixture.py and verify_raw_history.py; exact source fixture report SHA in output. Only run under an exclusive approved measurement window against synthetic fixtures. Generated verified clones are deleted only after successful proof, originals untouched. Raw `paired-437/report.json` contains all samples and exact artifact digests, no private path references.
