#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r";t="$r/../pebble-toolchain-dec30"
for i in $(seq 1 240);do
 if grep -q '^PASS 18 ' expansion-index-1000.log 2>/dev/null;then break;fi
 sleep 5
done
grep -q '^PASS 18 ' expansion-index-1000.log
export PATH="$r/local-bin:$t/blood-home/toolchains/v0.0.26:$t/clang-root/usr/bin:$PATH" LD_LIBRARY_PATH="$t/clang-root/usr/lib/x86_64-linux-gnu" BLOOD_HOME="$t/blood-home" BLOOD_JOBS=2 XDG_CACHE_HOME="$r/expansion-index-test-cache"
(cd "$r/expansion-index-experiment/blood-port/staging" && blood test --offline --engine native --release -k 'bounded lowercase index exact original replacement relation') > "$r/expansion-index-native-test.log" 2>&1
