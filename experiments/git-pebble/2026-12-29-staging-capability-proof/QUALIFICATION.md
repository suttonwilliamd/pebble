# Second ADD-only capability checkpoint optimization qualification

Base exact published b4011cc5 (Blood primary), from prior independently qualified source and matching full source manifests. All 140 default and opt-in preimages verified SHA256; apply only the ADD capability resident patch SHA256 5bd4223bb25c619355e7162374ad0390d0f8b0b62e66c6d5a01209b05416cafe, fuzz=0. Changes restricted to add-workflow/enable.blood and add-workflow/physical.blood. Every other source byte, including the six previous integration modifications, preserved. Default source-scope Git SHA1 tree c5f8d6331adc1d0a6707cf84a4d96b5cc7371fda, opt-in f7993a2794be4ac7f2f416262555293101bc32ea; postimages and trees exactly match isolated candidate.

Independent review CODE-REVIEW.md confirms scope, exact byte and semantic root binding, strict boot/empty/unsupported failure paths, unchanged guard and durability boundaries, no-op-only resident proof with explicit no-publication assertion, no retry or error fallback. Earlier direct raw scan rejects malformed outer-valid packed duplicate with record-address rather than old address diagnostic. Both nonzero exit, uncertain=false, no ack and exact unchanged bytes. Not claimed as byte-identical stderr for that case.

## Fresh default release

Full actual native CI script exits zero: Blood 0.0.26 (#9278c48e), workspace check, lint advice only, all 87/87 native definitions executed and passed, all 33 executable roots freshly built from exact source, 164/164 codec, 1204/1204 canonical proofs, 37 initialization and 42 durability scenarios, public CLI help. Only native-add SHA differs from previous b401 release across all 33 executable roots. Default SHA 5d9b809a01fa63bff26db1aa92b573d46502f43fce8bbe03567e86c1b67dccdb matches isolated measured candidate. Ten other public helpers unchanged, including commit and restore.

All 20 independent executable regression suites exit 0:

| Suite | Passed |
|---|---:|
| Public CLI |44/44|
| Prepared commit focus and physical checkpoint races |26|
| Standalone commit intent |18|
| Guarded commit writer, actual native add + Go recovery |41|
| Status cache exact Go parity, corruption and races |27|
| Inspection |51/51|
| HEAD-neutral packed restore, forged target summary, backup/recovery |54 (27 baseline +27 candidate)|
| Existing physical restore checkpoint races |6|
| Nested native restore and Go v4 journal |49|
| Single leaf and Go v4 journal |43|
| Standalone staging |37/37|
| Public add |59/59|
| Mixed symlink stage writer |54/54|
| Public checkout including Go recovery |46/46|
| Stage transport stock default Go chunk policy |24/24|
| Regular-only recapture and retry/fault seams |58/58|
| Actual default 16MiB multipart staging/retry |66 exact file hashes, 2 frames, native+Go full fsck, original staged bytes retained|
| Prior ADD checkpoint proof focus |5|
| Prior resident restore races |22 groups|
| Second ADD no-op capability resident proof |23 groups including 7 read-only no-ops, 6 malformed/unsupported refusals, 9 paused external changes and injected sync failure|

Focused capability validation executes actual baseline b401 and candidate ADD helpers: neutral/multiple refs, distinct staged tree, consumed/prepared states, no-pack bootstrap, packed unborn/staged, annotated tag binding; refuses missing/dangling alternate ref, wrong tag name, case/prefix collision, outer-valid corrupt duplicate, mixed store. Pause-after-packs-sync injections for raw pack/index/catalog/namespace changes, same-byte different inode, ref addition/removal, index change, worktree guard removal, then verifies exact externally modified repo and no acknowledgement. Injected sync failure also refuses before any ack. All 23 groups pass. Existing regressions use exact e68c or b401 comparison as applicable. Frozen optimized Go SHA 8dad2c503dbc031c2a559fccf2ece840b376b8f8dba0570d23febf4b5c6ad899; stock transport oracle d98fbf932b480c5035af8b50dac9aec34d99f974fe192106e84dac2d30af0402.

## Fresh opt-in policy and exact preflight

Opt-in source independently derived by exact prior opt-in preimages then identical isolated second ADD patch; only four original large-policy overlay source differences relative to default unchanged. Full opt-in source check passes, 16/16 targeted native tests passed, refreshed actual opt-in native-add c19fd84b14deb59b505c2cf9f796f8fddb31e533fe2ac1934aba764cd96006bd matches isolated candidate. Sole public helper delta from matching default release. No default policy change.

Actual combined >32MiB strict restore fallback rerun against previous exact e68c large release, restored and retained bytes, all read counts, sync counts and full Go/native fsck passed. No restore change in second ADD-only candidate.

Actual public 1MiB +64 source files +configuration two-revision preflight (default, opt-in, Go) verified actual init/add/commit/status/restore/full fsck, external native intent audit and independent raw history reconstruction all 396 historical file hashes (132 per variant). Default 457 objects; opt-in and Go 220 each; exact 218 noncommit canonical address/payload records digest d932a138d8cfbaba4d48493b6e51b51d2c419c24ae04a526e2f5ae810e884faa. All source and release manifests rechecked after tests. No test failure, retry, timeout or source correction during qualification. Exact bundle and large-bundle paths one parent directory up. Logs and preflight-result.json included; do not archive generated fixture directories.

Qualification complete, no heavy timing by qualification worker; parent owns next independent matched large workflow measurement and upstream publication. No push, real repository, VPS, master or Go feature modification. Disk 746MiB free at completion; all test/build processes ended.
