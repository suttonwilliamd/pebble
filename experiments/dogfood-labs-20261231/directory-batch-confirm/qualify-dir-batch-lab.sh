#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python dir_batch_integrated_checkout_gate.py > dir-batch-lab-checkout-gate.log 2>&1
python dir_batch_integrated_legacy_checkout_gate.py > dir-batch-lab-legacy-checkout-gate.log 2>&1
python dir_batch_integrated_restore_gate.py > dir-batch-lab-restore-gate.log 2>&1
./qualify-dir-batch-lab-v2.sh > dir-batch-lab-v2-qualification.log 2>&1
./qualify-dir-batch-lab-v1.sh > dir-batch-lab-v1-qualification.log 2>&1
