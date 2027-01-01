#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r"
for spec in '1 20 long1' '16 5 edit16';do
 read -r size rev name <<< "$spec"
 taskset -c 2 python3 ordinary_read_race.py --mib "$size" --revisions "$rev" --pairs 5 --report "ordinary-read-$name.json" --base baseline-bundle/pebble-blood --audit-dir labs/experiments/ordinary-v2/2026-12-30-add-catalogue-cache --go-reader go-verified-reader --bootstrap-audit-dir labs/experiments/ordinary-v2/2026-12-31-fast-dogfood-route >"ordinary-read-$name.log" 2>&1
done
