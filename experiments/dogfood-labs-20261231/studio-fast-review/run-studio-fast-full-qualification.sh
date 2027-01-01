#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r"
for i in $(seq 1 450);do
 if grep -qE '^[0-9a-f]{64}  pv2-codec$' studio-fast-full-build.log 2>/dev/null;then break;fi
 if grep -q '^error:\|\[check\] rejected' studio-fast-full-build.log 2>/dev/null;then exit 1;fi
 sleep 2
done
grep -qE '^[0-9a-f]{64}  pv2-codec$' studio-fast-full-build.log
test "$(grep -c 'same as isolated studio bundle$' studio-fast-full-build.log)" -eq 10
b="$r/studio-fast-full-bundle"
taskset -c 2 python3 test-studio-fast-review.py --base diff-dir-full-bundle --candidate "$b" --go go-verified-reader --interposer dirty-nested-fallback-mutate.so --report studio-fast-full-policy.json >studio-fast-full-policy.log 2>&1
taskset -c 2 python3 test-playground-branch.py "$b" >studio-fast-full-branch.log 2>&1
taskset -c 2 python3 test-studio-fast-real.py "$b" real-seed-playground studio-fast-full-real.json >studio-fast-full-real.log 2>&1
taskset -c 2 bash labs/experiments/dogfood-labs-20261231/dogfood-start/dogfood-smoke-b27420b.sh "$b" >studio-fast-full-smoke.log 2>&1
taskset -c 2 python3 recreated-audit-policy-gate.py --source "$r/pebble-toolchain-dec30/add-audit/result-long1-reader-verified/source" --strict "$r/strict-qualification-bundle/pv2-codec" --candidate "$b/pv2-codec" --report studio-fast-full-recreated-audit.json >studio-fast-full-recreated-audit.log 2>&1
echo 'PASS full Studio candidate qualification'
