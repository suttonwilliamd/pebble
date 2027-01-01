#!/usr/bin/env bash
set -u
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r/diff-dir-qualification";b="$r/diff-dir-full-bundle"
run_gate(){ name=$1;shift; if "$@" >"$name.log" 2>&1;then echo "PASS $name: $(tail -1 "$name.log")";else echo "FAIL $name: $(tail -3 "$name.log"|tr '\n' ' ')";fi; }
# First, exact direct changed helper and public integration.
run_gate full-direct-policy python3 "$r/diff_dir_policy_gate.py" --base "$r/baseline-bundle/pebble-blood" --candidate "$b/pebble-blood" --audit-dir "$r/labs/experiments/ordinary-v2/2026-12-30-add-catalogue-cache" --interposer "$r/diff-dir-mutate.so" --report "$PWD/full-direct-policy.json"
run_gate work-diff python3 nextdog_work_diff_gate.py --bundle "$b" --report "$PWD/full-work-diff.json"
run_gate read python3 dir_bounded_integrated_read_gate.py
run_gate public python3 fast_integrated_public_gate.py --bundle "$b" --report "$PWD/full-public.json"
run_gate status-cache python3 fast_status_cache_gate.py --bundle "$b" --report "$PWD/full-status-cache.json"
run_gate status-hostile python3 fast_status_hostile.py "$b" "$PWD/full-status-hostile.json"
for kind in init create route switch checkout legacy_checkout restore;do run_gate "$kind" python3 "dir_bounded_integrated_${kind}_gate.py"; done
run_gate restore-kill python3 fast_restore_recovery_gate.py --fast-bundle "$b" --report "$PWD/full-restore-kill.json"
run_gate restore-hostile python3 fast_restore_hostile.py "$b" "$PWD/full-restore-hostile.json"
run_gate restore-extended python3 fast_restore_pin_extended_hostile.py "$b" "$PWD/full-restore-extended.json"
run_gate add-hostile python3 fast_add_hostile.py "$b/pebble-native-add" "$PWD/full-add-hostile.json"
run_gate add-kill python3 fast_add_recovery_gate.py --fast "$b/pebble-native-add" --fast-codec "$b/pv2-codec" --report "$PWD/full-add-kill.json"
run_gate commit-kill python3 fast_commit_recovery_gate.py --fast "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --report "$PWD/full-commit-kill.json"
run_gate mb-add-kill python3 multibranch_add_recovery_gate.py --fast "$b/pebble-native-add" --fast-codec "$b/pv2-codec" --report "$PWD/full-mb-add-kill.json"
run_gate mb-commit-kill python3 multibranch_commit_recovery_gate.py --fast "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --report "$PWD/full-mb-commit-kill.json"
