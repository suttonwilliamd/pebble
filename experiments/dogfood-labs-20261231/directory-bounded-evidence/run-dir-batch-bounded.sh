#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r";t="$r/../pebble-toolchain-dec30"
for i in $(seq 1 180);do
 if grep -q '^PASS 18 ' dir-batch-confirm-flat.log && grep -q '^PASS 18 ' dir-batch-confirm-nested.log && grep -q '^PASS 18 ' dir-batch-confirm-flat1000.log 2>/dev/null;then break;fi
 sleep 5
done
for c in flat nested flat1000;do grep -q '^PASS 18 ' "dir-batch-confirm-$c.log";done
./build-dir-batch-bounded.sh > dir-batch-bounded-build.log 2>&1
python dir_bounded_hostile_gate.py > dir-batch-bounded-hostile-gate.log 2>&1
./qualify-dir-batch-bounded.sh > dir-batch-bounded-full-qualification.log 2>&1
for v in flat nested;do
 python many_flat_dogfood_race.py --approved-timing --count 512 --layout "$v" --pairs 6 --base "$r/rock-exact-lab-bundle/pebble-blood" --candidate "$r/dir-batch-bounded-bundle/pebble-blood" --audit-dir "$t/add-audit" --go-reader "$t/go-verified-reader" --report "dir-batch-bounded-$v.json" > "dir-batch-bounded-$v.log" 2>&1
done
python many_flat_dogfood_race.py --approved-timing --count 1000 --layout flat --pairs 6 --base "$r/rock-exact-lab-bundle/pebble-blood" --candidate "$r/dir-batch-bounded-bundle/pebble-blood" --audit-dir "$t/add-audit" --go-reader "$t/go-verified-reader" --report dir-batch-bounded-flat1000.json > dir-batch-bounded-flat1000.log 2>&1
