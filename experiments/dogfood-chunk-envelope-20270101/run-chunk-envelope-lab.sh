#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r";t="$r/../pebble-toolchain-dec30"
for i in $(seq 1 240);do
 if grep -q '^PASS 48 ' parallel-sha-lab-race.log 2>/dev/null;then break;fi
 sleep 5
done
grep -q '^PASS 48 ' parallel-sha-lab-race.log
./build-chunk-envelope-lab.sh > chunk-envelope-lab-build.log 2>&1
export PATH="$r/local-bin:$t/blood-home/toolchains/v0.0.26:$t/clang-root/usr/bin:$PATH" LD_LIBRARY_PATH="$t/clang-root/usr/lib/x86_64-linux-gnu" BLOOD_HOME="$t/blood-home" BLOOD_JOBS=2 XDG_CACHE_HOME="$r/chunk-envelope-lab-cache"
(cd chunk-envelope-lab-experiment/blood-port && blood test pv2 -k 'specialized chunk address' --engine native --offline) > chunk-envelope-lab-codec-tests.log 2>&1
grep -q 'passed=1 failed=0' chunk-envelope-lab-codec-tests.log
for c in first16 edit16 long1;do python chunk_envelope_lab_race.py --case "$c" --pairs 6 --report "chunk-envelope-lab-$c.json" > "chunk-envelope-lab-$c.log" 2>&1;done
