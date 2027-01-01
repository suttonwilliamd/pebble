#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r";t="$r/../pebble-toolchain-dec30"
./qualify-expansion-index.sh > expansion-index-full-qualification.log 2>&1
# Independent confirmation and ordinary existing edit regression gate,
# same CPU2 affinity across all lanes, no other heavy work during timing.
for count in 128 1000;do
 taskset -c 2 python many_expansion_dogfood_race.py --approved-timing --count 1000 --layout flat --new-count "$count" --pairs 9 --base "$r/dir-batch-bounded-bundle/pebble-blood" --candidate "$r/expansion-index-bundle/pebble-blood" --audit-dir "$t/add-audit" --go-reader "$t/go-verified-reader" --report "expansion-confirm-$count.json" > "expansion-confirm-$count.log" 2>&1
done
for mode in single all;do
 taskset -c 2 python many_existing_dogfood_race.py --approved-timing --count 1000 --layout flat --edit-mode "$mode" --pairs 9 --base "$r/dir-batch-bounded-bundle/pebble-blood" --candidate "$r/expansion-index-bundle/pebble-blood" --audit-dir "$t/add-audit" --go-reader "$t/go-verified-reader" --report "expansion-regression-$mode.json" > "expansion-regression-$mode.log" 2>&1
done
