#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r"
grep -q '^PASS 18 actual framing corruption and mutation cases' write-header-scratch-policy.log
b="$r/write-header-scratch-bundle"
(
 cd "$r/write-header-scratch-qualification"
 python3 fast_add_hostile.py "$b/pebble-native-add" "$PWD/add-hostile.json" > add-hostile.log 2>&1
 python3 fast_add_recovery_gate.py --fast "$b/pebble-native-add" --fast-codec "$b/pv2-codec" --report "$PWD/add-recovery.json" > add-recovery.log 2>&1
 python3 fast_commit_recovery_gate.py --fast "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --report "$PWD/commit-recovery.json" > commit-recovery.log 2>&1
 python3 multibranch_add_recovery_gate.py --fast "$b/pebble-native-add" --fast-codec "$b/pv2-codec" --report "$PWD/mb-add-recovery.json" > mb-add-recovery.log 2>&1
 python3 multibranch_commit_recovery_gate.py --fast "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --report "$PWD/mb-commit-recovery.json" > mb-commit-recovery.log 2>&1
)
common=(--approved-timing --source labs --source-ref 77068da349306d72fe6d4d7f5c76f50e782b5dec --base diff-dir-full-bundle/pebble-blood --candidate write-header-scratch-bundle/pebble-blood --audit-dir labs/experiments/ordinary-v2/2026-12-30-add-catalogue-cache --go-reader go-verified-reader)
for layout in nested flat;do
 for mode in single first all;do
  taskset -c 2 python3 real_source_write_race.py "${common[@]}" --edit-mode "$mode" --pairs 6 --layout "$layout" --report "write-header-scratch-real-$mode-$layout.json" >"write-header-scratch-real-$mode-$layout.log" 2>&1
 done
done
for mode in single all;do
 for type in metadata pack;do
  so=all-dirty-diff-profile.so; if test "$type" = pack;then so=real-source-stage-commit-profile.so;fi
  taskset -c 2 python3 real_source_write_race.py "${common[@]}" --edit-mode "$mode" --pairs 1 --layout nested --interposer "$so" --report "write-header-scratch-$type-$mode-nested.json" >"write-header-scratch-$type-$mode-nested.log" 2>&1
 done
done
