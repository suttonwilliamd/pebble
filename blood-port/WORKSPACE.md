# Shared Blood workspace

Pin Blood 0.0.26 / Clang 19 on Linux. From this directory:

```sh
blood check pv2 pv2_cli pebble_repo pebble_durability pebble_packwriter
blood test pv2 pebble_repo pebble_durability pebble_packwriter --engine native
blood lint pv2 pv2_cli pebble_repo pebble_durability pebble_packwriter
(cd format-cli && blood build --release -o ../format/pv2-codec)
(cd repo-foundation && blood build --release -o pebble-repo)
(cd durability && blood build --release pebble.durability.main -o pebble-durability)
(cd pack-writer && blood build --release pebble.packwriter.main -o pebble-packwriter)
python3 format/check_goldens.py format/pv2-codec
python3 repo-foundation/test_integration.py --blood repo-foundation/pebble-repo
python3 durability/test_integration.py --blood durability/pebble-durability --init repo-foundation/pebble-repo
# With original Go CLI available:
# (cd pack-writer && python3 test_integration.py --blood ./pebble-packwriter --go /path/to/pebble --reader ../format/pv2-codec)
```

The common workspace separates the pv2 library from its executable entry (format-cli) because Blood does not permit a dependency package to grant the machine-wide Host service. Repository, durability, and pack-writer tools remain standalone experimental roots. The pack writer only publishes a first raw batch into a fresh empty store. The read-only refs/HEAD/revision reader passed 114 integration checks on Go-created loose and packed fixtures; ref publication and multi-pack recovery remain outstanding. After integration, check, 19/19 native tests, lint and all four release builds succeeded; 164/164 codec fixtures, 37 repo initialization integration scenarios and 42 durability scenarios and 39 pack-writer scenarios passed using integrated native binaries. Optional pinned Go cross-tool tests were already exercised before workspace integration; consult the individual module documentation for full pack/graph fixture tests and limitations. Do not use these partial utilities on valuable or untrusted repositories.
