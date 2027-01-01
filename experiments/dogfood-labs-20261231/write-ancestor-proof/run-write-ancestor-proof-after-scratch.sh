#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r"
for i in $(seq 1 2400);do
 if grep -q '^PASS 2 actual source ADD/COMMIT diagnostics' write-header-scratch-pack-all-nested.log 2>/dev/null;then break;fi
 if grep -q '^Traceback\|^AssertionError\|^FAIL ' write-header-scratch-real-*.log write-header-scratch-{metadata,pack}-*.log 2>/dev/null;then exit 1;fi
 sleep 2
done
grep -q '^PASS 2 actual source ADD/COMMIT diagnostics' write-header-scratch-pack-all-nested.log
bash build-write-ancestor-proof.sh >write-ancestor-proof-build.log 2>&1
gcc -shared -fPIC -O2 write_ancestor_proof_mutate.c -o write-ancestor-proof-mutate.so -ldl
taskset -c 2 python3 write_ancestor_proof_policy.py --base diff-dir-full-bundle/pebble-blood --candidate write-ancestor-proof-bundle/pebble-blood --audit-dir labs/experiments/ordinary-v2/2026-12-30-add-catalogue-cache --interposer write-ancestor-proof-mutate.so --report write-ancestor-proof-policy.json >write-ancestor-proof-policy.log 2>&1
common=(--approved-timing --source labs --source-ref 77068da349306d72fe6d4d7f5c76f50e782b5dec --base diff-dir-full-bundle/pebble-blood --candidate write-ancestor-proof-bundle/pebble-blood --audit-dir labs/experiments/ordinary-v2/2026-12-30-add-catalogue-cache --go-reader go-verified-reader)
for layout in nested flat;do
 for mode in first all single;do
  taskset -c 2 python3 real_source_write_race.py "${common[@]}" --edit-mode "$mode" --pairs 6 --layout "$layout" --report "write-ancestor-proof-real-$mode-$layout.json" >"write-ancestor-proof-real-$mode-$layout.log" 2>&1
 done
done
for layout in nested flat;do
 taskset -c 2 python3 real_source_write_race.py "${common[@]}" --edit-mode all --pairs 1 --layout "$layout" --interposer all-dirty-diff-profile.so --report "write-ancestor-proof-metadata-all-$layout.json" >"write-ancestor-proof-metadata-all-$layout.log" 2>&1
done
