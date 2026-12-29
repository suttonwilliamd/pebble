# Shared Blood workspace

Pin Blood 0.0.26 / Clang 19 on Linux. From this directory:

```sh
blood check --all-errors
blood test pv2 pebble_retentionreceipt pebble_huntgraph pebble_retentioncompact pebble_retirementarchive pebble_retentioninventory pebble_repo pebble_durability pebble_packwriter pebble_refwriter pebble_ingest pebble_stageplan pebble_packappend pebble_packedref pebble_stage_transport pebble_stagewriter pebble_addworkflow pebble_commitintent pebble_commitwriter pebble_inspection pebble_restorepreview pebble_diff_log pebble_singlerestore pebble_nestedrestore pebble_guardedcheckout pebble_commitworkflow pebble_public --engine native
blood lint
(cd format-cli && blood build --release -o ../format/pv2-codec)
(cd repo-foundation && blood build --release -o pebble-repo)
(cd durability && blood build --release pebble.durability.main -o pebble-durability)
(cd pack-writer && blood build --release pebble.packwriter.main -o pebble-packwriter)
(cd ref-writer && blood build --release pebble.refwriter.main -o pebble-refwriter)
(cd ingest && blood build --release -o pebble-ingest-plan)
(cd staging && blood build --release -o pebble-stageplan)
(cd pack-append-cli && blood build --release -o ../pack-append/pebble-packappend)
(cd packed-ref-writer && blood build --release pebble.packedref.main -o pebble-packedref)
(cd stage-transport && blood build --release -o pebble-stage-transport)
(cd stage-writer-cli && blood build --release -o ../stage-writer/pebble-stagewriter)
(cd add-workflow && blood build --release -o pebble-native-add)
(cd commit-intent-cli && blood build --release pebble.commitintentcli.main -o ../commit-intent/pebble-commitintent)
(cd commit-writer && blood build --release pebble.commitwriter.main -o pebble-commitwriter)
(cd inspection && blood build --release -o pebble-inspect)
(cd restore-preview && blood build --release pebble.restorepreview.main -o pebble-restorepreview)
(cd diff-log && blood build --release -o pebble-diff-log)
(cd single-restore && blood build --release pebble.singlerestore.main -o pebble-singlerestore)
(cd nested-restore && blood build --release pebble.nestedrestore.main -o pebble-nestedrestore)
(cd guarded-checkout && blood build --release pebble.guardedcheckout.main -o pebble-guardedcheckout)
(cd commit-workflow && blood build --release -o pebble-native-commit)
(cd public-cli && blood build --release -o pebble-blood)
(cd reconcile-preview && blood build --release -o pebble-reconcile-preview)
(cd planner && blood build --release -o tp01)
(cd retention-receipt-cli && blood build --release pebble.retentionreceiptcli.main -o ../retention-receipt/pebble-retentionreceipt)
(cd hunt-graph && blood build --release pebble.huntgraph.main -o pebble-hunt-graph)
(cd retention-compact-cli && blood build --release pebble.retentioncompactcli.main -o ../retention-compact/pebble-retentioncompact)
(cd retirement-inspect && blood build --release pebble.retirementinspect.main -o pebble-retirement-inspect)
(cd retention-inventory && blood build --release pebble.retentioninventory.main -o pebble-retention-inventory)
python3 format/check_goldens.py format/pv2-codec
python3 repo-foundation/test_integration.py --blood repo-foundation/pebble-repo
python3 durability/test_integration.py --blood durability/pebble-durability --init repo-foundation/pebble-repo
# With original Go CLI available:
# (cd pack-writer && python3 test_integration.py --blood ./pebble-packwriter --go /path/to/pebble --reader ../format/pv2-codec)
# (cd ref-writer && python3 test_integration.py --blood ./pebble-refwriter --go /path/to/pebble --reader ../format/pv2-codec)
# python3 ingest/check_ingest.py --go-pebble /path/to/pebble
# python3 staging/check_staging.py --go-pebble /path/to/pebble
# (cd pack-append && python3 test_integration.py --blood ./pebble-packappend --go /path/to/pebble --reader ../format/pv2-codec --first ../pack-writer/pebble-packwriter)
# (cd packed-ref-writer && python3 test_integration.py --blood ./pebble-packedref --go /path/to/pebble --reader ../format/pv2-codec --first ../pack-writer/pebble-packwriter --append ../pack-append/pebble-packappend)
# python3 stage-transport/check_transport.py --go-pebble /path/to/pebble
# python3 stage-writer/test_integration.py --go-pebble /path/to/pebble
# python3 add-workflow/test_integration.py --go-pebble /path/to/pebble
# See commit-intent/README.md and commit-writer/README.md for independent pinned Go oracle builds and test commands.
# python3 inspection/test_integration.py --go-pebble /path/to/pebble
# (cd restore-preview && python3 test_integration.py --blood ./pebble-restorepreview --go /path/to/pebble --pack ../pack-writer/pebble-packwriter)
# python3 diff-log/test_integration.py --go-pebble /path/to/pebble
# See single-restore/README.md and nested-restore/README.md for pinned Go process-helper and test commands.
```

