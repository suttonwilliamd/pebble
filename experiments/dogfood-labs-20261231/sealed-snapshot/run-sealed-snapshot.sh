#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r";t="$r/../pebble-toolchain-dec30"
for i in $(seq 1 240);do
 if grep -q '  .*sealed-snapshot-bundle/pv2-codec$' sealed-snapshot-build.log;then break;fi
 sleep 5
done
grep -q '  .*sealed-snapshot-bundle/pv2-codec$' sealed-snapshot-build.log
python sealed_snapshot_gate.py > sealed-snapshot-gate.log 2>&1
for mode in single all;do
 taskset -c 2 python many_existing_sealed_snapshot.py --approved-timing --count 1000 --layout flat --edit-mode "$mode" --pairs 6 --base "$r/dir-batch-bounded-bundle/pebble-blood" --candidate "$r/sealed-snapshot-bundle/pebble-blood" --audit-dir "$t/add-audit" --go-reader "$t/go-verified-reader" --report "sealed-snapshot-$mode.json" > "sealed-snapshot-$mode.log" 2>&1
done
taskset -c 2 python many_flat_sealed_snapshot.py --approved-timing --count 1000 --layout flat --pairs 6 --base "$r/dir-batch-bounded-bundle/pebble-blood" --candidate "$r/sealed-snapshot-bundle/pebble-blood" --audit-dir "$t/add-audit" --go-reader "$t/go-verified-reader" --report sealed-snapshot-flat1000.json > sealed-snapshot-flat1000.log 2>&1
