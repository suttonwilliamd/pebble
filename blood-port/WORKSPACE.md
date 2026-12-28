# Shared Blood workspace

Pin Blood 0.0.26 / Clang 19 on Linux. From this directory:

```sh
blood check pv2 pv2_cli pebble_repo pebble_durability pebble_packwriter pebble_refwriter pebble_ingest
blood test pv2 pebble_repo pebble_durability pebble_packwriter pebble_refwriter pebble_ingest --engine native
blood lint pv2 pv2_cli pebble_repo pebble_durability pebble_packwriter pebble_refwriter pebble_ingest
(cd format-cli && blood build --release -o ../format/pv2-codec)
(cd repo-foundation && blood build --release -o pebble-repo)
(cd durability && blood build --release pebble.durability.main -o pebble-durability)
(cd pack-writer && blood build --release pebble.packwriter.main -o pebble-packwriter)
(cd ref-writer && blood build --release pebble.refwriter.main -o pebble-refwriter)
(cd ingest && blood build --release -o pebble-ingest-plan)
python3 format/check_goldens.py format/pv2-codec
python3 repo-foundation/test_integration.py --blood repo-foundation/pebble-repo
python3 durability/test_integration.py --blood durability/pebble-durability --init repo-foundation/pebble-repo
# With original Go CLI available:
# (cd pack-writer && python3 test_integration.py --blood ./pebble-packwriter --go /path/to/pebble --reader ../format/pv2-codec)
# (cd ref-writer && python3 test_integration.py --blood ./pebble-refwriter --go /path/to/pebble --reader ../format/pv2-codec)
# python3 ingest/check_ingest.py --go-pebble /path/to/pebble
```

The common workspace separates the pv2 library from its executable entry (format-cli) because Blood does not permit a dependency package to grant the machine-wide Host service. The experiment tools are standalone roots. The pack writer only publishes a first raw batch into a fresh empty store. The verified read-only refs/HEAD/revision reader passed 114 integration checks on Go-created loose and packed fixtures. Guarded ref CAS supports loose objects only; the ingestion planner returns selected-leaf canonical IDs, not a staged index or durable objects. 24/24 native test definitions and zero lint findings passed after integration; all six roots have built successfully. The two new integrated executables passed 28 ref-writer scenarios and 21 Go-oracle ingestion scenarios. Previous integrated executables passed 164 codec fixtures, 37 repo initialization scenarios, 42 durability scenarios and 39 pack-writer scenarios. See individual documentation for further tests and safety limitations. Do not use these partial utilities on valuable or untrusted repositories.
