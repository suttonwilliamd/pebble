#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
for i in $(seq 1 240);do
 if grep -q '^PASS 18 ' grouped-graph-lab-first16.log && grep -q '^PASS 18 ' grouped-graph-lab-edit16.log && grep -q '^PASS 18 ' grouped-graph-lab-long1.log 2>/dev/null;then break;fi
 sleep 5
done
for c in first16 edit16 long1;do grep -q '^PASS 18 ' "grouped-graph-lab-$c.log";done
./build-parallel-sha-lab.sh > parallel-sha-lab-build.log 2>&1
python parallel_sha_lab_race.py > parallel-sha-lab-race.log 2>&1