The common workspace separates the pv2, pack-append, stage-writer and commit-intent libraries from thin executable roots because Blood does not permit a dependency package to grant machine-wide Host or act as a binary root with needs. Paths to executable outputs remain unchanged. All 28 packages check, 58 native test definitions pass, one documented reconciliation preview advisory (80-byte Copy entry, 64-byte threshold), and 24 release roots have built successfully. Native init and selected-leaf add work from a fresh disposable repository, then staged commit works through native intent, raw pack publication and guarded commit with prepared/consumed recovery. Earlier smaller-fixture old Go status/fsck/log/show and commit interoperability passed. 59 add, 18 intent and 41 guarded commit transactions passed after integration and wrapper refactor; earlier qualified tests cover codec, loose/packed read, raw-pack append, stage publishing and refs. These bounded prototypes require explicit selected existing leaves/deletions and native Linux; raw complete packs only, bounded full intent up to 8192 records partitioned into at most two <=4096-record physical packs, one final guarded index and external durable intent. Native read-only status/show (51 cases) and conservative checkout/restore preview plus external reconstruction (36 cases) pass exact Go fixtures. Native read-only diff/log matches 78 Go cases. Guarded root single-leaf restore (43 cases) and nested existing-parent regular-file restore (49 cases) preserve Go v4 journal recovery compatibility; Guarded checkout supports same-tree switches and up to 32 clean root-level regular-file replacements (128 MiB combined original/target bound) with exact Go v5 journal recovery. A native eleven-executable bundle exposes one `pebble-blood` front door and exact-intent native commits; guarded checkout and explicit v5 recovery route through the same public launcher. Directory transitions, broad checkout, nested symlink restore, import/export, unbounded streaming multi-batch and independent power-loss/non-Linux qualification remain outstanding. Do not use this pre-alpha on valuable or untrusted repositories.

Native root and nested restore now use the bounded operation-local materialization session. The isolated candidate passed 17 corruption and direct API cases, 49 nested / 43 root recovery cases, and three paired candidate histories passed original Go fsck. The integrated workspace passes all 58 native definitions; reconciliation preview contributes the documented copy-size advisory. See [qualification](../experiments/blood-restore-benchmark/session-candidate/REPORT.md).

Standalone [reconciliation preview](reconcile-preview/README.md) provides a read-only deterministic typed path-level plan for unique bases. It qualified against eight actual Go/Git fixtures and four refusals, but does not merge, resolve, or publish a branch. Its MR-02a extension creates, inspects and reaffirms an immutable external local receipt; it does not apply a plan or change the source repository. See [MR-02a evidence](../experiments/blood-mr02a/REPORT.md).

The [bounded multi-pack add qualification](multi-add/QUALIFICATION.md) constructs a 16 MiB asset plus 64 sources and ignore config (4252 distinct objects), survives a durable 4096-record interruption and commits/reconstructs all 66 leaves. Exact original Go staged index/status and raw wire parity pass, as does interrupted-prefix old Go fsck and independent complete staged/commit closure. Full legacy fsck and large historical show reached explicit timeouts; no claim those passed. Standalone [offline transfer planner](planner/README.md) is native read-only TP-01: 24 successful native invocations and 14 refusal cases against an independent old-Go oracle; quiescent complete stores and full source verification only, no actual transfer or performance claim.

