# Combined ADD checkpoint proofs and resident restore images qualification

Base: e68c5c9c0ddb0c8fe46ada843c94cb3c474e6364 (Blood primary, no Go/master modifications). Exact source-only copy verified against 140 prior source SHA256s before applying the two isolated patches with zero fuzz. ADD proof patch SHA256 2ea6c70242392ff870048ce288c7f14750cef37bb13e49495e063fc45ac85d12; resident restore patch SHA256 37f7b8164a3b9d0943df30a023c4cdda6b825e8f7ae5c7970539a63dd1153a6b. Only changed files: add-workflow/enable.blood, add-workflow/main.blood, nested-restore/main.blood, stage-transport/main.blood, stage-writer/main.blood, staging/main.blood. All postimages byte-identical to isolated tested candidates. Source-only Git SHA1 tree a2a8eecf5400941dfdfb212266543f4474fedcc1, exact source manifest included. No other experimental improvements incorporated.

Fresh uncached native CI using Blood 0.0.26 (#9278c48e) passed workspace check, lint (advice only), 87/87 native tests, all 33 executable release roots, 164/164 codec checks, 1204/1204 proof checks, 37 init scenarios, 42 durability scenarios and public CLI help. Full log included. All 19 independent integration/focused suites exit 0:

| Suite | Passed |
|---|---:|
| Public CLI |44/44|
| Prepared commit focus and physical checkpoint races |26|
| Standalone commit intent canonical bytes |18|
| Guarded commit writer, real native add + Go recovery |41|
| Status cache exact Go parity, corruption and races |27|
| Inspection |51/51|
| HEAD-neutral packed restore, forged target summary, backup/recovery |54 (27 baseline +27 combined)|
| Existing physical restore checkpoint races |6|
| Nested native restore and Go v4 journal |49|
| Single leaf and Go v4 journal |43|
| Standalone staging |37/37|
| Public add |59/59|
| Mixed symlink stage writer |54/54|
| Public checkout including Go transaction recovery |46/46|
| Stage transport stock default Go chunk policy |24/24|
| Regular-only recapture and retry/fault seams |58/58|
| Actual 16MiB default multipart staging/retry |66 exact file hashes, 2 frames, native+Go full fsck, original staged bytes after later worktree edit|
| New fresh ADD proof checkpoints |5|
| New resident image races, SIGKILL, backup/target/live slot tamper |22 groups|

All regression exits/logs included; no actual test failure, timeout, repair or retry. No production repositories touched. Exact stock Go oracle for stage transport only d98fbf932b480c5035af8b50dac9aec34d99f974fe192106e84dac2d30af0402. Other matched checks frozen optimized Go 8dad2c503dbc031c2a559fccf2ece840b376b8f8dba0570d23febf4b5c6ad899.

Only two public default helper hashes differ from exact e68c combined baseline: native-add 2ff06b75e7df1c261deda94af619ef7933dfd9a898c76f52d92b55804c0fba85 and nestedrestore a279bf287e09900e911faa2ef57969f745f403823430c838473f5047b11e3021; both exactly match isolated measured candidates. Remaining nine unchanged including commit ab20b0f6febb4f13d3800809170746a6992221e0a9f76202c60ea4cd6a283aa9 and inspect a57d962d12a54c6c1d6f66fd76efb292f5d3b7c7a9db83306e7e617aaa576ec0. All 33 releases and 11 installed public helpers SHA manifests included and rechecked after tests.

## Opt-in large chunk policy

Original policy overlay SHA256 fc0ea393095812f281660f0e907d530e47899d6e6feac61490ccc0d933a8c328 applied with zero fuzz to four verified exact unchanged preimages. Postimages exactly match original qualified opt-in overlay. Only four overlay source files changed (ingest/main.blood, ingest/rock.blood, ingest/tests.blood, stage-transport/capture.blood). Source-only Git SHA1 tree 6882fa7d88860eb83c82816c03c72d28117cb0b2; exact all-140 manifest included. Full opt-in typecheck and targeted native tests 16/16; actual fresh opt-in native-add build 762bab4c13fcd5f12fc9a0eafcdef4a7d80dc4e05a811b953224b80838d9dc56 exactly isolated ADD candidate, the sole public helper difference between opt-in and default bundles. No default policy change.

Actual combined cap fallback fixture (>32MiB original+target) matched baseline raw history, restored and retained original bytes, pack/worktree read counts and sync classes; native and Go full fsck passed. Strict hash fallback preserved. cap-fallback.json and log included.

Actual 1MiB +64 source files + configuration two-revision public preflight for combined default, combined opt-in and frozen optimized Go: actual init/add/commit/status/restore/full fsck, native add/commit external intent auditing and independent raw history reconstruction. All 396 historical file hashes passed (132 per variant). Default457 typed records; opt-in and Go220 each; exact restored bytes. Opt-in and Go exact 218 noncommit canonical address/payload records digest d932a138d8cfbaba4d48493b6e51b51d2c419c24ae04a526e2f5ae810e884faa. preflight-result.json and log included. Do not archive generated fixture directories or use for production.

Default and opt-in source and bundle hash manifests all independently rechecked after testing, all pass. Matching public bundles ../bundle and ../large-bundle ready for independent full matched workload timing; no new integrated full-workflow performance claim yet. No heavy timing during qualification, no push or changes to master, original baseline, Go feature code, real repositories or VPS. Parent owns independent matched tests and upstream publication decisions.
