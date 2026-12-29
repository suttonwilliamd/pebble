# Shared Blood workspace

Pin Blood 0.0.26 / Clang 19 on Linux. From this directory:

```sh
blood check --all-errors
blood test pv2 pebble_repo pebble_durability pebble_packwriter pebble_refwriter pebble_ingest pebble_stageplan pebble_packappend pebble_packedref pebble_stage_transport pebble_stagewriter pebble_addworkflow pebble_commitintent pebble_commitwriter pebble_inspection pebble_restorepreview pebble_diff_log pebble_singlerestore pebble_nestedrestore pebble_guardedcheckout pebble_commitworkflow pebble_public --engine native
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

The common workspace separates the pv2, pack-append, stage-writer and commit-intent libraries from thin executable roots because Blood does not permit a dependency package to grant machine-wide Host or act as a binary root with needs. Paths to executable outputs remain unchanged. All 26 packages check, 55 native test definitions pass, zero lint findings, and 22 release roots have built successfully. Native init and selected-leaf add work from a fresh disposable repository, then staged commit works through native intent, raw pack publication and guarded commit with prepared/consumed recovery. Actual old Go status/fsck/log/show and commit interoperability passed. 59 add, 18 intent and 41 guarded commit transactions passed after integration and wrapper refactor; earlier qualified tests cover codec, loose/packed read, raw-pack append, stage publishing and refs. These bounded prototypes require explicit selected existing leaves/deletions and native Linux; raw complete packs only, one bounded batch and external durable intent. Native read-only status/show (51 cases) and conservative checkout/restore preview plus external reconstruction (36 cases) pass exact Go fixtures. Native read-only diff/log matches 78 Go cases. Guarded root single-leaf restore (43 cases) and nested existing-parent regular-file restore (49 cases) preserve Go v4 journal recovery compatibility; Guarded checkout supports same-tree switches and one clean regular-file replacement with exact Go v5 journal recovery. A native eleven-executable bundle exposes one `pebble-blood` front door and exact-intent native commits; guarded checkout and explicit v5 recovery route through the same public launcher. Directory transitions, broad checkout, nested symlink restore, import/export, scalable multi-batch and independent power-loss/non-Linux qualification remain outstanding. Do not use this pre-alpha on valuable or untrusted repositories.

Native root and nested restore now use the bounded operation-local materialization session. The isolated candidate passed 17 corruption and direct API cases, 49 nested / 43 root recovery cases, and three paired candidate histories passed original Go fsck. The integrated workspace still passes all 55 native definitions (zero lint findings). See [qualification](../experiments/blood-restore-benchmark/session-candidate/REPORT.md).
