#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r"
common=(--approved-timing --source labs --source-ref 77068da349306d72fe6d4d7f5c76f50e782b5dec --base diff-dir-full-bundle/pebble-blood --candidate dirty-dir128-full-bundle/pebble-blood --audit-dir labs/experiments/ordinary-v2/2026-12-30-add-catalogue-cache --go-reader go-verified-reader)
for layout in nested flat;do
 for mode in first single all;do
  taskset -c 2 python3 real_source_write_race.py "${common[@]}" --edit-mode "$mode" --pairs 6 --layout "$layout" --report "real-source-write-cap128-$mode-$layout.json" >"real-source-write-cap128-$mode-$layout.log" 2>&1
 done
done
# Matched large write controls needed since rebuilt ADD and COMMIT binaries differ.
for c in first16 edit16 long1;do taskset -c 2 python3 dirty_dir128_full_write_control.py --case "$c" --pairs 6 --report "dirty-dir128-full-write-$c.json" >"dirty-dir128-full-write-$c.log" 2>&1;done
