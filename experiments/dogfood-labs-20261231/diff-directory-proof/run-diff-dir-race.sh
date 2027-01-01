#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r"
for layout in flat nested;do
 taskset -c 2 python3 many_diff_race.py --approved-timing --count 1000 --edit-mode single --pairs 6 --layout "$layout" --base baseline-bundle/pebble-blood --candidate diff-dir-bundle/pebble-blood --audit-dir labs/experiments/ordinary-v2/2026-12-30-add-catalogue-cache --go-reader go-verified-reader --report "diff-dir-$layout.json" > "diff-dir-$layout.log" 2>&1
done
