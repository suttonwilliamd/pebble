#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
./build-transition-runs.sh > transition-runs-build.log 2>&1
for case in first16 edit16 long1; do
 taskset -c 2 python transition_runs_large_race.py --case "$case" --pairs 6 --report "transition-runs-$case.json" > "transition-runs-$case.log" 2>&1
done
