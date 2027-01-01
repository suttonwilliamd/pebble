#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r";t="$r/../pebble-toolchain-dec30"
# Wait for scoped capture candidate's full first timing cycle.
for i in $(seq 1 240);do
 if grep -q '^PASS 27 ' capture-parent-scoped-existing-all.log 2>/dev/null;then break;fi
 sleep 5
done
grep -q '^PASS 27 ' capture-parent-scoped-existing-all.log
./build-expansion-index.sh > expansion-index-build.log 2>&1
python expansion_index_hostile_gate.py > expansion-index-hostile-gate.log 2>&1
for count in 128 1000;do
 taskset -c 2 python many_expansion_dogfood_race.py --approved-timing --count 1000 --layout flat --new-count "$count" --pairs 6 --base "$r/dir-batch-bounded-bundle/pebble-blood" --candidate "$r/expansion-index-bundle/pebble-blood" --audit-dir "$t/add-audit" --go-reader "$t/go-verified-reader" --report "expansion-index-$count.json" > "expansion-index-$count.log" 2>&1
done
