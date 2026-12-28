# Shared Blood workspace

Pin Blood 0.0.26 / Clang 19 on Linux. From this directory:

```sh
blood check pv2 pv2_cli pebble_repo pebble_durability
blood test pv2 pebble_repo pebble_durability --engine native
blood lint pv2 pv2_cli pebble_repo pebble_durability
(cd format-cli && blood build --release -o ../format/pv2-codec)
(cd repo-foundation && blood build --release -o pebble-repo)
(cd durability && blood build --release pebble.durability.main -o pebble-durability)
python3 format/check_goldens.py format/pv2-codec
python3 repo-foundation/test_integration.py --blood repo-foundation/pebble-repo
python3 durability/test_integration.py --blood durability/pebble-durability --init repo-foundation/pebble-repo
```

The common workspace separates the pv2 library from its executable entry (format-cli) because Blood does not permit a dependency package to grant the machine-wide Host service. Repository and durability tools remain standalone experimental roots. After integration, check, 14/14 native tests, lint and all three release builds succeeded; 164/164 codec fixtures, 37 repo initialization integration scenarios and 42 durability scenarios passed using integrated native binaries. Optional pinned Go cross-tool tests were already exercised before workspace integration; consult the individual module documentation for full pack/graph fixture tests and limitations. Do not use these partial utilities on valuable or untrusted repositories.
