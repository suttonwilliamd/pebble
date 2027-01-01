#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r";t="$r/../pebble-toolchain-dec30"
# Pin all child processes, both native and Git, to the same permitted CPU.
# No other benchmark or renderer is run concurrently. This is a distinct
# configuration, not combined with unpinned first-run statistics.
cpu=2
taskset -c "$cpu" bash -c 'taskset -pc $$; uname -a; git --version' > capture-parent-confirm-host.log
for c in flat1000 nested;do
 if [ "$c" = flat1000 ];then count=1000;layout=flat;else count=512;layout=nested;fi
 taskset -c "$cpu" python many_flat_dogfood_race.py --approved-timing --count "$count" --layout "$layout" --pairs 9 --base "$r/dir-batch-bounded-bundle/pebble-blood" --candidate "$r/capture-parent-lab-bundle/pebble-blood" --audit-dir "$t/add-audit" --go-reader "$t/go-verified-reader" --report "capture-parent-confirm-$c.json" > "capture-parent-confirm-$c.log" 2>&1
done
taskset -c "$cpu" python many_existing_dogfood_race.py --approved-timing --count 1000 --layout flat --edit-mode all --pairs 9 --base "$r/dir-batch-bounded-bundle/pebble-blood" --candidate "$r/capture-parent-lab-bundle/pebble-blood" --audit-dir "$t/add-audit" --go-reader "$t/go-verified-reader" --report capture-parent-confirm-existing-all.json > capture-parent-confirm-existing-all.log 2>&1
