# Shared Blood workspace

Pin Blood 0.0.26 / Clang 19 on Linux. From this directory:

```sh
blood check pv2 pv2_cli pebble_repo pebble_durability pebble_packwriter pebble_refwriter pebble_ingest pebble_stageplan pebble_packappend
blood test pv2 pebble_repo pebble_durability pebble_packwriter pebble_refwriter pebble_ingest pebble_stageplan pebble_packappend --engine native
blood lint pv2 pv2_cli pebble_repo pebble_durability pebble_packwriter pebble_refwriter pebble_ingest pebble_stageplan pebble_packappend
(cd format-cli && blood build --release -o ../format/pv2-codec)
(cd repo-foundation && blood build --release -o pebble-repo)
(cd durability && blood build --release pebble.durability.main -o pebble-durability)
(cd pack-writer && blood build --release pebble.packwriter.main -o pebble-packwriter)
(cd ref-writer && blood build --release pebble.refwriter.main -o pebble-refwriter)
(cd ingest && blood build --release -o pebble-ingest-plan)
(cd staging && blood build --release -o pebble-stageplan)
(cd pack-append && blood build --release pebble.packappend.main -o pebble-packappend)
python3 format/check_goldens.py format/pv2-codec
python3 repo-foundation/test_integration.py --blood repo-foundation/pebble-repo
python3 durability/test_integration.py --blood durability/pebble-durability --init repo-foundation/pebble-repo
# With original Go CLI available:
# (cd pack-writer && python3 test_integration.py --blood ./pebble-packwriter --go /path/to/pebble --reader ../format/pv2-codec)
# (cd ref-writer && python3 test_integration.py --blood ./pebble-refwriter --go /path/to/pebble --reader ../format/pv2-codec)
# python3 ingest/check_ingest.py --go-pebble /path/to/pebble
# python3 staging/check_staging.py --go-pebble /path/to/pebble
# (cd pack-append && python3 test_integration.py --blood ./pebble-packappend --go /path/to/pebble --reader ../format/pv2-codec --first ../pack-writer/pebble-packwriter)
```

The common workspace separates the pv2 library from its executable entry (format-cli) because Blood does not permit a dependency package to grant the machine-wide Host service. The experiment tools are standalone roots. The verified read-only refs/HEAD/revision reader passed 114 integration checks on Go-created loose and packed fixtures. Guarded ref CAS supports loose objects only. The ingestion and stage planners return selected-leaf canonical IDs and prospective index bytes, but never write objects or index. Pack append is bounded to raw packs without loose copies and recovers interrupted pack/catalog publication. 28/28 native test definitions and zero lint findings passed after integration; all eight roots have built successfully. The new integrated executables passed 37 stage planner and 35 pack append scenarios. Previous integrated executables passed 164 codec fixtures, 37 repo initialization scenarios, 42 durability scenarios, 39 first-pack scenarios, 28 ref-writer scenarios and 21 ingestion checks. See module documentation for further tests and limitations. Do not use these partial utilities on valuable or untrusted repositories.
