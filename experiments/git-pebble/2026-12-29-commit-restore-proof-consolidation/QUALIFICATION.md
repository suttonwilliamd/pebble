# Combined commit catalog checkpoint + restore cache and single-root preparation qualification

Base exact current published df8c20, default source-scope Git SHA1 tree c5f8d6331adc1d0a6707cf84a4d96b5cc7371fda, opt-in f7993a2794be4ac7f2f416262555293101bc32ea. All 140 source preimages each verified. Three nonoverlapping exact patches applied fuzz=0: commit 8cffbcb91d002821e011665015ba888d444250d69fe6c379af4e55ee5547f25b; restore A 476233f995cea454dc9e5e56c13401471bcbdcfc851336196199a86a055842d9; final restore B 1e3362ee0e10f33370c78c1f1796ecbe6d17672577ccff39c5c66d2bad0daf9d. Only four source files changed relative to df8c20: commit-workflow/main.blood, format/refs.blood, format/restore_session.blood, nested-restore/main.blood. Every postimage byte identical to independent isolated workers. All previous optimizations preserved; opt-in overlay still the same four policy files. Full 140 .blood source trees default **855437ad552da2d7eb92bd5ead3e7250d525b907**, opt-in **3b7e0acd018d21d09165c21c7e862cb338a8e41e**. Exact source manifests included.

## Default native CI and release identity

