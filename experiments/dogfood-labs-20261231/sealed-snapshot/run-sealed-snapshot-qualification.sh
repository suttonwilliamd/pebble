#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r";t="$r/../pebble-toolchain-dec30"
# Strict/default behavior remains the old policy, with the new explicit
# lab command not used anywhere in this full original qualification.
./qualify-sealed-snapshot.sh > sealed-snapshot-full-qualification.log 2>&1
for mode in single all;do
 taskset -c 2 python many_existing_sealed_snapshot.py --approved-timing --count 1000 --layout flat --edit-mode "$mode" --pairs 9 --base "$r/dir-batch-bounded-bundle/pebble-blood" --candidate "$r/sealed-snapshot-bundle/pebble-blood" --audit-dir "$t/add-audit" --go-reader "$t/go-verified-reader" --report "sealed-snapshot-confirm-$mode.json" > "sealed-snapshot-confirm-$mode.log" 2>&1
done
taskset -c 2 python many_flat_sealed_snapshot.py --approved-timing --count 1000 --layout flat --pairs 9 --base "$r/dir-batch-bounded-bundle/pebble-blood" --candidate "$r/sealed-snapshot-bundle/pebble-blood" --audit-dir "$t/add-audit" --go-reader "$t/go-verified-reader" --report sealed-snapshot-confirm-flat1000.json > sealed-snapshot-confirm-flat1000.log 2>&1
for case in first16 edit16 long1;do
 taskset -c 2 python sealed_snapshot_large_race.py --case "$case" --pairs 6 --report "sealed-snapshot-$case.json" > "sealed-snapshot-$case.log" 2>&1
done
