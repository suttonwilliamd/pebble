#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r"
b="$r/studio-fast-final-bundle"
taskset -c 2 python3 test-studio-fast-review.py --base diff-dir-full-bundle --candidate "$b" --go go-verified-reader --interposer dirty-nested-fallback-mutate.so --report studio-fast-final-policy.json >studio-fast-final-policy.log 2>&1
taskset -c 2 python3 test-playground-branch.py "$b" >studio-fast-final-branch.log 2>&1
taskset -c 2 python3 test-studio-fast-real.py "$b" real-seed-playground studio-fast-final-real.json >studio-fast-final-real.log 2>&1
taskset -c 2 bash labs/experiments/dogfood-labs-20261231/dogfood-start/dogfood-smoke-b27420b.sh "$b" >studio-fast-final-smoke.log 2>&1
taskset -c 2 python3 recreated-audit-policy-gate.py --source "$r/pebble-toolchain-dec30/add-audit/result-long1-reader-verified/source" --strict "$r/strict-qualification-bundle/pv2-codec" --candidate "$b/pv2-codec" --report studio-fast-final-recreated-audit.json >studio-fast-final-recreated-audit.log 2>&1
echo 'PASS full Studio candidate qualification'
