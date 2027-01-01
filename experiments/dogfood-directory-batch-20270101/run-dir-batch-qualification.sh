#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r";t="$r/../pebble-toolchain-dec30"
for f in flat nested flat1000;do grep -q '^PASS 18 ' "dir-batch-lab-$f.log";done
python dir_batch_hostile_gate.py > dir-batch-hostile-gate.log 2>&1
./qualify-dir-batch-lab.sh > dir-batch-lab-full-qualification.log 2>&1
for v in flat nested;do
 python many_flat_dogfood_race.py --approved-timing --count 512 --layout "$v" --pairs 6 --base "$r/rock-exact-lab-bundle/pebble-blood" --candidate "$r/dir-batch-lab-bundle/pebble-blood" --audit-dir "$t/add-audit" --go-reader "$t/go-verified-reader" --report "dir-batch-confirm-$v.json" > "dir-batch-confirm-$v.log" 2>&1
done
python many_flat_dogfood_race.py --approved-timing --count 1000 --layout flat --pairs 6 --base "$r/rock-exact-lab-bundle/pebble-blood" --candidate "$r/dir-batch-lab-bundle/pebble-blood" --audit-dir "$t/add-audit" --go-reader "$t/go-verified-reader" --report dir-batch-confirm-flat1000.json > dir-batch-confirm-flat1000.log 2>&1
