#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
for i in $(seq 1 180);do
 if grep -q '^PASS 18 ' table-writer-lab-first16.log && grep -q '^PASS 18 ' table-writer-lab-edit16.log && grep -q '^PASS 18 ' table-writer-lab-long1.log 2>/dev/null;then break;fi
 sleep 5
done
for c in first16 edit16 long1;do grep -q '^PASS 18 ' "table-writer-lab-$c.log";done
# Do not perturb measured races. Only completed generated caches are reclaimable.
./build-latest-phase.sh > latest-phase-build.log 2>&1
for c in first16 edit16 long1;do
 python latest_phase_race.py --case "$c" --pairs 1 --report "latest-phase-$c.json" > "latest-phase-$c.log" 2>&1
done
