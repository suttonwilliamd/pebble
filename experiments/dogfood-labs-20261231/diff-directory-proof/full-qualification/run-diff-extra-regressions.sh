#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r"
# Audit and portable-dir tests are correctness checks, not timed benchmarks.
taskset -c 1 python3 recreated-audit-policy-gate.py --source pebble-toolchain-dec30/add-audit/result-long1-reader-verified/source --strict strict-qualification-bundle/pv2-codec --candidate diff-dir-full-bundle/pv2-codec --report recreated-audit-policy.json > recreated-audit-policy.log 2>&1
(cd diff-dir-qualification && taskset -c 1 python3 dir_bounded_hostile_gate.py >dir-batch-bounded-hostile-gate.log 2>&1)
