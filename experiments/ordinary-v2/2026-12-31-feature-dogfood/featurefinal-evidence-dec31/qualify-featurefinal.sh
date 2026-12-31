#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd); cd "$r";b="$r/featurefinal-bundle";strict="$r/verify-actual-full-bundle/pebble-blood"
python fast_integrated_public_gate.py --bundle "$b" --report "$r/featurefinal-public-gate.json" >featurefinal-public-gate.log 2>&1
python featurefinal_route_public_gate.py >featurefinal-route-public-gate.log 2>&1
python fast_status_cache_gate.py --bundle "$b" --report "$r/featurefinal-status-cache-gate.json" >featurefinal-status-cache-gate.log 2>&1
python fast_status_hostile.py "$b" "$r/featurefinal-status-hostile.json" >featurefinal-status-hostile.log 2>&1
python fast_restore_recovery_gate.py --fast-bundle "$b" --report "$r/featurefinal-restore-kill.json" >featurefinal-restore-kill.log 2>&1
python fast_restore_hostile.py "$b" "$r/featurefinal-restore-hostile.json" >featurefinal-restore-hostile.log 2>&1
python fast_restore_pin_extended_hostile.py "$b" "$r/featurefinal-restore-extended-hostile.json" >featurefinal-restore-extended-hostile.log 2>&1
python fast_add_hostile.py "$b/pebble-native-add" "$r/featurefinal-add-hostile.json" >featurefinal-add-hostile.log 2>&1
python fast_add_recovery_gate.py --fast "$b/pebble-native-add" --fast-codec "$b/pv2-codec" --report "$r/featurefinal-add-kill.json" >featurefinal-add-kill.log 2>&1
python fast_commit_recovery_gate.py --fast "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --report "$r/featurefinal-commit-kill.json" >featurefinal-commit-kill.log 2>&1
python fast_audit_gate.py "$b/pv2-codec" "$r/featurefinal-audit-gate.json" >featurefinal-audit-gate.log 2>&1
python fast_delete_gate.py --fast-init "$b/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --strict "$strict" --report "$r/featurefinal-delete-gate.json" >featurefinal-delete-gate.log 2>&1
python fast_bootstrap_large_record_gate.py --fast-init "$b/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --strict "$strict" --report "$r/featurefinal-bootstrap-gate.json" >featurefinal-bootstrap-gate.log 2>&1
for p in public-gate route-public-gate status-cache-gate status-hostile restore-kill restore-hostile restore-extended-hostile add-hostile add-kill commit-kill audit-gate delete-gate bootstrap-gate;do tail -1 "featurefinal-$p.log";done
# Extra integrated marker feature and retained inventory gates. Legacy helper
# is exact previously verified binary; source remained unchanged.
cp "$r/verify-actual-full-bundle/pebble-singlerestore" "$b/"
python fast_old_inventory_hostile_gate.py --fast-init "$b/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --strict "$strict" --report featurefinal-old-hostile.json >featurefinal-old-hostile.log 2>&1
python fast_append_pins_hostile_gate.py --fast-init "$b/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --strict "$strict" --report featurefinal-new-hostile.json >featurefinal-new-hostile.log 2>&1
python nextdog_root_restore_gate.py --bundle "$b" --report featurefinal-root-restore.json >featurefinal-root-restore.log 2>&1
python nextdog_work_diff_gate.py --bundle "$b" --report featurefinal-work-diff.json >featurefinal-work-diff.log 2>&1
for p in old-hostile new-hostile root-restore work-diff;do tail -1 "featurefinal-$p.log";done
