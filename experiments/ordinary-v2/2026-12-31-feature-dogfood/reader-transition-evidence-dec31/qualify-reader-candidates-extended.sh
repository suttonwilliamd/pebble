#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
r="$PWD";base="$r/integrated-bundle";strict="$r/verify-actual-full-bundle/pebble-blood"
for row in 'inventory inventory-extend' 'touch touched-transition';do
 read -r label candidate <<< "$row"; b="$r/integrated-$candidate-bundle"
 for entry in old-hostile new-hostile add-hostile add-kill commit-kill;do grep -q '^PASS' "$label-$entry.log";done
 python fast_delete_gate.py --fast-init "$base/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$base/pv2-codec" --strict "$strict" --report "$label-delete.json" >"$label-delete.log" 2>&1
 python fast_bootstrap_large_record_gate.py --fast-init "$base/pebble-repo" --fast-add "$b/pebble-native-add" --fast-commit "$b/pebble-native-commit" --fast-codec "$base/pv2-codec" --strict "$strict" --report "$label-bootstrap.json" >"$label-bootstrap.log" 2>&1
done
python fast_reader_transition_trace.py >reader-transition-trace.log 2>&1
for row in 'inventory inventory-extend' 'touch touched-transition';do
 read -r label candidate <<< "$row";b="$r/integrated-$candidate-bundle"
 for case in default16 long1;do
  python fast_reader_transition_five_pair.py --case "$case" --fast-add "$b/pebble-native-add" --prior-add "$base/pebble-native-add" --fast-commit "$b/pebble-native-commit" --prior-commit "$base/pebble-native-commit" --fast-codec "$base/pv2-codec" --pairs 5 --report "$label-transition-$case.json" >"$label-transition-$case.log" 2>&1
 done
done
