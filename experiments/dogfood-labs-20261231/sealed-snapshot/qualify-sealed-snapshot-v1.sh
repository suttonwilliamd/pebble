#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd); cd "$r";b="$r/sealed-snapshot-bundle";strict="$r/verify-actual-full-bundle/pebble-blood"
python fast_integrated_public_gate.py --bundle "$b" --report "$r/sealed-snapshot-public-gate.json" >sealed-snapshot-public-gate.log 2>&1
python sealed-snapshot_route_public_gate.py >sealed-snapshot-route-public-gate.log 2>&1
python fast_status_cache_gate.py --bundle "$b" --report "$r/sealed-snapshot-status-cache-gate.json" >sealed-snapshot-status-cache-gate.log 2>&1
python fast_status_hostile.py "$b" "$r/sealed-snapshot-status-hostile.json" >sealed-snapshot-status-hostile.log 2>&1
python fast_restore_recovery_gate.py --fast-bundle "$b" --report "$r/sealed-snapshot-restore-kill.json" >sealed-snapshot-restore-kill.log 2>&1
python fast_restore_hostile.py "$b" "$r/sealed-snapshot-restore-hostile.json" >sealed-snapshot-restore-hostile.log 2>&1
python fast_restore_pin_extended_hostile.py "$b" "$r/sealed-snapshot-restore-extended-hostile.json" >sealed-snapshot-restore-extended-hostile.log 2>&1
python fast_add_hostile.py "$b/pebble-native-add" "$r/sealed-snapshot-add-hostile.json" >sealed-snapshot-add-hostile.log 2>&1
python fast_add_recovery_gate.py --fast "$b/pebble-native-add" --fast-codec "$b/pv2-codec" --report "$r/sealed-snapshot-add-kill.json" >sealed-snapshot-add-kill.log 2>&1
python fast_commit_recovery_gate.py --fast "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --report "$r/sealed-snapshot-commit-kill.json" >sealed-snapshot-commit-kill.log 2>&1
python fast_audit_gate.py "$b/pv2-codec" "$r/sealed-snapshot-audit-gate.json" >sealed-snapshot-audit-gate.log 2>&1
python fast_delete_gate.py --fast-init "$b/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --strict "$strict" --report "$r/sealed-snapshot-delete-gate.json" >sealed-snapshot-delete-gate.log 2>&1
python fast_bootstrap_large_record_gate.py --fast-init "$b/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --strict "$strict" --report "$r/sealed-snapshot-v1-bootstrap-gate.json" >sealed-snapshot-v1-bootstrap-gate.log 2>&1
for p in public-gate route-public-gate status-cache-gate status-hostile restore-kill restore-hostile restore-extended-hostile add-hostile add-kill commit-kill audit-gate delete-gate v1-bootstrap-gate;do tail -1 "sealed-snapshot-$p.log";done
# Extra integrated marker feature and retained inventory gates. Legacy helper
# is exact previously verified binary; source remained unchanged.
cp "$r/verify-actual-full-bundle/pebble-singlerestore" "$b/"
python fast_old_inventory_hostile_gate.py --fast-init "$b/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --strict "$strict" --report sealed-snapshot-old-hostile.json >sealed-snapshot-old-hostile.log 2>&1
python fast_append_pins_hostile_gate.py --fast-init "$b/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --strict "$strict" --report sealed-snapshot-new-hostile.json >sealed-snapshot-new-hostile.log 2>&1
python nextdog_root_restore_gate.py --bundle "$b" --report sealed-snapshot-root-restore.json >sealed-snapshot-root-restore.log 2>&1
python nextdog_work_diff_gate.py --bundle "$b" --report sealed-snapshot-work-diff.json >sealed-snapshot-work-diff.log 2>&1
for p in old-hostile new-hostile root-restore work-diff;do tail -1 "sealed-snapshot-$p.log";done
