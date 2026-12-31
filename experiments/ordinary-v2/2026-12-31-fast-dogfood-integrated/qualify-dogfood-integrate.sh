#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd); cd "$r";b="$r/integrated-bundle";strict="$r/verify-actual-full-bundle/pebble-blood"
python fast_integrated_public_gate.py --bundle "$b" --report "$r/integrated-public-gate.json" >integrated-public-gate.log 2>&1
python integrated_route_public_gate.py >integrated-route-public-gate.log 2>&1
python fast_status_cache_gate.py --bundle "$b" --report "$r/integrated-status-cache-gate.json" >integrated-status-cache-gate.log 2>&1
python fast_status_hostile.py "$b" "$r/integrated-status-hostile.json" >integrated-status-hostile.log 2>&1
python fast_restore_recovery_gate.py --fast-bundle "$b" --report "$r/integrated-restore-kill.json" >integrated-restore-kill.log 2>&1
python fast_restore_hostile.py "$b" "$r/integrated-restore-hostile.json" >integrated-restore-hostile.log 2>&1
python fast_restore_pin_extended_hostile.py "$b" "$r/integrated-restore-extended-hostile.json" >integrated-restore-extended-hostile.log 2>&1
python fast_add_hostile.py "$b/pebble-native-add" "$r/integrated-add-hostile.json" >integrated-add-hostile.log 2>&1
python fast_add_recovery_gate.py --fast "$b/pebble-native-add" --fast-codec "$b/pv2-codec" --report "$r/integrated-add-kill.json" >integrated-add-kill.log 2>&1
python fast_commit_recovery_gate.py --fast "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --report "$r/integrated-commit-kill.json" >integrated-commit-kill.log 2>&1
python fast_audit_gate.py "$b/pv2-codec" "$r/integrated-audit-gate.json" >integrated-audit-gate.log 2>&1
python fast_delete_gate.py --fast-init "$b/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --strict "$strict" --report "$r/integrated-delete-gate.json" >integrated-delete-gate.log 2>&1
python fast_bootstrap_large_record_gate.py --fast-init "$b/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --strict "$strict" --report "$r/integrated-bootstrap-gate.json" >integrated-bootstrap-gate.log 2>&1
for p in public-gate route-public-gate status-cache-gate status-hostile restore-kill restore-hostile restore-extended-hostile add-hostile add-kill commit-kill audit-gate delete-gate bootstrap-gate;do tail -1 "integrated-$p.log";done
