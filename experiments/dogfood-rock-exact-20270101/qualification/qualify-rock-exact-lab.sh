#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python rock_exact_integrated_checkout_gate.py > rock-exact-lab-checkout-gate.log 2>&1
python rock_exact_integrated_legacy_checkout_gate.py > rock-exact-lab-legacy-checkout-gate.log 2>&1
python rock_exact_integrated_restore_gate.py > rock-exact-lab-restore-gate.log 2>&1
./qualify-rock-exact-lab-v2.sh > rock-exact-lab-v2-qualification.log 2>&1
./qualify-rock-exact-lab-v1.sh > rock-exact-lab-v1-qualification.log 2>&1
