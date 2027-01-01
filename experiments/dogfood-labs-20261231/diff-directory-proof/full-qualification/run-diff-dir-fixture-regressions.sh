#!/usr/bin/env bash
set -u
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r"
for i in $(seq 1 900);do
 if grep -q 'result-dec30-qualified staged 330 66' rebuild-qualification-fixtures.log && test -x strict-qualification-bundle/pebble-singlerestore;then break;fi
 if grep -q '^Traceback' rebuild-qualification-fixtures.log;then exit 1;fi
 sleep 3
done
grep -q 'result-dec30-qualified staged 330 66' rebuild-qualification-fixtures.log && test -x strict-qualification-bundle/pebble-singlerestore || exit 1
cd "$r/diff-dir-qualification";b="$r/diff-dir-full-bundle";strict="$r/strict-qualification-bundle/pebble-blood"
cp "$r/strict-qualification-bundle/pebble-singlerestore" "$b/"
run_gate(){ name=$1;shift; if "$@" >"$name.log" 2>&1;then echo "PASS $name: $(tail -1 "$name.log")";else echo "FAIL $name: $(tail -3 "$name.log"|tr '\n' ' ')";fi; }
run_gate status-cache-retry python3 fast_status_cache_gate.py --bundle "$b" --report "$PWD/retry-status-cache.json"
run_gate status-hostile-retry python3 fast_status_hostile.py "$b" "$PWD/retry-status-hostile.json"
run_gate create-retry python3 dir_bounded_integrated_create_gate.py
run_gate route-retry python3 dir_bounded_integrated_route_gate.py
run_gate public-route python3 dir-batch-bounded_route_public_gate.py
run_gate restore-kill-retry python3 fast_restore_recovery_gate.py --fast-bundle "$b" --report "$PWD/retry-restore-kill.json"
run_gate restore-hostile-retry python3 fast_restore_hostile.py "$b" "$PWD/retry-restore-hostile.json"
run_gate restore-extended-retry python3 fast_restore_pin_extended_hostile.py "$b" "$PWD/retry-restore-extended.json"
run_gate add-hostile-retry python3 fast_add_hostile.py "$b/pebble-native-add" "$PWD/retry-add-hostile.json"
run_gate add-kill-retry python3 fast_add_recovery_gate.py --fast "$b/pebble-native-add" --fast-codec "$b/pv2-codec" --report "$PWD/retry-add-kill.json"
run_gate commit-kill-retry python3 fast_commit_recovery_gate.py --fast "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --report "$PWD/retry-commit-kill.json"
run_gate mb-add-kill-retry python3 multibranch_add_recovery_gate.py --fast "$b/pebble-native-add" --fast-codec "$b/pv2-codec" --report "$PWD/retry-mb-add-kill.json"
run_gate mb-commit-kill-retry python3 multibranch_commit_recovery_gate.py --fast "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --report "$PWD/retry-mb-commit-kill.json"
run_gate root-restore python3 nextdog_root_restore_gate.py --bundle "$b" --report "$PWD/full-root-restore.json"
for gate in fast_delete_gate fast_bootstrap_large_record_gate multibranch_bootstrap_gate fast_old_inventory_hostile_gate fast_append_pins_hostile_gate;do
 run_gate "$gate" python3 "$gate.py" --fast-init "$b/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --strict "$strict" --report "$PWD/$gate.json"
done
