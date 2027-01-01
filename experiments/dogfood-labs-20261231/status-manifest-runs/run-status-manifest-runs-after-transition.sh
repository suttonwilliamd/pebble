#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r";t="$r/../pebble-toolchain-dec30"
for i in $(seq 1 240); do
 if [[ -f transition-runs-long1.log ]] && grep -q '^PASS 18 matched verified end-to-end workflows' transition-runs-long1.log; then
  ./build-status-manifest-runs.sh > status-manifest-runs-build.log 2>&1
  for layout in flat nested;do
   taskset -c 2 python status_manifest_many_race.py --approved-timing --count 1000 --edit-mode single --layout "$layout" --pairs 6 --base "$r/dir-batch-bounded-bundle/pebble-blood" --candidate "$r/status-manifest-runs-bundle/pebble-blood" --audit-dir "$t/add-audit" --go-reader "$t/go-verified-reader" --report "status-manifest-runs-$layout.json" > "status-manifest-runs-$layout.log" 2>&1
  done
  exit 0
 fi
 if grep -q 'Traceback (most recent call last)' transition-runs-edit16.log transition-runs-long1.log 2>/dev/null;then exit 1;fi
 sleep 5
done
exit 2
