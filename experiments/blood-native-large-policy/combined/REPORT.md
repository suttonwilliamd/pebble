# Matched native large-file writer policy experiment: same staging-session source

Independent isolated **opt-in** writer policy candidate on exact staging-session native source 5a1ecb5797f3b996aab6f6788a6b4bb9f5e7bb74, tree aa6bf77ec5e880b368a6968db3a14380b70cacd4. Both complete public helper bundles rebuilt from that same checkout with pinned Blood 0.0.26/Clang19 release toolchain and official workspace/dependency-closure build recipes. Source manifests show all 96 Blood files identical except the separately qualified four-file patch (policy selection, both ingest/recapture callers, threshold test). All 10 other public helper binaries byte-identical SHA; only native-add binary differs despite full rebuilds. Additional relevant entry roots built. No production switch or source branch changes.

Baseline uses original ROCK 512–8192/window48 for working regular files. Candidate selects exact previously qualified Go asset policy at size >=1MiB (inclusive) min64KiB/max256KiB/window48; smaller regular files and links retain original policy. Both use same canonical boundary/hash/checksum, pack graph, locks, intent/recapture, durable publication and strict restore semantics. V2 records store resulting chunk IDs, not writer-policy flag. New large manifest/tree IDs change, old history remains untouched. Policy explicit by candidate build; separate old binary needed for unfinished old-policy intents. Cross-policy unfinished prepublication resume rejects exact mismatch before pack change; no silent automatic fallback or old-ID rewrite. An unchanged old-policy large file re-added under this policy may create different canonical manifest representation, just as Go experiment. Existing exact installed-state reaffirmation unchanged.

## Measurements (actual fresh paired same host, n=3 each)

One random 16MiB binary + 64 generated source files + identical selected .pebbleignore (66 tracked files), 4 localized 4KiB edits and source line appends, 5 revisions, same deterministic seed20261228 and initial asset SHA. Three randomized interleaved fresh trials each old/new native, five-patch Go (exact same qualified optimized Go binary as prior) and Git 2.56.1, using existing actual public command benchmark workflow. Process startup, intent directory creation inside required add/commit timers and all actual publication included. No prepublished candidate setup, no parallel timing workloads, no page-cache eviction, no instrumentation. Each phase passed explicit semantic gates and exact restored asset bytes. Report native head-closure verification separately from actual Go/Git full fsck because native public full fsck is not implemented.

| Median seconds | Old native policy | New opt-in native | Go control | Git control |
|---|---:|---:|---:|---:|
| Init | .012363 | .017340 | .025240 | .007407 |
| Initial add | 1.297197 | 1.350967 | 1.143224 | .512002 |
| Initial commit | 1.809267 | 1.120172 | .176039 | .052308 |
| Initial add + commit | 3.035032 | 2.484719 | 1.311901 | .575494 |
| Repeated add | 4.788990 | 3.304505 | .530092 | .519154 |
| Repeated commit | 4.353903 | 2.643700 | .658488 | .051667 |
| Repeated add + commit | 9.077887 | 5.899540 | 1.209856 | .574765 |
| Dirty status | 1.489070 | 1.281173 | .129274 | .051686 |
| Clean status | 1.841304 | 1.325402 | .190256 | .012950 |
| Restore | 6.433580 | 4.194439 | 3.495493 | .080070 |
| Native HEAD graph only | .276641 | .164541 | — | — |
| Full fsck | — | — | .645421 | .338573 |

Medians of independent component samples need not sum to combined medians; repeated n=12 within 3 histories, not 12 independent trials. Initial add is 4.1% **slower** by median, initial full commit 38.1% lower, initial combined 18.1% lower (ranges old2.865–3.289 vs candidate2.457–2.493). Repeated combined 35.0% lower (old5.958–12.506 vs new4.204–8.333 across differently sized history revisions); repeated add 31.0% lower, commit39.3% lower. Dirty status 14.0%, clean28.0%, restore34.8%, HEAD graph40.5% lower. Per-revision add+commit medians old→new: initial 3.035→2.485; rev1 5.963→4.314, rev2 8.389→5.532, rev3 9.766→6.892, rev4 12.482→7.392. Combined improves on every revision median; some component timings overlap. Git remains faster on every comparable headline operation here. The candidate is not a language-only comparison: this changes new object chunk policy, intentionally matching Go's existing experimental policy. Native HEAD graph is not a full fsck and no cross-tool speed claim between those two rows.

## Storage and verified data

Median before-restore metadata, actual apparent and allocated bytes; external intent data intentionally retained by current native workflow, not hidden. No retired worktree archive at measurement point.

