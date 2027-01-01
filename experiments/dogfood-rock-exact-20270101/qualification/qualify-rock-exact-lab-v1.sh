#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd); cd "$r";b="$r/rock-exact-lab-bundle";strict="$r/verify-actual-full-bundle/pebble-blood"
python fast_integrated_public_gate.py --bundle "$b" --report "$r/rock-exact-lab-public-gate.json" >rock-exact-lab-public-gate.log 2>&1
python rock-exact-lab_route_public_gate.py >rock-exact-lab-route-public-gate.log 2>&1
python fast_status_cache_gate.py --bundle "$b" --report "$r/rock-exact-lab-status-cache-gate.json" >rock-exact-lab-status-cache-gate.log 2>&1
python fast_status_hostile.py "$b" "$r/rock-exact-lab-status-hostile.json" >rock-exact-lab-status-hostile.log 2>&1
python fast_restore_recovery_gate.py --fast-bundle "$b" --report "$r/rock-exact-lab-restore-kill.json" >rock-exact-lab-restore-kill.log 2>&1
python fast_restore_hostile.py "$b" "$r/rock-exact-lab-restore-hostile.json" >rock-exact-lab-restore-hostile.log 2>&1
python fast_restore_pin_extended_hostile.py "$b" "$r/rock-exact-lab-restore-extended-hostile.json" >rock-exact-lab-restore-extended-hostile.log 2>&1
python fast_add_hostile.py "$b/pebble-native-add" "$r/rock-exact-lab-add-hostile.json" >rock-exact-lab-add-hostile.log 2>&1
python fast_add_recovery_gate.py --fast "$b/pebble-native-add" --fast-codec "$b/pv2-codec" --report "$r/rock-exact-lab-add-kill.json" >rock-exact-lab-add-kill.log 2>&1
python fast_commit_recovery_gate.py --fast "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --report "$r/rock-exact-lab-commit-kill.json" >rock-exact-lab-commit-kill.log 2>&1
python fast_audit_gate.py "$b/pv2-codec" "$r/rock-exact-lab-audit-gate.json" >rock-exact-lab-audit-gate.log 2>&1
python fast_delete_gate.py --fast-init "$b/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --strict "$strict" --report "$r/rock-exact-lab-delete-gate.json" >rock-exact-lab-delete-gate.log 2>&1
python fast_bootstrap_large_record_gate.py --fast-init "$b/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --strict "$strict" --report "$r/rock-exact-lab-v1-bootstrap-gate.json" >rock-exact-lab-v1-bootstrap-gate.log 2>&1
for p in public-gate route-public-gate status-cache-gate status-hostile restore-kill restore-hostile restore-extended-hostile add-hostile add-kill commit-kill audit-gate delete-gate v1-bootstrap-gate;do tail -1 "rock-exact-lab-$p.log";done
# Extra integrated marker feature and retained inventory gates. Legacy helper
# is exact previously verified binary; source remained unchanged.
cp "$r/verify-actual-full-bundle/pebble-singlerestore" "$b/"
python fast_old_inventory_hostile_gate.py --fast-init "$b/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --strict "$strict" --report rock-exact-lab-old-hostile.json >rock-exact-lab-old-hostile.log 2>&1
python fast_append_pins_hostile_gate.py --fast-init "$b/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --strict "$strict" --report rock-exact-lab-new-hostile.json >rock-exact-lab-new-hostile.log 2>&1
python nextdog_root_restore_gate.py --bundle "$b" --report rock-exact-lab-root-restore.json >rock-exact-lab-root-restore.log 2>&1
python nextdog_work_diff_gate.py --bundle "$b" --report rock-exact-lab-work-diff.json >rock-exact-lab-work-diff.log 2>&1
for p in old-hostile new-hostile root-restore work-diff;do tail -1 "rock-exact-lab-$p.log";done
