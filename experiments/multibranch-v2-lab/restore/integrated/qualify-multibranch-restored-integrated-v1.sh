#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd); cd "$r";b="$r/multibranch-restored-integrated-bundle";strict="$r/verify-actual-full-bundle/pebble-blood"
python fast_integrated_public_gate.py --bundle "$b" --report "$r/multibranch-restored-integrated-public-gate.json" >multibranch-restored-integrated-public-gate.log 2>&1
python multibranch-restored-integrated_route_public_gate.py >multibranch-restored-integrated-route-public-gate.log 2>&1
python fast_status_cache_gate.py --bundle "$b" --report "$r/multibranch-restored-integrated-status-cache-gate.json" >multibranch-restored-integrated-status-cache-gate.log 2>&1
python fast_status_hostile.py "$b" "$r/multibranch-restored-integrated-status-hostile.json" >multibranch-restored-integrated-status-hostile.log 2>&1
python fast_restore_recovery_gate.py --fast-bundle "$b" --report "$r/multibranch-restored-integrated-restore-kill.json" >multibranch-restored-integrated-restore-kill.log 2>&1
python fast_restore_hostile.py "$b" "$r/multibranch-restored-integrated-restore-hostile.json" >multibranch-restored-integrated-restore-hostile.log 2>&1
python fast_restore_pin_extended_hostile.py "$b" "$r/multibranch-restored-integrated-restore-extended-hostile.json" >multibranch-restored-integrated-restore-extended-hostile.log 2>&1
python fast_add_hostile.py "$b/pebble-native-add" "$r/multibranch-restored-integrated-add-hostile.json" >multibranch-restored-integrated-add-hostile.log 2>&1
python fast_add_recovery_gate.py --fast "$b/pebble-native-add" --fast-codec "$b/pv2-codec" --report "$r/multibranch-restored-integrated-add-kill.json" >multibranch-restored-integrated-add-kill.log 2>&1
python fast_commit_recovery_gate.py --fast "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --report "$r/multibranch-restored-integrated-commit-kill.json" >multibranch-restored-integrated-commit-kill.log 2>&1
python fast_audit_gate.py "$b/pv2-codec" "$r/multibranch-restored-integrated-audit-gate.json" >multibranch-restored-integrated-audit-gate.log 2>&1
python fast_delete_gate.py --fast-init "$b/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --strict "$strict" --report "$r/multibranch-restored-integrated-delete-gate.json" >multibranch-restored-integrated-delete-gate.log 2>&1
python fast_bootstrap_large_record_gate.py --fast-init "$b/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --strict "$strict" --report "$r/multibranch-restored-integrated-v1-bootstrap-gate.json" >multibranch-restored-integrated-v1-bootstrap-gate.log 2>&1
for p in public-gate route-public-gate status-cache-gate status-hostile restore-kill restore-hostile restore-extended-hostile add-hostile add-kill commit-kill audit-gate delete-gate v1-bootstrap-gate;do tail -1 "multibranch-restored-integrated-$p.log";done
# Extra integrated marker feature and retained inventory gates. Legacy helper
# is exact previously verified binary; source remained unchanged.
cp "$r/verify-actual-full-bundle/pebble-singlerestore" "$b/"
python fast_old_inventory_hostile_gate.py --fast-init "$b/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --strict "$strict" --report multibranch-restored-integrated-old-hostile.json >multibranch-restored-integrated-old-hostile.log 2>&1
python fast_append_pins_hostile_gate.py --fast-init "$b/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --strict "$strict" --report multibranch-restored-integrated-new-hostile.json >multibranch-restored-integrated-new-hostile.log 2>&1
python nextdog_root_restore_gate.py --bundle "$b" --report multibranch-restored-integrated-root-restore.json >multibranch-restored-integrated-root-restore.log 2>&1
python nextdog_work_diff_gate.py --bundle "$b" --report multibranch-restored-integrated-work-diff.json >multibranch-restored-integrated-work-diff.log 2>&1
for p in old-hostile new-hostile root-restore work-diff;do tail -1 "multibranch-restored-integrated-$p.log";done