Native historical [status capture](../experiments/native-status-snapshot/REPORT.md) emits a bounded exact snapshot envelope with raw metadata pins and observed stamps; 38 cross-language cases including packed states, two observed races, and 51 inspection/44 public CLI regressions passed. It does not assert current state after capture; ordinary status is unchanged. The [retention design preview](intent-retention/README.md) is read-only and not an automatic compactor. The [local native CI qualification](ci/README.md) covers all 24 executable roots, explicit reduced dependency workspaces, all 57 native tests in the pinned qualification source and selected independent fixture checks; hosted execution remains separate.

Qualified [operation-local staging checkpoint proof](../experiments/blood-native-16m-benchmark/diagnostic-repeat/PAIRED_REPORT.md) reduces the matched sixth-revision 16 MiB add+commit median 17.104 to 13.900 seconds without changing canonical object/pack/intent bytes (except physical repository binding). All transaction checks retained; no across-checkpoint cache. The combined historical-status capture regression passed 38 capture, 2 observed-race and 51 ordinary inspection cases. The separate earlier five-revision benchmark remains unchanged.

Standalone [retention-receipt](retention-receipt/README.md) seals an already-installed add intent into an advisory immutable receipt and pin, never deleting or compacting data. It is not a GC capability or public add/commit routing. Standalone [hunt-graph](hunt-graph/README.md) exports a verified bounded parent graph for data-only regression-hunt planning, without checkout, runner or public routing. Both are experimental helpers. The canonical CI inventory dynamically checks all workspace members, discovered test definitions and executable roots; use `bash ci/qualify-native.sh` for explicit complete qualification.

Standalone [retention-compact](retention-compact/README.md) explicitly continues a sealed exact installed add intent in disposable owner-private directories, with immutable advisory pins, durable atomic exchange and exact original swap retirement. It is not default routing, repository object GC, required capability, or production compaction. Standalone [retirement-inspect](retirement-inspect/README.md) proves duplicate bytes in a single explicitly named completed nested-restore archive under existing guards; includes explicit immutable receipt publication without removing either image. No active restore changes, deletion, or claim that dirty bytes exist in history. Both roots are included in the dynamic native CI inventory.

Previous status-session source-equivalent integration qualification passed all 70/70 actual native definitions across 32 members, 28 explicit release roots, 27 test-containing packages, codec 164, init 37 and durability 42 disposable fixtures. Advice-only lint findings are existing reconciliation Copy size and retirement inspector local Copy declaration. Focused current integrated experimental compact 50/50 and read-only retired archive inspection 34/34 passed, plus unchanged eleven-helper public CLI 44/44 and checkout 46/46 with pinned Go oracles. Both experimental executables and all existing public helper binaries match previously qualified SHA256s exactly. No default or production retention adoption.

Standalone [retention-inventory](retention-inventory/README.md) inspects explicitly supplied full or compacted intent evidence and computes bounded live and pinned object closure. It is read-only and always blocks deletion under the advisory legacy protocol. No default route, retention-aware GC, required capability activation or automatic deletion is implemented.

Current combined retention qualification: all 71/71 actual native definitions across 33 members, 29 release roots, 28 test-containing packages, codec 164, init 37, durability 42. New native inventory 27/27, explicit retirement publication 38/38, previous archive inspection 34/34, retained receipt 47/47, compact 50/50, public CLI 44/44 and checkout 46/46 passed. The default eleven-helper public bundle is byte-identical to the previous integrated qualification. Lint advice only (existing reconciliation Copy size, retirement local ID unmarked Copy and adjacent token string roles). Explicit large-fixture qualification uses the separately qualified opt-in large-file fixture writer, not a default-policy change. No production or automatic GC authority.

The separate `retirement-archive` shared library and thin inspector CLI
support explicit completed nested restore single-copy retirement after
durable v4 completion. Default behavior remains two-copy; unlike ADD's
repository-dependent compact intent, restore keeps unique dirty preimage
bytes even when they are absent from history. See public-cli/README.md.
