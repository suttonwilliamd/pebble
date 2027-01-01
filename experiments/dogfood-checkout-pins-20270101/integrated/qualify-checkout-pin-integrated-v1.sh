#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd); cd "$r";b="$r/checkout-pin-integrated-bundle";strict="$r/verify-actual-full-bundle/pebble-blood"
python fast_integrated_public_gate.py --bundle "$b" --report "$r/checkout-pin-integrated-public-gate.json" >checkout-pin-integrated-public-gate.log 2>&1
python checkout-pin-integrated_route_public_gate.py >checkout-pin-integrated-route-public-gate.log 2>&1
python fast_status_cache_gate.py --bundle "$b" --report "$r/checkout-pin-integrated-status-cache-gate.json" >checkout-pin-integrated-status-cache-gate.log 2>&1
python fast_status_hostile.py "$b" "$r/checkout-pin-integrated-status-hostile.json" >checkout-pin-integrated-status-hostile.log 2>&1
python fast_restore_recovery_gate.py --fast-bundle "$b" --report "$r/checkout-pin-integrated-restore-kill.json" >checkout-pin-integrated-restore-kill.log 2>&1
python fast_restore_hostile.py "$b" "$r/checkout-pin-integrated-restore-hostile.json" >checkout-pin-integrated-restore-hostile.log 2>&1
python fast_restore_pin_extended_hostile.py "$b" "$r/checkout-pin-integrated-restore-extended-hostile.json" >checkout-pin-integrated-restore-extended-hostile.log 2>&1
python fast_add_hostile.py "$b/pebble-native-add" "$r/checkout-pin-integrated-add-hostile.json" >checkout-pin-integrated-add-hostile.log 2>&1
python fast_add_recovery_gate.py --fast "$b/pebble-native-add" --fast-codec "$b/pv2-codec" --report "$r/checkout-pin-integrated-add-kill.json" >checkout-pin-integrated-add-kill.log 2>&1
python fast_commit_recovery_gate.py --fast "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --report "$r/checkout-pin-integrated-commit-kill.json" >checkout-pin-integrated-commit-kill.log 2>&1
python fast_audit_gate.py "$b/pv2-codec" "$r/checkout-pin-integrated-audit-gate.json" >checkout-pin-integrated-audit-gate.log 2>&1
python fast_delete_gate.py --fast-init "$b/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --strict "$strict" --report "$r/checkout-pin-integrated-delete-gate.json" >checkout-pin-integrated-delete-gate.log 2>&1
python fast_bootstrap_large_record_gate.py --fast-init "$b/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --strict "$strict" --report "$r/checkout-pin-integrated-v1-bootstrap-gate.json" >checkout-pin-integrated-v1-bootstrap-gate.log 2>&1
for p in public-gate route-public-gate status-cache-gate status-hostile restore-kill restore-hostile restore-extended-hostile add-hostile add-kill commit-kill audit-gate delete-gate v1-bootstrap-gate;do tail -1 "checkout-pin-integrated-$p.log";done
# Extra integrated marker feature and retained inventory gates. Legacy helper
# is exact previously verified binary; source remained unchanged.
cp "$r/verify-actual-full-bundle/pebble-singlerestore" "$b/"
python fast_old_inventory_hostile_gate.py --fast-init "$b/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --strict "$strict" --report checkout-pin-integrated-old-hostile.json >checkout-pin-integrated-old-hostile.log 2>&1
python fast_append_pins_hostile_gate.py --fast-init "$b/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --strict "$strict" --report checkout-pin-integrated-new-hostile.json >checkout-pin-integrated-new-hostile.log 2>&1
python nextdog_root_restore_gate.py --bundle "$b" --report checkout-pin-integrated-root-restore.json >checkout-pin-integrated-root-restore.log 2>&1
python nextdog_work_diff_gate.py --bundle "$b" --report checkout-pin-integrated-work-diff.json >checkout-pin-integrated-work-diff.log 2>&1
for p in old-hostile new-hostile root-restore work-diff;do tail -1 "checkout-pin-integrated-$p.log";done
