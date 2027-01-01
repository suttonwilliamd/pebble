#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r"
./build-status-summary-cache-lab.sh > status-summary-cache-build.log 2>&1
# The separate explicit policy gate is run against this new exact build.
python3 status_summary_policy_gate.py --base "$r/baseline-bundle/pebble-blood" --candidate "$r/status-summary-cache-bundle/pebble-blood" --audit-dir "$r/labs/experiments/ordinary-v2/2026-12-30-add-catalogue-cache" --report summary-cache-original-policy.json > summary-cache-original-policy.log 2>&1
# Wait for current dashboard update to render before starting timed work.
for i in $(seq 1 120);do [[ -s "$r/dashboard/verification-822.json" ]]&&break;sleep 5;done
test -s "$r/dashboard/verification-822.json"
taskset -c 2 python3 status_summary_cache_large_race.py --mib 16 --pairs 5 --report "summary-cache-16m.json" --base "$r/baseline-bundle/pebble-blood" --candidate "$r/status-summary-cache-bundle/pebble-blood" --audit-dir "$r/labs/experiments/ordinary-v2/2026-12-30-add-catalogue-cache" --bootstrap-audit-dir "$r/labs/experiments/ordinary-v2/2026-12-31-fast-dogfood-route" --go-reader "$r/go-verified-reader" > summary-cache-16m.log 2>&1
