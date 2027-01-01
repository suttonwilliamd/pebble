#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r"
for i in $(seq 1 1800);do
 if grep -q '^PASS 90 exact ordinary read timing samples' dirty-dir128-full-read-edit16.log 2>/dev/null;then break;fi
 if grep -q '^Traceback\|^AssertionError\|^FAIL ' dirty-dir128-full-read-{long1,edit16}.log 2>/dev/null;then exit 1;fi
 sleep 2
done
grep -q '^PASS 90 exact ordinary read timing samples' dirty-dir128-full-read-edit16.log
# Run the exact same actual source write cases regardless of minor read noise:
# useful direct benchmark between guarded and full candidate; no adoption implied.
bash run-real-source-write-cap128-control.sh
