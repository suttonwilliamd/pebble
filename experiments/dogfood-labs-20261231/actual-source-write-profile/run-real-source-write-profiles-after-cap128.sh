#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r"
for i in $(seq 1 2400);do
 if grep -q '^PASS 18 matched verified end-to-end workflows' dirty-dir128-full-write-long1.log 2>/dev/null;then break;fi
 if grep -q '^Traceback\|^AssertionError\|^FAIL ' dirty-dir128-full-write-{first16,edit16,long1}.log 2>/dev/null;then exit 1;fi
 sleep 2
done
grep -q '^PASS 18 matched verified end-to-end workflows' dirty-dir128-full-write-long1.log
common=(--approved-timing --source labs --source-ref 77068da349306d72fe6d4d7f5c76f50e782b5dec --base diff-dir-full-bundle/pebble-blood --audit-dir labs/experiments/ordinary-v2/2026-12-30-add-catalogue-cache --go-reader go-verified-reader)
gcc -shared -fPIC -O2 labs/experiments/ordinary-v2/2026-12-30-add-catalogue-cache/io_stage_commit.c -o real-source-stage-commit-profile.so -ldl
for layout in nested flat;do
 for mode in single first all;do
  taskset -c 2 python3 real_source_write_race.py "${common[@]}" --edit-mode "$mode" --pairs 1 --layout "$layout" --interposer all-dirty-diff-profile.so --report "real-source-write-metadata-$mode-$layout.json" >"real-source-write-metadata-$mode-$layout.log" 2>&1
  taskset -c 2 python3 real_source_write_race.py "${common[@]}" --edit-mode "$mode" --pairs 1 --layout "$layout" --interposer real-source-stage-commit-profile.so --report "real-source-write-pack-$mode-$layout.json" >"real-source-write-pack-$mode-$layout.log" 2>&1
 done
done
