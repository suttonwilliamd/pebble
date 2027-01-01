#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python sealed_snapshot_integrated_checkout_gate.py > sealed-snapshot-checkout-gate.log 2>&1
python sealed_snapshot_integrated_legacy_checkout_gate.py > sealed-snapshot-legacy-checkout-gate.log 2>&1
python sealed_snapshot_integrated_restore_gate.py > sealed-snapshot-restore-gate.log 2>&1
./qualify-sealed-snapshot-v2.sh > sealed-snapshot-v2-qualification.log 2>&1
./qualify-sealed-snapshot-v1.sh > sealed-snapshot-v1-qualification.log 2>&1
