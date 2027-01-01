#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
for i in $(seq 1 240); do
 if [[ -f sealed-snapshot-long1.log ]] && grep -q '^PASS 18 matched verified end-to-end workflows' sealed-snapshot-long1.log; then
  python sealed_snapshot_kill_gate.py --fast sealed-snapshot-bundle/pebble-blood --fast-codec sealed-snapshot-bundle/pv2-codec --report sealed-snapshot-explicit-kill.json > sealed-snapshot-explicit-kill.log 2>&1
  exit 0
 fi
 if grep -q 'Traceback (most recent call last)' sealed-snapshot-edit16.log sealed-snapshot-long1.log 2>/dev/null; then exit 1; fi
 sleep 5
done
exit 2
