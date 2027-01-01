#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r"; b="$r/expansion-index-bundle"; strict="$r/verify-actual-full-bundle/pebble-blood"
for kind in init create route read switch;do
 python "expansion_index_integrated_${kind}_gate.py" > "expansion-index-${kind}-gate.log" 2>&1
 tail -1 "expansion-index-${kind}-gate.log"
done
python multibranch_add_recovery_gate.py --fast "$b/pebble-native-add" --fast-codec "$b/pv2-codec" --report expansion-index-add-recovery.json > expansion-index-add-recovery.log 2>&1
python multibranch_commit_recovery_gate.py --fast "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --report expansion-index-commit-recovery.json > expansion-index-commit-recovery.log 2>&1
python multibranch_bootstrap_gate.py --fast-init "$b/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --strict "$strict" --report expansion-index-bootstrap-gate.json > expansion-index-bootstrap-gate.log 2>&1
for f in add-recovery commit-recovery bootstrap-gate;do tail -1 "expansion-index-$f.log";done
