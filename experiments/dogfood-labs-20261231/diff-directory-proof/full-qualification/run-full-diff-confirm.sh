#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r"
for i in $(seq 1 900);do
 if grep -qE '^(PASS|FAIL) fast_append_pins_hostile_gate:' diff-dir-fixture-regressions.log && grep -q '^PASS 5 actual directory hostile groups' diff-dir-qualification/dir-batch-bounded-hostile-gate.log && grep -q '^PASS 7 recreated audit policy cases' recreated-audit-policy.log;then break;fi
 sleep 3
done
grep -qE '^(PASS|FAIL) fast_append_pins_hostile_gate:' diff-dir-fixture-regressions.log && grep -q '^PASS 5 actual directory hostile groups' diff-dir-qualification/dir-batch-bounded-hostile-gate.log && grep -q '^PASS 7 recreated audit policy cases' recreated-audit-policy.log
taskset -c 2 bash labs/experiments/dogfood-labs-20261231/dogfood-start/dogfood-smoke-b27420b.sh "$r/diff-dir-full-bundle" >diff-dir-full-smoke.log 2>&1
for layout in flat nested;do
 taskset -c 2 python3 many_diff_race.py --approved-timing --count 1000 --edit-mode single --pairs 9 --layout "$layout" --base baseline-bundle/pebble-blood --candidate diff-dir-full-bundle/pebble-blood --audit-dir labs/experiments/ordinary-v2/2026-12-30-add-catalogue-cache --go-reader go-verified-reader --report "diff-dir-full-$layout.json" > "diff-dir-full-$layout.log" 2>&1
done
for spec in '1 20 long1' '16 5 edit16';do
 read -r size rev name <<< "$spec"
 taskset -c 2 python3 ordinary_read_full_confirm.py --mib "$size" --revisions "$rev" --pairs 6 --report "diff-dir-full-read-$name.json" --base baseline-bundle/pebble-blood --candidate diff-dir-full-bundle/pebble-blood --audit-dir labs/experiments/ordinary-v2/2026-12-30-add-catalogue-cache --go-reader go-verified-reader --bootstrap-audit-dir labs/experiments/ordinary-v2/2026-12-31-fast-dogfood-route >"diff-dir-full-read-$name.log" 2>&1
done
for m in single all;do
 taskset -c 2 python3 labs/experiments/dogfood-labs-20261231/directory-existing/many_existing_dogfood_race.py --approved-timing --count 1000 --edit-mode "$m" --pairs 6 --layout flat --base baseline-bundle/pebble-blood --candidate diff-dir-full-bundle/pebble-blood --audit-dir labs/experiments/ordinary-v2/2026-12-30-add-catalogue-cache --go-reader go-verified-reader --report "diff-dir-full-add-$m.json" >"diff-dir-full-add-$m.log" 2>&1
done