| Storage | Old native | New native | Go control | Git loose |
|---|---:|---:|---:|---:|
| Repository apparent bytes | 17,754,929 | 17,495,135 | 17,446,375 | 83,966,918 |
| Repository allocated bytes | 17,862,656 | 17,588,224 | 18,849,792 | 84,774,912 |
| Repository files | 29 | 27 | 443 | 117 |
| External intents apparent | 85,902,799 | 84,073,984 | 0 | 0 |
| External intents allocated | 85,979,136 | 84,152,320 | 0 | 0 |
| External intent files | 10 | 10 | 0 | 0 |
| Raw pack bytes | 17,504,444 | 17,468,522 | — | — |
| Adjacent index bytes | 249,946 | 26,106 | — | — |
| Physical packs | 11 | 10 | — | — |
| Distinct canonical typed records | 4295 | 437 | 437 | not comparable |

89.8% fewer distinct objects, same exact historical content bytes. Raw pack bytes only 0.21% smaller (incompressible fixture and immutable content chunks already deduplicated), indexes ~89.6% smaller, repository apparent ~1.46% smaller. External retained intents only 2.13% smaller: full selected asset is still captured in every add intent, even when most object bytes reused. Git loose storage is not packed Git; previous packed-Git comparison separate. Do not claim universal storage advantage. Native total retained repo+external intent bytes ~103.7MB old /101.6MB new; separate from normal Go/Git repository size. User should not mistake smaller packed metadata for total disk usage.

## Correctness
All 12 timed trials completed all phases, native restore exact, Go/Git full fsck exit success. Untimed independent verification after timed window: six native raw pack+derived-index+catalog/typed SHA/complete graph traversals, each 330 historical file byte hashes (66×5) =1,980 checks, entirely reachable 4295 or437 records, exact final working bytes and neutral index, native acknowledged commit IDs matched. New-policy 432 noncommit typed payloads byte-identical in each native candidate to all fresh Go controls; Go changed asset/source 10 historical reads per trial + all66 final file hashes; Git same changed reads plus all330 via actual historical Git archive per trial + all66 final file hashes. Distinct commit timestamps/provenance mean Go noncommit-only canonical equality is correct comparison. Original stock Go actual mixed small history read/fsck verified previously (see qualification report); no claim stock Go full reading all large raw-packed histories in this paired run. Existing raw verifier checks every object/pack/closure of this fixture, not general fsck. Exact combined candidate threshold/mixed policy/staging/old-reader qualification repeated on these 5a1ecb builds; both full public bundles 44/44 public integration tests.

## Next optimization (proposal, not measured)
Largest retained external artifact now dominates total storage; each explicit selection still recaptures full file, full raw SHA and full transport record bytes. An intent-retention/receipt workflow may reduce retained storage but not ingestion work. To avoid transporting canonical objects already durably present, a separately versioned batch/intent schema could separate verified existing dependencies from new records, while still computing exact ordered manifest and raw digest, binding *all* expected typed IDs/wires and validating every physical existing copy/namespace and closure under a fresh guarded checkpoint. Missing or corrupt supposed existing data must refuse or explicit recapture/publish; never trust cached object IDs/metadata. Old and new intent versions/mixed policy resume require explicit capability and validation. No automatic fallback or dropped fsync. Compare full required durable workflow, not only pack count. Existing current stage-session+policy win is measured but still slower than Git; continue proof/ingest architecture work rather than market premature superiority.

## Reproduce

exact-source checkout 5a1ecb5797f3b996aab6f6788a6b4bb9f5e7bb74; copy blood-port to old/ and new/, apply ../large-policy.patch only in new/blood-port. build_pair.sh reconstructs both exact 11-executable public bundles and explicit related helper roots using existing CI layout modes. Source-hashes.json enumerates all .blood hashes; old/new binary-sha256.txt. For timing use paired_policy.py --out NEW --benchmark /path/to/existing/blood-native-16m-benchmark --known-run /path/to/previous/run-native-16m --go /path/to/exact/five-patch-Go --git /path/to/Git --controls --approved-timing; only with exclusive timing. Then same arguments --verify-existing outside timed slot. It uses exact original benchmark workflow and refuses failed status/restore/verification semantics. Raw paired-16m/report.json local; report-public.json only synthetic temporary absolute-root prefix normalized, all numeric timings/summaries/verification unchanged. Combined candidate threshold/mixed correctness results in qualification/results.json. Archive portable scripts/patch/source manifests/raw public results/tests/docs, not source checkouts, binaries or generated repositories.
