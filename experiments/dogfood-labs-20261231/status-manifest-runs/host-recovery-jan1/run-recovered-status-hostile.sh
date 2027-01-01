#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r"
for i in $(seq 1 240);do
 if [[ -f status-nested.log ]] && grep -q '^PASS 36 verified paired many-file status workflows' status-nested.log;then
   python3 recovered-status-hostile.py --base "$r/baseline-bundle/pebble-blood" --candidate "$r/status-bundle/pebble-blood" --audit-dir "$r/labs/experiments/ordinary-v2/2026-12-30-add-catalogue-cache" --report recovered-status-hostile.json > recovered-status-hostile.log 2>&1
   exit 0
 fi
 if grep -q 'Traceback (most recent call last)' status-flat.log status-nested.log 2>/dev/null;then exit 1;fi
 sleep 5
done
exit 2
