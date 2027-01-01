#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r"
b="$r/studio-proof-reuse-bundle"
taskset -c 2 python3 test-studio-fast-review.py --base diff-dir-full-bundle --candidate "$b" --go go-verified-reader --interposer dirty-nested-fallback-mutate.so --report studio-proof-reuse-policy.json >studio-proof-reuse-policy.log 2>&1
taskset -c 2 python3 test-studio-proof-late.py studio-fast-final-bundle "$b" real-seed-playground studio-late-pack-mutate.so studio-proof-reuse-late.json >studio-proof-reuse-late.log 2>&1
taskset -c 2 python3 test-studio-fast-real.py "$b" real-seed-playground studio-proof-reuse-real.json >studio-proof-reuse-real.log 2>&1
taskset -c 2 python3 recreated-audit-policy-gate.py --source "$r/pebble-toolchain-dec30/add-audit/result-long1-reader-verified/source" --strict "$r/strict-qualification-bundle/pv2-codec" --candidate "$b/pv2-codec" --report studio-proof-reuse-audit.json >studio-proof-reuse-audit.log 2>&1
taskset -c 2 python3 benchmark-studio-proof-reuse.py --base studio-fast-final-bundle --candidate "$b" --seed real-seed-playground --report studio-proof-reuse-benchmark.json --pairs 6 --interposer all-dirty-diff-profile.so >studio-proof-reuse-benchmark.log 2>&1
