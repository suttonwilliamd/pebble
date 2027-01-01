#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd); cd "$r";b="$r/multibranch-checked-integrated-bundle";strict="$r/verify-actual-full-bundle/pebble-blood"
python fast_integrated_public_gate.py --bundle "$b" --report "$r/multibranch-checked-integrated-public-gate.json" >multibranch-checked-integrated-public-gate.log 2>&1
python multibranch-checked-integrated_route_public_gate.py >multibranch-checked-integrated-route-public-gate.log 2>&1
python fast_status_cache_gate.py --bundle "$b" --report "$r/multibranch-checked-integrated-status-cache-gate.json" >multibranch-checked-integrated-status-cache-gate.log 2>&1
python fast_status_hostile.py "$b" "$r/multibranch-checked-integrated-status-hostile.json" >multibranch-checked-integrated-status-hostile.log 2>&1
python fast_restore_recovery_gate.py --fast-bundle "$b" --report "$r/multibranch-checked-integrated-restore-kill.json" >multibranch-checked-integrated-restore-kill.log 2>&1
python fast_restore_hostile.py "$b" "$r/multibranch-checked-integrated-restore-hostile.json" >multibranch-checked-integrated-restore-hostile.log 2>&1
python fast_restore_pin_extended_hostile.py "$b" "$r/multibranch-checked-integrated-restore-extended-hostile.json" >multibranch-checked-integrated-restore-extended-hostile.log 2>&1
python fast_add_hostile.py "$b/pebble-native-add" "$r/multibranch-checked-integrated-add-hostile.json" >multibranch-checked-integrated-add-hostile.log 2>&1
python fast_add_recovery_gate.py --fast "$b/pebble-native-add" --fast-codec "$b/pv2-codec" --report "$r/multibranch-checked-integrated-add-kill.json" >multibranch-checked-integrated-add-kill.log 2>&1
python fast_commit_recovery_gate.py --fast "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --report "$r/multibranch-checked-integrated-commit-kill.json" >multibranch-checked-integrated-commit-kill.log 2>&1
python fast_audit_gate.py "$b/pv2-codec" "$r/multibranch-checked-integrated-audit-gate.json" >multibranch-checked-integrated-audit-gate.log 2>&1
python fast_delete_gate.py --fast-init "$b/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --strict "$strict" --report "$r/multibranch-checked-integrated-delete-gate.json" >multibranch-checked-integrated-delete-gate.log 2>&1
python fast_bootstrap_large_record_gate.py --fast-init "$b/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --strict "$strict" --report "$r/multibranch-checked-integrated-v1-bootstrap-gate.json" >multibranch-checked-integrated-v1-bootstrap-gate.log 2>&1
for p in public-gate route-public-gate status-cache-gate status-hostile restore-kill restore-hostile restore-extended-hostile add-hostile add-kill commit-kill audit-gate delete-gate v1-bootstrap-gate;do tail -1 "multibranch-checked-integrated-$p.log";done
# Extra integrated marker feature and retained inventory gates. Legacy helper
# is exact previously verified binary; source remained unchanged.
cp "$r/verify-actual-full-bundle/pebble-singlerestore" "$b/"
python fast_old_inventory_hostile_gate.py --fast-init "$b/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --strict "$strict" --report multibranch-checked-integrated-old-hostile.json >multibranch-checked-integrated-old-hostile.log 2>&1
python fast_append_pins_hostile_gate.py --fast-init "$b/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --strict "$strict" --report multibranch-checked-integrated-new-hostile.json >multibranch-checked-integrated-new-hostile.log 2>&1
python nextdog_root_restore_gate.py --bundle "$b" --report multibranch-checked-integrated-root-restore.json >multibranch-checked-integrated-root-restore.log 2>&1
python nextdog_work_diff_gate.py --bundle "$b" --report multibranch-checked-integrated-work-diff.json >multibranch-checked-integrated-work-diff.log 2>&1
for p in old-hostile new-hostile root-restore work-diff;do tail -1 "multibranch-checked-integrated-$p.log";done
