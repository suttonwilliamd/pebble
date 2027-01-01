#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd); cd "$r";b="$r/dir-batch-bounded-bundle";strict="$r/verify-actual-full-bundle/pebble-blood"
python fast_integrated_public_gate.py --bundle "$b" --report "$r/dir-batch-bounded-public-gate.json" >dir-batch-bounded-public-gate.log 2>&1
python dir-batch-bounded_route_public_gate.py >dir-batch-bounded-route-public-gate.log 2>&1
python fast_status_cache_gate.py --bundle "$b" --report "$r/dir-batch-bounded-status-cache-gate.json" >dir-batch-bounded-status-cache-gate.log 2>&1
python fast_status_hostile.py "$b" "$r/dir-batch-bounded-status-hostile.json" >dir-batch-bounded-status-hostile.log 2>&1
python fast_restore_recovery_gate.py --fast-bundle "$b" --report "$r/dir-batch-bounded-restore-kill.json" >dir-batch-bounded-restore-kill.log 2>&1
python fast_restore_hostile.py "$b" "$r/dir-batch-bounded-restore-hostile.json" >dir-batch-bounded-restore-hostile.log 2>&1
python fast_restore_pin_extended_hostile.py "$b" "$r/dir-batch-bounded-restore-extended-hostile.json" >dir-batch-bounded-restore-extended-hostile.log 2>&1
python fast_add_hostile.py "$b/pebble-native-add" "$r/dir-batch-bounded-add-hostile.json" >dir-batch-bounded-add-hostile.log 2>&1
python fast_add_recovery_gate.py --fast "$b/pebble-native-add" --fast-codec "$b/pv2-codec" --report "$r/dir-batch-bounded-add-kill.json" >dir-batch-bounded-add-kill.log 2>&1
python fast_commit_recovery_gate.py --fast "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --report "$r/dir-batch-bounded-commit-kill.json" >dir-batch-bounded-commit-kill.log 2>&1
python fast_audit_gate.py "$b/pv2-codec" "$r/dir-batch-bounded-audit-gate.json" >dir-batch-bounded-audit-gate.log 2>&1
python fast_delete_gate.py --fast-init "$b/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --strict "$strict" --report "$r/dir-batch-bounded-delete-gate.json" >dir-batch-bounded-delete-gate.log 2>&1
python fast_bootstrap_large_record_gate.py --fast-init "$b/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --strict "$strict" --report "$r/dir-batch-bounded-v1-bootstrap-gate.json" >dir-batch-bounded-v1-bootstrap-gate.log 2>&1
for p in public-gate route-public-gate status-cache-gate status-hostile restore-kill restore-hostile restore-extended-hostile add-hostile add-kill commit-kill audit-gate delete-gate v1-bootstrap-gate;do tail -1 "dir-batch-bounded-$p.log";done
# Extra integrated marker feature and retained inventory gates. Legacy helper
# is exact previously verified binary; source remained unchanged.
cp "$r/verify-actual-full-bundle/pebble-singlerestore" "$b/"
python fast_old_inventory_hostile_gate.py --fast-init "$b/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --strict "$strict" --report dir-batch-bounded-old-hostile.json >dir-batch-bounded-old-hostile.log 2>&1
python fast_append_pins_hostile_gate.py --fast-init "$b/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --strict "$strict" --report dir-batch-bounded-new-hostile.json >dir-batch-bounded-new-hostile.log 2>&1
python nextdog_root_restore_gate.py --bundle "$b" --report dir-batch-bounded-root-restore.json >dir-batch-bounded-root-restore.log 2>&1
python nextdog_work_diff_gate.py --bundle "$b" --report dir-batch-bounded-work-diff.json >dir-batch-bounded-work-diff.log 2>&1
for p in old-hostile new-hostile root-restore work-diff;do tail -1 "dir-batch-bounded-$p.log";done
