#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r";t="$r/../pebble-toolchain-dec30"
for i in $(seq 1 240);do
 if grep -q '^PASS 27 ' capture-parent-confirm-existing-all.log 2>/dev/null;then break;fi
 sleep 5
done
grep -q '^PASS 27 ' capture-parent-confirm-existing-all.log
for count in 128 1000;do
 taskset -c 2 python many_expansion_dogfood_race.py --approved-timing --count 1000 --layout flat --new-count "$count" --pairs 4 --base "$r/dir-batch-bounded-bundle/pebble-blood" --audit-dir "$t/add-audit" --go-reader "$t/go-verified-reader" --report "expansion-baseline-$count.json" > "expansion-baseline-$count.log" 2>&1
done