Fresh actual native CI, Blood0.0.26 (#9278c48e), check/lint (advice only), 87/87 definitions actually executed and passed, all 33 release executable roots freshly built, 164/164 codec, 1204/1204 canonical/proof checks, 37 init, 42 durability, public help. Disk guard: sanctioned official managed compiler-cache prune, first no-op and after default build 369.6MiB freed, no user files or prior evidence removed.

Compared all 33 release hashes to exact previous df8c20; 25 unchanged, 8 changed:
- commit-workflow/pebble-native-commit = 6f5b62858dec18c8121216bc7dd15f088f47e8b9dcdc2c1a1f2533c8372aad68, byte-identical to isolated commit candidate.
- nested-restore/pebble-nestedrestore = 9d4647970900bfee9596ca3a7525914f214d59c741e24ee61dcf5849076e24cf, differs isolated restore e07690da…; isolated restore dependency closure compared byte for byte, sole additional source delta format/refs.blood (f6347d…→416438…), new commit-only helper. Tests and independent full benchmark must use actual integrated binary, not assume isolated timing.
- Shared-format dependency changed binaries: format/pv2-codec, inspection/pebble-inspect, restore-preview/pebble-restorepreview, diff-log/pebble-diff-log, single-restore/pebble-singlerestore, reconcile-preview/pebble-reconcile-preview. No direct source changes in these helpers beyond shared format; exact full source scope check. Do not infer their measured latency from old binary. Specific downstream suites below.
- Public helper manifests show six changed, five byte-identical including launcher, native-add, packed-ref writer, repo initializer and guarded checkout. Actual exact all-release diff in release-diff.json.

## Main regression/compatibility/fault qualification

All prior 20 independent suites exit 0; actual new test cases also exit 0.

| Suite | Passed |
|---|---:|
| Public CLI |44/44|
| Prepared commit focus/physical checkpoints |26|
| Commit intent exact Go |18|
| Commit writer and Go recovery |41|
| Status cache and races |27|
| Inspection |51/51|
| HEAD restore incl forged target and phase faults |54 groups|
| Physical restore pins |6|
| Nested restore and Go v4 journal |49|
| Single restore and Go v4 journal |43|
| Staging |37/37|
| Public add |59/59|
| Stage writer |54/54|
| Public checkout |46/46|
| Stock Go stage transport |24/24|
| Regular recapture |58/58|
| Full default 16MiB multipart |66 exact staged hashes, 2 frames, unchanged retry, Go/native fsck|
| First ADD fresh checkpoint proof |5|
| Resident restore image fault/SIGKILL |22 groups|
| Second ADD no-op capability proof |23 groups|
| New commit semantic ref catalog |8 exact baseline cases incl valid tags/multi-ref, invalid tag binding, collisions/dangling/corrupt duplicate|
| New restore root/duplicate/tag |14 baseline/candidate groups|
| New restore live journal binding |14 groups incl exact-byte ref inode replacement, ref addition, pack index/catalog and index mutation, forged journal hash/mode; safe recovery/refusal|

Restore 17MiB target+17MiB original above strict resident image cap: exact working byte/read/write/sync counts, restored and retained dirty preimage, native/Go fsck. Actual current default 16MiB 5 revision fixture with 4134 unique typed chunks (4096 cache object cap crossed), 4295 typed objects and 330 independent historical file hashes per baseline and integrated variant (660 total), full native+Go fsck and exact retained dirty original/restore; one untimed correctness pair only. Actual 33MiB raw unique chunk payload (34,603,008 bytes, 416 chunks, 34,646,881 pack bytes >32MiB physical proof cap): old current/A-only/integrated all exact fsck 420 objects, restored and dirty retained bytes, unchanged metadata. All worktree read/write/sync counts exact all three. All wrapped syscall category counts/bytes/errors exactly equal A-only vs integrated, strict physical fallback remains unchanged. Fresh recovery independence preserved.

## Additional downstream changed-helper qualification

- Full codec corpus 164/164 already independently executed by default CI; inspector 51/51 and status-focus27; single-restore43 and public actual restore included above.
- Diff/log standalone actual 78/78 native/Go parity and corruption/read-only paths.
- Restore-preview unmodified broad external reconstruction test cannot pass on this executor: protected ancestor .git markers at both writable roots /tmp and /workspace/shared; actual untouched df8c20 baseline and integrated candidate both report output-inside-repository (git=true) and refuse, no output. This is an identical environmental guard refusal, not a source failure. Logs preserve original candidate failure under shared and /tmp and baseline /tmp refusal. No guard bypass, marker changes, alternate production behavior or source edits. Disposable harness adaptation runs **36 exact baseline+candidate same-repository calls**, exact rc/stdout/stderr and no mutation, Go checkout/restore semantic assertions, read-only previews and fail-closed output/unsafe/corrupt paths; explicitly checks six normally-positive external reconstruction calls refuse and leave empty output. Full positive external reconstruction acceptance not retested here; cannot be claimed passed. Actual public working restore independently fully qualified. Harness and parity log retained.
- Reconcile-preview 12 same-repository baseline/candidate exact deterministic output and refusal cases (8 valid semantic scenarios, 4 explicit failures incl corrupt commit) on previously Go/Git-qualified synthetic MR01 fixture copied to disposable directory. This is new binary parity against qualified prior output, not a new direct Go/Git preview differential. Existing actual MR02a loose receipts 83/83 and packed receipts 4/4, canonical56 records and existing Go full fsck verified (source fixture unchanged).

## Fresh opt-in and public preflight

Exact opt-in source check and 16/16 targeted native tests pass; fresh actual opt-in native-add SHA c19fd84b14deb59b505c2cf9f796f8fddb31e533fe2ac1934aba764cd96006bd unchanged from df8c20 and sole difference from combined default bundle. Default native-add 5d9b809a01fa63bff26db1aa92b573d46502f43fce8bbe03567e86c1b67dccdb unchanged. All source, 33 release and both bundle hash manifests independently rechecked after downstream tests.

Actual 1MiB public two-revision preflight (default, opt-in, frozen optimized Go): init/add/commit/status/restore/full fsck, exact native intent auditing and 396 independent historical file hashes (132/variant). Default457, opt-in and Go220 typed records; exact restored bytes and 218 noncommit canonical address/payload digest d932a138d8cfbaba4d48493b6e51b51d2c419c24ae04a526e2f5ae810e884faa. Preflight report preserved, generated fixture directories not evidence to archive.

Bundles ../bundle and ../large-bundle ready for independent complete matched-workflow benchmark. No heavy timing performed by qualification worker (untimed correctness pairs only), no speed claim from this run. No push, master, Go feature, live repository or VPS changes. Disk 858MiB free at completion; no active build or test processes. Parent owns timing slot and upstream publication.
