#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r"
for i in $(seq 1 240);do
 if [[ -f recovered-status-hostile.log ]] && grep -q '^PASS [0-9].*actual threshold and hostile status groups' recovered-status-hostile.log;then
   ./build-status-summary-lab.sh > status-summary-build.log 2>&1
   python3 status_summary_policy_gate.py --base "$r/baseline-bundle/pebble-blood" --candidate "$r/status-summary-bundle/pebble-blood" --audit-dir "$r/labs/experiments/ordinary-v2/2026-12-30-add-catalogue-cache" --report summary-policy-gate.json > summary-policy-gate.log 2>&1
   for i in $(seq 1 240);do [[ -s "$r/dashboard/verification.json" ]] && break; sleep 5; done
   test -s "$r/dashboard/verification.json"
   for mib in 1 16;do
    taskset -c 2 python3 status_summary_large_race.py --mib "$mib" --pairs 6 --report "summary-${mib}m.json" --base "$r/baseline-bundle/pebble-blood" --candidate "$r/status-summary-bundle/pebble-blood" --audit-dir "$r/labs/experiments/ordinary-v2/2026-12-30-add-catalogue-cache" --bootstrap-audit-dir "$r/labs/experiments/ordinary-v2/2026-12-31-fast-dogfood-route" --go-reader "$r/go-audit" > "summary-${mib}m.log" 2>&1
   done
   exit 0
 fi
 if grep -q 'Traceback (most recent call last)' recovered-status-hostile.log status-nested.log 2>/dev/null;then exit 1;fi
 sleep 5
done
exit 2
