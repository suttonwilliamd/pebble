# Combined native Blood restore/status/commit qualification

Base exact core e6ac1cb29db748900298525b7f43c19961281cc0 (managed-only branch archives do not alter native code). Separate combined disposable source contains nine changed .blood files and no added/deleted .blood files relative to that core. See source-diff-scope.json; no edits by qualification worker. All 140 Blood source SHA256s recorded; default Git SHA1 tree over just those source files (not full repository): fbec92d00ec89781bdb5c25a00a9fc2256b41a8d.

Full unmodified ci/qualify-native.sh completed exit 0 on Blood 0.0.26 / Clang 19 Linux. Only preexisting executable paths explicitly listed by ci/builds.tsv and verified byte-identical to copied baseline binaries were removed before build, no stale output accepted. 37 workspace members, 33 release roots, 87/87 actual native test definitions, lint success (advice only), 164/164 frozen codec vectors, 1,204 independent receipt/proof oracle checks, 37 repo init and 42 durability scenarios. Public native bundle helps/routing installed and executed. Go cross-tool tests in those two official initial/durability scripts are skipped by that script; additional actual Go interop is below. Full output full-native-ci.log. All 33 release binaries' hashes saved; 24 release roots differ from baseline because shared graph/store code links into many helper binaries. Combined public launcher unchanged. No Go source changed.

## Combined default release correctness

All 17 separate executable integration/focused suites exit 0; exact per-suite logs/reports and exits in this directory. All default source/release/package hashes independently rechecked after tests.

| Suite | Qualified |
|---|---:|
| Actual public CLI | 44/44 |
| Prepared commit focus, duplicate packs and physical checkpoint races | 26 |
| Standalone commit intent, frozen Go constructor exact canonical bytes | 18 |
| Guarded commit writer, actual native add and Go recovery | 41 |
| Status cache exact 3-filter Go parity, corruption and race refusal | 27 |
| Existing inspection parity | 51/51 |
| HEAD neutral packed restore, forged canonical target summary, backup/recovery | 54 (27 baseline +27 combined) |
| Exact restore physical checkpoint races | 6 |
| Existing nested native restore and Go v4 journal interoperability | 49 |
| Existing root single-leaf restore and Go v4 interoperability | 43 |
| Standalone staging | 37/37 |
| Public add | 59/59 |
| Existing mixed-symlink staging writer | 54/54 |
| Actual public checkout and pinned Go transaction recovery | 46/46 |
| Stage transport (stock Go exact default chunk policy) | 24/24 |
| Regular-only recapture and retry/fault seam regression | 58/58 |
| Actual full default 16 MiB multipart stage/retry | verified: 66 staged file hashes, exactly 2 frames, native+Go fsck, original exact staged bytes after later worktree edit |

No failure, timeout, infra retry, or modified original fixture. Stock Go oracle transport only SHA d98fbf932b480c5035af8b50dac9aec34d99f974fe192106e84dac2d30af0402; optimized pinned Go for other matched checks SHA 8dad2c503dbc031c2a559fccf2ece840b376b8f8dba0570d23febf4b5c6ad899. All tests disposable; no real repository use.

Matching combined default bundle at ../bundle. Public helper SHA256 manifest default-bundle-sha256sums.txt; all 33 release roots' manifest default-all-release-sha256sums.txt. Actual combined commit ab20b0f6febb4f13d3800809170746a6992221e0a9f76202c60ea4cd6a283aa9 exactly matches isolated measured commit candidate; inspector a57d962d12a54c6c1d6f66fd76efb292f5d3b7c7a9db83306e7e617aaa576ec0 exactly matches isolated measured status candidate. Combined nested d05747158572b79160aa985e48df10f0727beb7e73dedd9c3f988c68d4d8574e differs from isolated measured restore helper f0266d08… due combined linked code. No combined performance claim yet.

## Exact opt-in large chunk policy overlay

Source copied exactly from combined default .blood sources only; original verified policy patch SHA256 fc0ea393095812f281660f0e907d530e47899d6e6feac61490ccc0d933a8c328. All four preimages identical to original e6ac source; patch applies with fuzz=0; all four postimage SHA256s exactly match earlier verified large-policy-sources.sha256. Exactly four overlay files differ from combined default: ingest/main.blood, ingest/rock.blood, ingest/tests.blood, stage-transport/capture.blood. All 140 source files' SHA256 manifest opt-in-blood-source-sha256sums.txt and source-scope tree 076fb4f26f90506c46880ba3f5f33fb863259ef2. No change to original default policy or automatic activation.

Full opt-in source check + targeted uncached native tests 16/16 (ingest, staging, transport, add workflow) pass. Fresh actual release build of opt-in add-workflow from exact overlay source, not prior binary. Public native opt-in bundle at ../large-bundle copies the combined default bundle and replaces only required native-add helper as in previously verified opt-in public workflow. Default native-add SHA 101ea404ccdc637da7c212642a0798789be47633211630b1a57473ed457466a5; freshly built opt-in native-add SHA a2066875a303d9207dd8935a9323188f8e8e2c2308b110ea0a3a6aca5069024f. All other ten helper bytes identical and default bundle unchanged; both source and bundle manifests independently rechecked. Opt-in only (ordinary native uses original ROCK default).

Untimed actual public workflow preflight identical 1 MiB asset + 64 source files + configuration, two revisions in each of exact combined default, combined opt-in and frozen optimized Go. Actual init/add/commit/status/restore/full fsck, native external add/commit intent auditing and independent raw-history reconstruction. 132 historical file SHA checks per variant (396 total). Default 457 typed records, opt-in and Go 220 each; all fsck passed, exact restored bytes. Exact opt-in vs Go 218 noncommit canonical address/payload records digest d932a138d8cfbaba4d48493b6e51b51d2c419c24ae04a526e2f5ae810e884faa. Evidence preflight/result.json, preflight.log. Preflight repo directories are generated disposable fixtures, do not archive them as evidence or use them for live work.

No heavy timed comparison by qualification worker. Both actual release bundles ready for independent matched complete benchmark; separate managed CLI unrelated. No upstream commit, master or Go feature modifications done by this worker.
