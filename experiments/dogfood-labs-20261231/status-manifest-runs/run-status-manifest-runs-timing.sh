#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r";t="$r/../pebble-toolchain-dec30"
for layout in flat nested;do
 taskset -c 2 python status_manifest_many_race.py --approved-timing --count 1000 --edit-mode single --layout "$layout" --pairs 6 --base "$r/dir-batch-bounded-bundle/pebble-blood" --candidate "$r/status-manifest-runs-bundle/pebble-blood" --audit-dir "$t/add-audit" --go-reader "$t/go-verified-reader" --report "status-manifest-runs-$layout.json" > "status-manifest-runs-$layout.log" 2>&1
done
