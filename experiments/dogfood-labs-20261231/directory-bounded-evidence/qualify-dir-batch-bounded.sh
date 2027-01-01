#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python dir_bounded_integrated_checkout_gate.py > dir-batch-bounded-checkout-gate.log 2>&1
python dir_bounded_integrated_legacy_checkout_gate.py > dir-batch-bounded-legacy-checkout-gate.log 2>&1
python dir_bounded_integrated_restore_gate.py > dir-batch-bounded-restore-gate.log 2>&1
./qualify-dir-batch-bounded-v2.sh > dir-batch-bounded-v2-qualification.log 2>&1
./qualify-dir-batch-bounded-v1.sh > dir-batch-bounded-v1-qualification.log 2>&1
