#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")";r="$PWD";b="$r/nextdog-bundle";base="$r/integrated-bundle"
for f in public-gate route-public-gate status-cache-gate status-hostile restore-kill restore-hostile restore-extended-hostile add-hostile add-kill commit-kill audit-gate delete-gate bootstrap-gate old-hostile new-hostile root-restore work-diff;do grep -q '^PASS' "nextdog-$f.log";done
# Same-host serial measurements. No heavy builds or other timed work while active.
for case in default16 long1;do
 python fast_reader_transition_five_pair.py --case "$case" --fast-add "$b/pebble-native-add" --prior-add "$base/pebble-native-add" --fast-commit "$b/pebble-native-commit" --prior-commit "$base/pebble-native-commit" --fast-codec "$b/pv2-codec" --pairs 5 --report "nextdog-transition-$case.json" >"nextdog-transition-$case.log" 2>&1
done
for case in default16 small1;do
 python nextdog_bootstrap_five_pair.py --case "$case" --report "nextdog-first-$case.json" >"nextdog-first-$case.log" 2>&1
done
for case in default16 long1;do
 python fast_show_four_pair.py --case "$case" --leaf src/file000.py --bundle "$b" --report "nextdog-show-$case.json" >"nextdog-show-$case.log" 2>&1
 python fast_work_diff_four_pair.py --case "$case" --bundle "$b" --report "nextdog-diff-$case.json" >"nextdog-diff-$case.log" 2>&1
done
