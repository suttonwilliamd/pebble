#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r";t="$r/../pebble-toolchain-dec30"
for i in $(seq 1 240);do
 if grep -q '^PASS 18 ' rock-exact-lab-first16.log && grep -q '^PASS 18 ' rock-exact-lab-edit16.log && grep -q '^PASS 18 ' rock-exact-lab-long1.log 2>/dev/null;then break;fi
 sleep 5
done
for c in first16 edit16 long1;do grep -q '^PASS 18 ' "rock-exact-lab-$c.log";done
export PATH="$r/local-bin:$t/blood-home/toolchains/v0.0.26:$t/clang-root/usr/bin:$PATH" LD_LIBRARY_PATH="$t/clang-root/usr/lib/x86_64-linux-gnu" BLOOD_HOME="$t/blood-home" BLOOD_JOBS=2
export XDG_CACHE_HOME="$r/rock-exact-lab-cache"
(cd rock-exact-lab-experiment/blood-port && blood test pebble_ingest --engine native --offline --trials 1024) > rock-exact-lab-expanded-tests.log 2>&1
./build-memory-spool-lab.sh > memory-spool-lab-build.log 2>&1
export XDG_CACHE_HOME="$r/memory-spool-lab-cache"
(cd memory-spool-lab-experiment/blood-port && blood test pebble_stage_transport --engine native --offline) > memory-spool-lab-native-tests.log 2>&1
for c in first16 edit16 long1;do python memory_spool_lab_race.py --case "$c" --pairs 6 --report "memory-spool-lab-$c.json" > "memory-spool-lab-$c.log" 2>&1;done
