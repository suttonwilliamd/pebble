#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r"
for i in $(seq 1 1800);do
 if grep -q '^DONE full switch regression runner' switch-dir-full-regressions.log 2>/dev/null;then break;fi
 sleep 3
done
grep -q '^DONE full switch regression runner' switch-dir-full-regressions.log
if grep -q '^FAIL ' switch-dir-full-regressions.log;then echo 'Full source correctness failures/blockers; hold performance gate';exit 1;fi
for layout in flat nested;do
 taskset -c 2 python3 many_switch_race.py --approved-timing --count 1000 --edit-mode single --pairs 9 --layout "$layout" --base diff-dir-full-bundle/pebble-blood --candidate switch-dir-full-bundle/pebble-blood --audit-dir labs/experiments/ordinary-v2/2026-12-30-add-catalogue-cache --go-reader go-verified-reader --report "switch-dir-full-$layout.json" >"switch-dir-full-$layout.log" 2>&1
done
if ! cmp -s diff-dir-full-bundle/pebble-diff-log switch-dir-full-bundle/pebble-diff-log || ! cmp -s diff-dir-full-bundle/pebble-blood switch-dir-full-bundle/pebble-blood;then
 for layout in flat nested;do
  taskset -c 2 python3 many_diff_race.py --approved-timing --count 1000 --edit-mode single --pairs 6 --layout "$layout" --base diff-dir-full-bundle/pebble-blood --candidate switch-dir-full-bundle/pebble-blood --audit-dir labs/experiments/ordinary-v2/2026-12-30-add-catalogue-cache --go-reader go-verified-reader --report "switch-dir-full-diff-$layout.json" >"switch-dir-full-diff-$layout.log" 2>&1
 done
 for spec in '1 20 long1' '16 5 edit16';do
  read -r size rev name <<< "$spec"
  taskset -c 2 python3 switch_dir_read_control.py --mib "$size" --revisions "$rev" --pairs 6 --report "switch-dir-full-read-$name.json" --base diff-dir-full-bundle/pebble-blood --candidate switch-dir-full-bundle/pebble-blood --audit-dir labs/experiments/ordinary-v2/2026-12-30-add-catalogue-cache --go-reader go-verified-reader --bootstrap-audit-dir labs/experiments/ordinary-v2/2026-12-31-fast-dogfood-route >"switch-dir-full-read-$name.log" 2>&1
 done
else echo 'Exact diff-log and CLI binaries unchanged, do not repeat identical operation measurement.'
fi
for m in single all;do
 taskset -c 2 python3 labs/experiments/dogfood-labs-20261231/directory-existing/many_existing_dogfood_race.py --approved-timing --count 1000 --edit-mode "$m" --pairs 6 --layout flat --base diff-dir-full-bundle/pebble-blood --candidate switch-dir-full-bundle/pebble-blood --audit-dir labs/experiments/ordinary-v2/2026-12-30-add-catalogue-cache --go-reader go-verified-reader --report "switch-dir-full-add-$m.json" >"switch-dir-full-add-$m.log" 2>&1
done
for c in first16 edit16 long1;do
 taskset -c 2 python3 switch_dir_large_write_control.py --case "$c" --pairs 6 --report "switch-dir-full-write-$c.json" >"switch-dir-full-write-$c.log" 2>&1
done
