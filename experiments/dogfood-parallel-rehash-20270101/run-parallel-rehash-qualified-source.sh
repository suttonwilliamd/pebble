#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r";t="$r/../pebble-toolchain-dec30"
for i in $(seq 1 240);do
 if grep -q '^Built pebble-diff-log$' parallel-rehash-lab-build.log && grep -q '  .*parallel-rehash-lab-bundle/pv2-codec$' parallel-rehash-lab-build.log;then break;fi
 sleep 5
done
grep -q '^Built pebble-diff-log$' parallel-rehash-lab-build.log
grep -q '  .*parallel-rehash-lab-bundle/pv2-codec$' parallel-rehash-lab-build.log
export PATH="$r/local-bin:$t/blood-home/toolchains/v0.0.26:$t/clang-root/usr/bin:$PATH" LD_LIBRARY_PATH="$t/clang-root/usr/lib/x86_64-linux-gnu" BLOOD_HOME="$t/blood-home" BLOOD_JOBS=2 XDG_CACHE_HOME="$r/parallel-rehash-lab-cache"
(cd parallel-rehash-lab-experiment/blood-port && blood test pv2 -k 'parallel selected wire proof' --engine native --offline) > parallel-rehash-lab-native-tests.log 2>&1
grep -q 'passed=1 failed=0' parallel-rehash-lab-native-tests.log
for c in first16 edit16 long1;do python parallel_rehash_lab_race.py --case "$c" --pairs 6 --report "parallel-rehash-lab-$c.json" > "parallel-rehash-lab-$c.log" 2>&1;done
