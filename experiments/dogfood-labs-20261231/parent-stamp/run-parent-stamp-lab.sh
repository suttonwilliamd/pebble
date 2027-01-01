#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r";t="$r/../pebble-toolchain-dec30"
for i in $(seq 1 240);do
 if grep -q '  .*parent-stamp-lab-bundle/pv2-codec$' parent-stamp-lab-build.log && grep -q '"width":1440' dashboard-dogfood/verify-670.log;then break;fi
 sleep 5
done
grep -q '  .*parent-stamp-lab-bundle/pv2-codec$' parent-stamp-lab-build.log
grep -q '"width":1440' dashboard-dogfood/verify-670.log
python parent_stamp_hostile_gate.py > parent-stamp-lab-hostile-gate.log 2>&1
python many_flat_dogfood_race.py --approved-timing --count 1000 --layout flat --pairs 6 --base "$r/dir-batch-bounded-bundle/pebble-blood" --candidate "$r/parent-stamp-lab-bundle/pebble-blood" --audit-dir "$t/add-audit" --go-reader "$t/go-verified-reader" --report parent-stamp-lab-flat1000.json > parent-stamp-lab-flat1000.log 2>&1
python many_flat_dogfood_race.py --approved-timing --count 512 --layout nested --pairs 6 --base "$r/dir-batch-bounded-bundle/pebble-blood" --candidate "$r/parent-stamp-lab-bundle/pebble-blood" --audit-dir "$t/add-audit" --go-reader "$t/go-verified-reader" --report parent-stamp-lab-nested.json > parent-stamp-lab-nested.log 2>&1
python many_existing_dogfood_race.py --approved-timing --count 1000 --layout flat --edit-mode all --pairs 6 --base "$r/dir-batch-bounded-bundle/pebble-blood" --candidate "$r/parent-stamp-lab-bundle/pebble-blood" --audit-dir "$t/add-audit" --go-reader "$t/go-verified-reader" --report parent-stamp-lab-existing-all.json > parent-stamp-lab-existing-all.log 2>&1
