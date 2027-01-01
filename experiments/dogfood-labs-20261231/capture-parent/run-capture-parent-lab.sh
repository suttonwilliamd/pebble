#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r";t="$r/../pebble-toolchain-dec30"
for i in $(seq 1 240);do
 if grep -q '  .*capture-parent-lab-bundle/pv2-codec$' capture-parent-lab-build.log && grep -q '"width":1440' dashboard-dogfood/verify-679.log;then break;fi
 sleep 5
done
grep -q '  .*capture-parent-lab-bundle/pv2-codec$' capture-parent-lab-build.log
grep -q '"width":1440' dashboard-dogfood/verify-679.log
python capture_parent_hostile_gate.py > capture-parent-lab-hostile-gate.log 2>&1
python many_flat_dogfood_race.py --approved-timing --count 1000 --layout flat --pairs 6 --base "$r/dir-batch-bounded-bundle/pebble-blood" --candidate "$r/capture-parent-lab-bundle/pebble-blood" --audit-dir "$t/add-audit" --go-reader "$t/go-verified-reader" --report capture-parent-lab-flat1000.json > capture-parent-lab-flat1000.log 2>&1
python many_flat_dogfood_race.py --approved-timing --count 512 --layout nested --pairs 6 --base "$r/dir-batch-bounded-bundle/pebble-blood" --candidate "$r/capture-parent-lab-bundle/pebble-blood" --audit-dir "$t/add-audit" --go-reader "$t/go-verified-reader" --report capture-parent-lab-nested.json > capture-parent-lab-nested.log 2>&1
python many_existing_dogfood_race.py --approved-timing --count 1000 --layout flat --edit-mode all --pairs 6 --base "$r/dir-batch-bounded-bundle/pebble-blood" --candidate "$r/capture-parent-lab-bundle/pebble-blood" --audit-dir "$t/add-audit" --go-reader "$t/go-verified-reader" --report capture-parent-lab-existing-all.json > capture-parent-lab-existing-all.log 2>&1
