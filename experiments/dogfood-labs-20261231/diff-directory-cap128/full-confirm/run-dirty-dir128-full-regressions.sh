#!/usr/bin/env bash
set -u
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r"
for i in $(seq 1 900);do
 if grep -Eq '^DONE exact dirty-manifest full build$' dirty-dir128-full-build.log;then break;fi
 sleep 3
done
grep -Eq '^DONE exact dirty-manifest full build$' dirty-dir128-full-build.log || exit 1
b="$r/dirty-dir128-full-bundle";strict="$r/strict-qualification-bundle/pebble-blood";cd "$r/dirty-dir128-full-qualification"
cp "$r/strict-qualification-bundle/pebble-singlerestore" "$b/"
run_gate(){ name=$1;shift; if "$@" >"$name.log" 2>&1;then echo "PASS $name: $(tail -1 "$name.log")";else echo "FAIL $name: $(tail -3 "$name.log"|tr '\n' ' ')";fi; }
run_gate full-switch-large python3 "$r/switch_dir_large_policy.py" --bundle "$b" --interposer "$r/diff-dir-mutate.so" --report "$PWD/full-switch-large.json"
run_gate full-direct-diff python3 "$r/dirty_manifest_batch_policy_gate.py" --base "$r/diff-dir-full-bundle/pebble-blood" --candidate "$b/pebble-blood" --audit-dir "$r/labs/experiments/ordinary-v2/2026-12-30-add-catalogue-cache" --interposer "$r/dirty-manifest-batch-mutate.so" --report "$PWD/full-direct-diff.json"
run_gate full-cap-policy python3 "$r/dirty_dir128_policy_gate.py" --base "$r/dirty-manifest-full-bundle/pebble-blood" --candidate "$b/pebble-blood" --audit-dir "$r/labs/experiments/ordinary-v2/2026-12-30-add-catalogue-cache" --interposer "$r/dirty-nested-fallback-mutate.so" --report "$PWD/full-cap-policy.json"
run_gate work-diff python3 nextdog_work_diff_gate.py --bundle "$b" --report "$PWD/full-work-diff.json"
run_gate public python3 fast_integrated_public_gate.py --bundle "$b" --report "$PWD/full-public.json"
run_gate status-cache python3 fast_status_cache_gate.py --bundle "$b" --report "$PWD/full-status-cache.json"
run_gate status-hostile python3 fast_status_hostile.py "$b" "$PWD/full-status-hostile.json"
for kind in init create route read switch checkout legacy_checkout restore;do run_gate "$kind" python3 "dir_bounded_integrated_${kind}_gate.py"; done
run_gate public-route python3 dir-batch-bounded_route_public_gate.py
run_gate restore-kill python3 fast_restore_recovery_gate.py --fast-bundle "$b" --report "$PWD/full-restore-kill.json"
run_gate restore-hostile python3 fast_restore_hostile.py "$b" "$PWD/full-restore-hostile.json"
run_gate restore-extended python3 fast_restore_pin_extended_hostile.py "$b" "$PWD/full-restore-extended.json"
run_gate add-hostile python3 fast_add_hostile.py "$b/pebble-native-add" "$PWD/full-add-hostile.json"
run_gate add-kill python3 fast_add_recovery_gate.py --fast "$b/pebble-native-add" --fast-codec "$b/pv2-codec" --report "$PWD/full-add-kill.json"
run_gate commit-kill python3 fast_commit_recovery_gate.py --fast "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --report "$PWD/full-commit-kill.json"
run_gate mb-add-kill python3 multibranch_add_recovery_gate.py --fast "$b/pebble-native-add" --fast-codec "$b/pv2-codec" --report "$PWD/full-mb-add-kill.json"
run_gate mb-commit-kill python3 multibranch_commit_recovery_gate.py --fast "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --report "$PWD/full-mb-commit-kill.json"
run_gate root-restore python3 nextdog_root_restore_gate.py --bundle "$b" --report "$PWD/full-root-restore.json"
for gate in fast_delete_gate fast_bootstrap_large_record_gate multibranch_bootstrap_gate fast_old_inventory_hostile_gate fast_append_pins_hostile_gate;do
 run_gate "$gate" python3 "$gate.py" --fast-init "$b/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --strict "$strict" --report "$PWD/$gate.json"
done
run_gate recreated-audit python3 "$r/recreated-audit-policy-gate.py" --source "$r/pebble-toolchain-dec30/add-audit/result-long1-reader-verified/source" --strict "$r/strict-qualification-bundle/pv2-codec" --candidate "$b/pv2-codec" --report "$PWD/recreated-audit-policy.json"
run_gate dir-hostile python3 dir_bounded_hostile_gate.py
run_gate full-smoke bash "$r/labs/experiments/dogfood-labs-20261231/dogfood-start/dogfood-smoke-b27420b.sh" "$b"
echo 'DONE full dirty-dir128 regression runner'
