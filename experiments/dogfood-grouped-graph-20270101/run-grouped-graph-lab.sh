#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r";t="$r/../pebble-toolchain-dec30"
for i in $(seq 1 240);do
 if grep -q '^PASS 18 ' memory-spool-lab-first16.log && grep -q '^PASS 18 ' memory-spool-lab-edit16.log && grep -q '^PASS 18 ' memory-spool-lab-long1.log 2>/dev/null;then break;fi
 sleep 5
done
for c in first16 edit16 long1;do grep -q '^PASS 18 ' "memory-spool-lab-$c.log";done
# Reclaim only completed generated build caches, binaries/source/verified raw
# evidence are all preserved. No timing overlaps.
test -x "$r/table-writer-lab-bundle/pebble-native-add" && test -x "$r/checkout-pin-integrated-bundle/pebble-native-commit"
rm -rf -- table-writer-lab-cache table-writer-lab-inspection-cache table-writer-lab-diff-log-cache checkout-pin-integrated-cache checkout-pin-integrated-inspection-cache checkout-pin-integrated-diff-log-cache
export PATH="$r/local-bin:$t/blood-home/toolchains/v0.0.26:$t/clang-root/usr/bin:$PATH" LD_LIBRARY_PATH="$t/clang-root/usr/lib/x86_64-linux-gnu" BLOOD_HOME="$t/blood-home" BLOOD_JOBS=2 XDG_CACHE_HOME="$r/rock-exact-lab-cache" BLOOD_NO_VERDICT_CACHE=1
(cd rock-exact-lab-experiment/blood-port && blood test pebble_ingest -k '1280 deterministic' --engine native --offline --release --timeout 180) > rock-exact-deterministic-tests.log 2>&1
grep -q 'passed=1 failed=0' rock-exact-deterministic-tests.log
./build-grouped-graph-lab.sh > grouped-graph-lab-build.log 2>&1
for c in first16 edit16 long1;do python grouped_graph_lab_race.py --case "$c" --pairs 6 --report "grouped-graph-lab-$c.json" > "grouped-graph-lab-$c.log" 2>&1;done
