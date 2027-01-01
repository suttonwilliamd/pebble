#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r";t="$r/../pebble-toolchain-dec30"
for i in $(seq 1 240);do
 if grep -q '  .*bounded-phase-bundle/pebble-native-commit$' bounded-phase-build.log;then break;fi
 sleep 5
done
grep -q '  .*bounded-phase-bundle/pebble-native-commit$' bounded-phase-build.log
python many_flat_bounded_phase.py --approved-timing --count 1000 --layout flat --pairs 1 --base "$r/dir-batch-bounded-bundle/pebble-blood" --candidate "$r/bounded-phase-bundle/pebble-blood" --audit-dir "$t/add-audit" --go-reader "$t/go-verified-reader" --report bounded-phase-first1000.json --trace-dir bounded-phase-first1000 > bounded-phase-first1000.log 2>&1
for mode in single all;do
 python many_existing_bounded_phase.py --approved-timing --count 1000 --layout flat --edit-mode "$mode" --pairs 1 --base "$r/dir-batch-bounded-bundle/pebble-blood" --candidate "$r/bounded-phase-bundle/pebble-blood" --audit-dir "$t/add-audit" --go-reader "$t/go-verified-reader" --report "bounded-phase-existing-$mode.json" --trace-dir "bounded-phase-existing-$mode" > "bounded-phase-existing-$mode.log" 2>&1
done
