# Shared Blood workspace

Pin Blood 0.0.26 / Clang 19 on Linux. From this directory:

```sh
blood check pv2 pv2_cli pebble_repo pebble_durability pebble_packwriter pebble_refwriter pebble_ingest pebble_stageplan pebble_packappend pebble_packedref pebble_stage_transport pebble_stagewriter
blood test pv2 pebble_repo pebble_durability pebble_packwriter pebble_refwriter pebble_ingest pebble_stageplan pebble_packappend pebble_packedref pebble_stage_transport pebble_stagewriter --engine native
blood lint pv2 pv2_cli pebble_repo pebble_durability pebble_packwriter pebble_refwriter pebble_ingest pebble_stageplan pebble_packappend pebble_packedref pebble_stage_transport pebble_stagewriter
(cd format-cli && blood build --release -o ../format/pv2-codec)
(cd repo-foundation && blood build --release -o pebble-repo)
(cd durability && blood build --release pebble.durability.main -o pebble-durability)
(cd pack-writer && blood build --release pebble.packwriter.main -o pebble-packwriter)
(cd ref-writer && blood build --release pebble.refwriter.main -o pebble-refwriter)
(cd ingest && blood build --release -o pebble-ingest-plan)
(cd staging && blood build --release -o pebble-stageplan)
(cd pack-append && blood build --release pebble.packappend.main -o pebble-packappend)
(cd packed-ref-writer && blood build --release pebble.packedref.main -o pebble-packedref)
(cd stage-transport && blood build --release -o pebble-stage-transport)
(cd stage-writer && blood build --release -o pebble-stagewriter)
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
```

The common workspace separates the pv2 library from its executable entry (format-cli) because Blood does not permit a dependency package to grant the machine-wide Host service. The experiment tools are standalone roots. The verified read-only refs/HEAD/revision reader passed 114 integration checks on Go-created loose and packed fixtures. Ref CAS has separate verified loose and bounded raw-packed writers. The selected-leaf ingestion and stage planners return canonical IDs and prospective index bytes; stage transport emits canonical batch bytes with exact metadata binding. A guarded stage writer now publishes the exact index in staging-enabled complete raw-pack repositories after prepublication and revalidation; capability enablement and a unified add command remain outstanding. Pack append supports bounded raw packs without loose copies and recovers interrupted pack/catalog publication. 35/35 native test definitions and zero lint findings passed after integration; all eleven roots have built successfully. The new integrated stage writer passed 54 disposable scenarios. Previously integrated executables passed 36 packed-ref and 24 stage-transport scenarios. Previous integrated executables passed 164 codec fixtures, 37 repo initialization scenarios, 42 durability scenarios, 39 first-pack scenarios, 28 ref-writer scenarios, 21 ingestion checks, 37 stage planner checks and 35 pack append scenarios. See module documentation for further tests and limitations. Do not use these partial utilities on valuable or untrusted repositories.
