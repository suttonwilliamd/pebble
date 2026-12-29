# Isolated checkpoint-scoped staging-inspection candidate

Exact baseline source commit f1683f448a642800d12c340a6eb839ec503ac3a8. Candidate patch changes only `staging/main.blood` and adds `format/stage_session.blood`. No upstream branch edits. Direct staging CLI and six affected mutation/transport helper binaries rebuilt with Blood 0.0.26 / Clang19 Linux.

The current verified packed-only session performs one union semantic graph proof per existing staging inspection, including HEAD and exact canonical index tree/base/Next roots. Supplied roots are rebound to canonical index bytes/fingerprint; prepared Next exact tree and parent checks retained. Mixed/loose stores fall back to original strict code; per-object typed digest/header/stamp/duplicate/loose absence checks in packed-only session are unchanged. Reader anchors root/meta/objects/refs, checks journal/legacy lock, captures exact marker/index/head/ref and pack namespace stamps, reopens directories and freshly hashes every full pack after graph/record access, rechecks observed namespace, exact metadata and bindings at end. Three anchored directory snapshots catch name rebound. No proof retained between staging inspection calls; existing add and commit boundaries, metadata CAS, fsync barriers, exact capture/replay, corruption refusal, and mutation timing are untouched. This is not hostile filesystem atomic read or production durability proof.

## Qualification

- Full workspace check passed; 0 lint findings.
- 18/18 native definitions passed (pv2 + staging), including new canonical roots/fingerprint binding test.
- 26/26 direct snapshot parity, corruption, and deterministic observed-change checks. Test-only dynamic interposition pauses after third .pebble directory open (session final path re-anchor), then external fixture mutation; 12 distinct observed changes must fail closed without success stdout. Includes cache/index/catalog, pack bytes, valid branch/index change, same-byte index inode replacement, HEAD name, marker, hidden loose and pack-namespace entry, recovery journal, and metadata directory replacement. Mixed valid duplicate fallback agrees and corrupt duplicate is refused.
- Original pinned Go oracle and existing disposable suites: staging 37/37; stage-writer 54/54; add 59/59; exact commit intent 18 repositories; guarded commit 41 transactions; public CLI 44/44. Actual native mutation paths exercised with candidate helpers and original Go reciprocal recovery. Public bundle uses frozen unrelated helpers and rebuilt candidate add/commit; not a new full bundle qualification. Reports in mutation-gates/ and stage-session-results.json.
- No new speed claim before paired measurement. Source unchanged by builds.

## Build / reproduce focused qualification

Apply stage-session.patch to the exact Blood workspace. Run `blood check --all-errors`, `blood lint pv2 pebble_stageplan` and `blood test pv2 pebble_stageplan --engine native`. Build the stageplan binary using reduced isolated workspace `Workspace { members: ["format","ingest","staging"] }` with identical source bytes (Blood requires the selected staging CLI to be a program root). The transport CLI similarly builds in reduced format/ingest/staging/stage-transport workspace. The five mutation helper roots build from full workspace using regular package entry and output locations from CI build matrix. Original f168 strict stageplan and public bundle used for test fixtures; test shim built with `cc -shared -fPIC -O2 checkpoint_pause.c -ldl -o checkpoint_pause.so`.

```sh
python check_stage_session.py --candidate /path/to/new/pebble-stageplan \
 --strict /path/to/frozen/pebble-stageplan --bundle /path/to/frozen/bundle \
 --pause-so ./checkpoint_pause.so --report ./stage-session-results.json
```

Run existing staging/check_staging.py, stage-writer/test_integration.py, add-workflow/test_integration.py, commit-intent/test_integration.py, commit-writer/test_integration.py and public-cli/test_integration.py with candidate binaries for affected paths and exact pinned original Go binaries/oracles. Use the scripts' help and documented fixture-only arguments. No user repositories; do not install or mutate real data.
