#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r";t="$r/../pebble-toolchain-dec30"
for i in $(seq 1 180);do
 if grep -q '^Built pebble-diff-log$' dir-batch-lab-build.log && grep -q '  .*dir-batch-lab-bundle/pv2-codec$' dir-batch-lab-build.log;then break;fi
 sleep 5
done
grep -q '^Built pebble-diff-log$' dir-batch-lab-build.log
grep -q '  .*dir-batch-lab-bundle/pv2-codec$' dir-batch-lab-build.log
for v in flat nested;do
 python many_flat_dogfood_race.py --approved-timing --count 512 --layout "$v" --pairs 6 --base "$r/rock-exact-lab-bundle/pebble-blood" --candidate "$r/dir-batch-lab-bundle/pebble-blood" --audit-dir "$t/add-audit" --go-reader "$t/go-verified-reader" --report "dir-batch-lab-$v.json" > "dir-batch-lab-$v.log" 2>&1
done
python many_flat_dogfood_race.py --approved-timing --count 1000 --layout flat --pairs 6 --base "$r/rock-exact-lab-bundle/pebble-blood" --candidate "$r/dir-batch-lab-bundle/pebble-blood" --audit-dir "$t/add-audit" --go-reader "$t/go-verified-reader" --report dir-batch-lab-flat1000.json > dir-batch-lab-flat1000.log 2>&1
