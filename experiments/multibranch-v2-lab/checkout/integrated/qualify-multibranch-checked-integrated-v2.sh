#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r"; b="$r/multibranch-checked-integrated-bundle"; strict="$r/verify-actual-full-bundle/pebble-blood"
for kind in init create route read switch;do
 python "multibranch_checked_integrated_${kind}_gate.py" > "multibranch-checked-integrated-${kind}-gate.log" 2>&1
 tail -1 "multibranch-checked-integrated-${kind}-gate.log"
done
python multibranch_add_recovery_gate.py --fast "$b/pebble-native-add" --fast-codec "$b/pv2-codec" --report multibranch-checked-integrated-add-recovery.json > multibranch-checked-integrated-add-recovery.log 2>&1
python multibranch_commit_recovery_gate.py --fast "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --report multibranch-checked-integrated-commit-recovery.json > multibranch-checked-integrated-commit-recovery.log 2>&1
python multibranch_bootstrap_gate.py --fast-init "$b/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --strict "$strict" --report multibranch-checked-integrated-bootstrap-gate.json > multibranch-checked-integrated-bootstrap-gate.log 2>&1
for f in add-recovery commit-recovery bootstrap-gate;do tail -1 "multibranch-checked-integrated-$f.log";done
