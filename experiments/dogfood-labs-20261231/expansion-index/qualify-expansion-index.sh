#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python expansion_index_integrated_checkout_gate.py > expansion-index-checkout-gate.log 2>&1
python expansion_index_integrated_legacy_checkout_gate.py > expansion-index-legacy-checkout-gate.log 2>&1
python expansion_index_integrated_restore_gate.py > expansion-index-restore-gate.log 2>&1
./qualify-expansion-index-v2.sh > expansion-index-v2-qualification.log 2>&1
./qualify-expansion-index-v1.sh > expansion-index-v1-qualification.log 2>&1
