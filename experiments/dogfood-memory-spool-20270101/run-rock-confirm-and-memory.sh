#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r";t="$r/../pebble-toolchain-dec30"
for c in first16 edit16 long1;do grep -q '^PASS 18 ' "rock-exact-lab-$c.log";done
export PATH="$r/local-bin:$t/blood-home/toolchains/v0.0.26:$t/clang-root/usr/bin:$PATH" LD_LIBRARY_PATH="$t/clang-root/usr/lib/x86_64-linux-gnu" BLOOD_HOME="$t/blood-home" BLOOD_JOBS=2 XDG_CACHE_HOME="$r/rock-exact-lab-cache"
(cd rock-exact-lab-experiment/blood-port && blood test pebble_ingest --engine native --offline --trials 1024) > rock-exact-lab-expanded-tests.log 2>&1
./qualify-rock-exact-lab.sh > rock-exact-lab-full-qualification.log 2>&1
for c in first16 edit16 long1;do python rock_exact_lab_race.py --case "$c" --pairs 9 --report "rock-exact-confirm-$c.json" > "rock-exact-confirm-$c.log" 2>&1;done
python rock_exact_lab_race.py --case edit16 --shift --pairs 6 --report rock-exact-confirm-shift16.json > rock-exact-confirm-shift16.log 2>&1
# Independently qualify memory-spool build and timing without repeating expanded property tests.
./build-memory-spool-lab.sh > memory-spool-lab-build.log 2>&1
export XDG_CACHE_HOME="$r/memory-spool-lab-cache"
(cd memory-spool-lab-experiment/blood-port && blood test pebble_stage_transport --engine native --offline) > memory-spool-lab-native-tests.log 2>&1
for c in first16 edit16 long1;do python memory_spool_lab_race.py --case "$c" --pairs 6 --report "memory-spool-lab-$c.json" > "memory-spool-lab-$c.log" 2>&1;done
