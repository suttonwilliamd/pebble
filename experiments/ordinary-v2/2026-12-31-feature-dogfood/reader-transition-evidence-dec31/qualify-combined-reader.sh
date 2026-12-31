#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")";r="$PWD";base="$r/integrated-bundle";b="$r/integrated-combined-reader-bundle";strict="$r/verify-actual-full-bundle/pebble-blood";label=combined
python fast_old_inventory_hostile_gate.py --fast-init "$base/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$base/pv2-codec" --strict "$strict" --report "$label-old-hostile.json" >"$label-old-hostile.log" 2>&1
python fast_append_pins_hostile_gate.py --fast-init "$base/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$base/pv2-codec" --strict "$strict" --report "$label-new-hostile.json" >"$label-new-hostile.log" 2>&1
python fast_add_hostile.py "$b/pebble-native-add" "$r/$label-add-hostile.json" >"$label-add-hostile.log" 2>&1
python fast_add_recovery_gate.py --fast "$b/pebble-native-add" --fast-codec "$base/pv2-codec" --report "$label-add-kill.json" >"$label-add-kill.log" 2>&1
python fast_commit_recovery_gate.py --fast "$b/pebble-native-commit" --fast-codec "$base/pv2-codec" --report "$label-commit-kill.json" >"$label-commit-kill.log" 2>&1
python fast_delete_gate.py --fast-init "$base/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$base/pv2-codec" --strict "$strict" --report "$label-delete.json" >"$label-delete.log" 2>&1
python fast_bootstrap_large_record_gate.py --fast-init "$base/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$base/pv2-codec" --strict "$strict" --report "$label-bootstrap.json" >"$label-bootstrap.log" 2>&1
for f in combined-{old-hostile,new-hostile,add-hostile,add-kill,commit-kill,delete,bootstrap}.log;do tail -1 "$f";done
for case in default16 long1;do
 python fast_reader_transition_five_pair.py --case "$case" --fast-add "$b/pebble-native-add" --prior-add "$base/pebble-native-add" --fast-commit "$b/pebble-native-commit" --prior-commit "$base/pebble-native-commit" --fast-codec "$base/pv2-codec" --pairs 5 --report "$label-transition-$case.json" >"$label-transition-$case.log" 2>&1
done
