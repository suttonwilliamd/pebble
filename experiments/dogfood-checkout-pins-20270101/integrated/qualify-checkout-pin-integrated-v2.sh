#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r"; b="$r/checkout-pin-integrated-bundle"; strict="$r/verify-actual-full-bundle/pebble-blood"
for kind in init create route read switch;do
 python "checkout_pin_integrated_${kind}_gate.py" > "checkout-pin-integrated-${kind}-gate.log" 2>&1
 tail -1 "checkout-pin-integrated-${kind}-gate.log"
done
python multibranch_add_recovery_gate.py --fast "$b/pebble-native-add" --fast-codec "$b/pv2-codec" --report checkout-pin-integrated-add-recovery.json > checkout-pin-integrated-add-recovery.log 2>&1
python multibranch_commit_recovery_gate.py --fast "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --report checkout-pin-integrated-commit-recovery.json > checkout-pin-integrated-commit-recovery.log 2>&1
python multibranch_bootstrap_gate.py --fast-init "$b/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --strict "$strict" --report checkout-pin-integrated-bootstrap-gate.json > checkout-pin-integrated-bootstrap-gate.log 2>&1
for f in add-recovery commit-recovery bootstrap-gate;do tail -1 "checkout-pin-integrated-$f.log";done
