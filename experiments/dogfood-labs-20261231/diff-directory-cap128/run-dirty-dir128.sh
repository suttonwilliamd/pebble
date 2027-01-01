#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r"
bash build-dirty-dir128.sh >dirty-dir128-build.log 2>&1
common=(--approved-timing --source labs --source-ref 77068da349306d72fe6d4d7f5c76f50e782b5dec --base dirty-manifest-full-bundle/pebble-blood --candidate dirty-dir128-bundle/pebble-blood --audit-dir labs/experiments/ordinary-v2/2026-12-30-add-catalogue-cache --go-reader go-verified-reader)
for mode in all single;do
 for layout in nested flat;do
  taskset -c 2 python3 real_source_diff_race.py "${common[@]}" --edit-mode "$mode" --pairs 6 --layout "$layout" --report "dirty-dir128-real-$mode-$layout.json" >"dirty-dir128-real-$mode-$layout.log" 2>&1
 done
done
taskset -c 2 python3 dirty_dir128_policy_gate.py --base dirty-manifest-full-bundle/pebble-blood --candidate dirty-dir128-bundle/pebble-blood --audit-dir labs/experiments/ordinary-v2/2026-12-30-add-catalogue-cache --report dirty-dir128-policy.json --interposer dirty-nested-fallback-mutate.so >dirty-dir128-policy.log 2>&1
for layout in nested flat;do
 taskset -c 2 python3 real_source_diff_profile.py "${common[@]}" --edit-mode all --pairs 2 --layout "$layout" --interposer all-dirty-diff-profile.so --report "dirty-dir128-profile-$layout.json" >"dirty-dir128-profile-$layout.log" 2>&1
done
