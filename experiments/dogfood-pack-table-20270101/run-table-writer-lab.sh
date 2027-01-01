#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
for i in $(seq 1 180); do
 if grep -q '^Built pebble-diff-log$' table-writer-lab-build.log && grep -q '  .*table-writer-lab-bundle/pv2-codec$' table-writer-lab-build.log; then break; fi
 sleep 5
done
grep -q '^Built pebble-diff-log$' table-writer-lab-build.log
grep -q '  .*table-writer-lab-bundle/pv2-codec$' table-writer-lab-build.log
for c in first16 edit16 long1; do
 python table_writer_lab_race.py --case "$c" --pairs 6 --report "table-writer-lab-$c.json" > "table-writer-lab-$c.log" 2>&1
done
