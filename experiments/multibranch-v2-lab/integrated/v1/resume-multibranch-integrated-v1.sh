#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd); cd "$r";b="$r/multibranch-integrated-bundle";strict="$r/verify-actual-full-bundle/pebble-blood"
python fast_bootstrap_large_record_gate.py --fast-init "$b/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --strict "$strict" --report "$r/multibranch-integrated-v1-bootstrap-gate.json" >multibranch-integrated-v1-bootstrap-gate.log 2>&1
for p in public-gate route-public-gate status-cache-gate status-hostile restore-kill restore-hostile restore-extended-hostile add-hostile add-kill commit-kill audit-gate delete-gate v1-bootstrap-gate;do tail -1 "multibranch-integrated-$p.log";done
# Extra integrated marker feature and retained inventory gates. Legacy helper
# is exact previously verified binary; source remained unchanged.
cp "$r/verify-actual-full-bundle/pebble-singlerestore" "$b/"
python fast_old_inventory_hostile_gate.py --fast-init "$b/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --strict "$strict" --report multibranch-integrated-old-hostile.json >multibranch-integrated-old-hostile.log 2>&1
python fast_append_pins_hostile_gate.py --fast-init "$b/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --strict "$strict" --report multibranch-integrated-new-hostile.json >multibranch-integrated-new-hostile.log 2>&1
python nextdog_root_restore_gate.py --bundle "$b" --report multibranch-integrated-root-restore.json >multibranch-integrated-root-restore.log 2>&1
python nextdog_work_diff_gate.py --bundle "$b" --report multibranch-integrated-work-diff.json >multibranch-integrated-work-diff.log 2>&1
for p in old-hostile new-hostile root-restore work-diff;do tail -1 "multibranch-integrated-$p.log";done
