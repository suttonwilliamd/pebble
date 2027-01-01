#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r"; b="$r/rock-exact-lab-bundle"; strict="$r/verify-actual-full-bundle/pebble-blood"
for kind in init create route read switch;do
 python "rock_exact_integrated_${kind}_gate.py" > "rock-exact-lab-${kind}-gate.log" 2>&1
 tail -1 "rock-exact-lab-${kind}-gate.log"
done
python multibranch_add_recovery_gate.py --fast "$b/pebble-native-add" --fast-codec "$b/pv2-codec" --report rock-exact-lab-add-recovery.json > rock-exact-lab-add-recovery.log 2>&1
python multibranch_commit_recovery_gate.py --fast "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --report rock-exact-lab-commit-recovery.json > rock-exact-lab-commit-recovery.log 2>&1
python multibranch_bootstrap_gate.py --fast-init "$b/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --strict "$strict" --report rock-exact-lab-bootstrap-gate.json > rock-exact-lab-bootstrap-gate.log 2>&1
for f in add-recovery commit-recovery bootstrap-gate;do tail -1 "rock-exact-lab-$f.log";done
