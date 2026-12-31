#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")";r="$PWD";b="$r/nextdog-bundle";prior="$r/nextdog-featureonly-bundle"
# Public helper, explicit init and codec unchanged for actual timed writes;
# old and new ADD/COMMIT separately compiled from exact source variants.
for f in pebble-blood pebble-repo pv2-codec pebble-inspect pebble-diff-log pebble-nestedrestore pebble-singlerestore;do cp "$b/$f" "$prior/";done
for case in default16 long1;do
 python inventory_ablation_existing_two_pair.py --case "$case" --fast-add "$b/pebble-native-add" --prior-add "$prior/pebble-native-add" --fast-commit "$b/pebble-native-commit" --prior-commit "$prior/pebble-native-commit" --fast-codec "$b/pv2-codec" --pairs 6 --report "inventory-ablation-existing-$case.json" >"inventory-ablation-existing-$case.log" 2>&1
done
for case in default16 small1;do
 python inventory_ablation_first_two_pair.py --case "$case" --report "inventory-ablation-first-$case.json" >"inventory-ablation-first-$case.log" 2>&1
done
