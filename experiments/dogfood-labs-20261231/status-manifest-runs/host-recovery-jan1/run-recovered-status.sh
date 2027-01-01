#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r"
for i in $(seq 1 240);do
 if [[ -x "$r/status-bundle/pebble-inspect" && -x "$r/go-audit" && -s "$r/status-build.log" ]] && grep -q 'ok: built' status-build.log;then
  # Smoke exact qualified base after restoration; no user repositories.
  bash labs/experiments/dogfood-labs-20261231/dogfood-start/dogfood-smoke-b27420b.sh baseline-bundle > recovered-smoke.log 2>&1
  python="$r/status/experiments/dogfood-labs-20261231/status-manifest-runs/status_manifest_many_race.py"
  audit="$r/labs/experiments/ordinary-v2/2026-12-30-add-catalogue-cache"
  for layout in flat nested;do
   taskset -c 2 python3 "$python" --approved-timing --count 1000 --edit-mode single --layout "$layout" --pairs 6 --base "$r/baseline-bundle/pebble-blood" --candidate "$r/status-bundle/pebble-blood" --audit-dir "$audit" --go-reader "$r/go-audit" --report "$r/status-$layout.json" > "$r/status-$layout.log" 2>&1
  done
  exit 0
 fi
 if grep -qE 'error:|failed to build' baseline-build.log status-build.log 2>/dev/null;then exit 1;fi
 sleep 5
done
exit 2
