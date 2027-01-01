#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r";t="$r/../pebble-toolchain-dec30"
for i in $(seq 1 180);do
 if grep -q '^Built pebble-diff-log$' rock-exact-lab-build.log && grep -q '  .*rock-exact-lab-bundle/pv2-codec$' rock-exact-lab-build.log;then break;fi
 sleep 5
done
grep -q '^Built pebble-diff-log$' rock-exact-lab-build.log
grep -q '  .*rock-exact-lab-bundle/pv2-codec$' rock-exact-lab-build.log
export PATH="$r/local-bin:$t/blood-home/toolchains/v0.0.26:$t/clang-root/usr/bin:$PATH" LD_LIBRARY_PATH="$t/clang-root/usr/lib/x86_64-linux-gnu" BLOOD_HOME="$t/blood-home" BLOOD_JOBS=2 XDG_CACHE_HOME="$r/rock-exact-lab-cache"
(cd rock-exact-lab-experiment/blood-port && blood test pebble_ingest --engine native --offline) > rock-exact-lab-native-tests.log 2>&1
for c in first16 edit16 long1;do python rock_exact_lab_race.py --case "$c" --pairs 6 --report "rock-exact-lab-$c.json" > "rock-exact-lab-$c.log" 2>&1;done
