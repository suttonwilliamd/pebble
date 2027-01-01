#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r"
for i in $(seq 1 600);do
 if grep -q '^PASS 50 exact ordinary read timing samples' ordinary-read-edit16.log 2>/dev/null;then break;fi
 if grep -q '^Traceback' ordinary-read-edit16.log 2>/dev/null;then exit 1;fi
 sleep 3
done
grep -q '^PASS 50 exact ordinary read timing samples' ordinary-read-edit16.log
for layout in flat nested;do
 taskset -c 2 python3 many_diff_race.py --approved-timing --count 1000 --edit-mode single --pairs 3 --layout "$layout" --base baseline-bundle/pebble-blood --audit-dir labs/experiments/ordinary-v2/2026-12-30-add-catalogue-cache --go-reader go-verified-reader --report "many-diff-$layout.json" > "many-diff-$layout.log" 2>&1
done
