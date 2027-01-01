#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r"
for i in $(seq 1 240);do
 if [[ -f summary-cache-16m.log ]] && grep -q '^PASS 50 exact healthy-worktree summary cache status comparisons' summary-cache-16m.log;then
  python3 status_summary_cache_policy_gate.py --base "$r/baseline-bundle/pebble-blood" --candidate "$r/status-summary-cache-bundle/pebble-blood" --audit-dir "$r/labs/experiments/ordinary-v2/2026-12-30-add-catalogue-cache" --report summary-cache-policy.json > summary-cache-policy.log 2>&1
  exit 0
 fi
 if grep -q 'Traceback (most recent call last)' summary-cache-16m.log 2>/dev/null;then exit 1;fi
 sleep 5
done
exit 2
