#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r";t="$r/../pebble-toolchain-dec30"
for i in $(seq 1 240);do
 if grep -q '^PASS 8 ' expansion-baseline-1000.log 2>/dev/null;then break;fi
 sleep 5
done
grep -q '^PASS 8 ' expansion-baseline-1000.log
./build-capture-parent-scoped.sh > capture-parent-scoped-build.log 2>&1
python capture_parent_scoped_hostile_gate.py > capture-parent-scoped-hostile-gate.log 2>&1
for c in flat1000 nested;do
 if [ "$c" = flat1000 ];then count=1000;layout=flat;else count=512;layout=nested;fi
 taskset -c 2 python many_flat_dogfood_race.py --approved-timing --count "$count" --layout "$layout" --pairs 9 --base "$r/dir-batch-bounded-bundle/pebble-blood" --candidate "$r/capture-parent-scoped-bundle/pebble-blood" --audit-dir "$t/add-audit" --go-reader "$t/go-verified-reader" --report "capture-parent-scoped-$c.json" > "capture-parent-scoped-$c.log" 2>&1
done
taskset -c 2 python many_existing_dogfood_race.py --approved-timing --count 1000 --layout flat --edit-mode all --pairs 9 --base "$r/dir-batch-bounded-bundle/pebble-blood" --candidate "$r/capture-parent-scoped-bundle/pebble-blood" --audit-dir "$t/add-audit" --go-reader "$t/go-verified-reader" --report capture-parent-scoped-existing-all.json > capture-parent-scoped-existing-all.log 2>&1
