#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd); cd "$r";b="$r/expansion-index-bundle";strict="$r/verify-actual-full-bundle/pebble-blood"
python fast_integrated_public_gate.py --bundle "$b" --report "$r/expansion-index-public-gate.json" >expansion-index-public-gate.log 2>&1
python expansion-index_route_public_gate.py >expansion-index-route-public-gate.log 2>&1
python fast_status_cache_gate.py --bundle "$b" --report "$r/expansion-index-status-cache-gate.json" >expansion-index-status-cache-gate.log 2>&1
python fast_status_hostile.py "$b" "$r/expansion-index-status-hostile.json" >expansion-index-status-hostile.log 2>&1
python fast_restore_recovery_gate.py --fast-bundle "$b" --report "$r/expansion-index-restore-kill.json" >expansion-index-restore-kill.log 2>&1
python fast_restore_hostile.py "$b" "$r/expansion-index-restore-hostile.json" >expansion-index-restore-hostile.log 2>&1
python fast_restore_pin_extended_hostile.py "$b" "$r/expansion-index-restore-extended-hostile.json" >expansion-index-restore-extended-hostile.log 2>&1
python fast_add_hostile.py "$b/pebble-native-add" "$r/expansion-index-add-hostile.json" >expansion-index-add-hostile.log 2>&1
python fast_add_recovery_gate.py --fast "$b/pebble-native-add" --fast-codec "$b/pv2-codec" --report "$r/expansion-index-add-kill.json" >expansion-index-add-kill.log 2>&1
python fast_commit_recovery_gate.py --fast "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --report "$r/expansion-index-commit-kill.json" >expansion-index-commit-kill.log 2>&1
python fast_audit_gate.py "$b/pv2-codec" "$r/expansion-index-audit-gate.json" >expansion-index-audit-gate.log 2>&1
python fast_delete_gate.py --fast-init "$b/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --strict "$strict" --report "$r/expansion-index-delete-gate.json" >expansion-index-delete-gate.log 2>&1
python fast_bootstrap_large_record_gate.py --fast-init "$b/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --strict "$strict" --report "$r/expansion-index-v1-bootstrap-gate.json" >expansion-index-v1-bootstrap-gate.log 2>&1
for p in public-gate route-public-gate status-cache-gate status-hostile restore-kill restore-hostile restore-extended-hostile add-hostile add-kill commit-kill audit-gate delete-gate v1-bootstrap-gate;do tail -1 "expansion-index-$p.log";done
# Extra integrated marker feature and retained inventory gates. Legacy helper
# is exact previously verified binary; source remained unchanged.
cp "$r/verify-actual-full-bundle/pebble-singlerestore" "$b/"
python fast_old_inventory_hostile_gate.py --fast-init "$b/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --strict "$strict" --report expansion-index-old-hostile.json >expansion-index-old-hostile.log 2>&1
python fast_append_pins_hostile_gate.py --fast-init "$b/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --strict "$strict" --report expansion-index-new-hostile.json >expansion-index-new-hostile.log 2>&1
python nextdog_root_restore_gate.py --bundle "$b" --report expansion-index-root-restore.json >expansion-index-root-restore.log 2>&1
python nextdog_work_diff_gate.py --bundle "$b" --report expansion-index-work-diff.json >expansion-index-work-diff.log 2>&1
for p in old-hostile new-hostile root-restore work-diff;do tail -1 "expansion-index-$p.log";done
