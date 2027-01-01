#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r";t="$r/../pebble-toolchain-dec30"
for i in $(seq 1 240);do
 if grep -q '"width":1440' dashboard-dogfood/verify-730.log;then break;fi
 sleep 5
done
grep -q '"width":1440' dashboard-dogfood/verify-730.log
base="$r/dir-batch-bounded-bundle/pebble-blood";cand="$r/expansion-index-bundle/pebble-blood"
for cpu in 2 4;do
 taskset -c "$cpu" bash -c 'taskset -pc $$; uname -a; git --version' > "expansion-control-cpu$cpu-host.log"
 for typ in aa ab;do
  if [[ "$typ" = aa ]];then b="$base";else b="$cand";fi
  taskset -c "$cpu" python many_existing_dogfood_race.py --approved-timing --count 1000 --layout flat --edit-mode all --pairs 9 --base "$base" --candidate "$b" --audit-dir "$t/add-audit" --go-reader "$t/go-verified-reader" --report "expansion-control-cpu$cpu-$typ.json" > "expansion-control-cpu$cpu-$typ.log" 2>&1
 done
done
