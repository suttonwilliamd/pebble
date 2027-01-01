#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r"
for i in $(seq 1 450);do
 if grep -qE '^[0-9a-f]{64}  pv2-codec$' write-small-record-build.log 2>/dev/null;then break;fi
 if grep -q '^error:\|\[check\] rejected' write-small-record-build.log 2>/dev/null;then exit 1;fi
 sleep 2
done
grep -qE '^[0-9a-f]{64}  pv2-codec$' write-small-record-build.log
taskset -c 2 python3 write_header_window_policy.py --base diff-dir-full-bundle/pebble-blood --candidate write-small-record-bundle/pebble-blood --audit-dir labs/experiments/ordinary-v2/2026-12-30-add-catalogue-cache --interposer dirty-nested-fallback-mutate.so --report write-small-record-policy.json >write-small-record-policy.log 2>&1
bash run-write-small-record-after-policy.sh
