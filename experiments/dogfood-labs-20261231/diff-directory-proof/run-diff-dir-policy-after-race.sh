#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r"
for i in $(seq 1 600);do
 if grep -q '^PASS 36 exact many-file DIFF timings' diff-dir-nested.log 2>/dev/null;then break;fi
 if grep -q '^Traceback' diff-dir-flat.log diff-dir-nested.log 2>/dev/null;then exit 1;fi
 sleep 3
done
grep -q '^PASS 36 exact many-file DIFF timings' diff-dir-nested.log
cc -O2 -shared -fPIC diff_dir_mutate.c -ldl -o diff-dir-mutate.so
taskset -c 2 python3 diff_dir_policy_gate.py --base baseline-bundle/pebble-blood --candidate diff-dir-bundle/pebble-blood --audit-dir labs/experiments/ordinary-v2/2026-12-30-add-catalogue-cache --interposer diff-dir-mutate.so --report diff-dir-policy.json >diff-dir-policy.log 2>&1
