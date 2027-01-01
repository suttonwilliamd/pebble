#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r"; b="$r/dir-batch-bounded-bundle"; strict="$r/verify-actual-full-bundle/pebble-blood"
for kind in init create route read switch;do
 python "dir_bounded_integrated_${kind}_gate.py" > "dir-batch-bounded-${kind}-gate.log" 2>&1
 tail -1 "dir-batch-bounded-${kind}-gate.log"
done
python multibranch_add_recovery_gate.py --fast "$b/pebble-native-add" --fast-codec "$b/pv2-codec" --report dir-batch-bounded-add-recovery.json > dir-batch-bounded-add-recovery.log 2>&1
python multibranch_commit_recovery_gate.py --fast "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --report dir-batch-bounded-commit-recovery.json > dir-batch-bounded-commit-recovery.log 2>&1
python multibranch_bootstrap_gate.py --fast-init "$b/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$b/pv2-codec" --strict "$strict" --report dir-batch-bounded-bootstrap-gate.json > dir-batch-bounded-bootstrap-gate.log 2>&1
for f in add-recovery commit-recovery bootstrap-gate;do tail -1 "dir-batch-bounded-$f.log";done
