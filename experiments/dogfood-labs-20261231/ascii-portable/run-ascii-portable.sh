#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r";t="$r/../pebble-toolchain-dec30"
for i in $(seq 1 240);do
 if grep -q '"width":1440' dashboard-dogfood/verify-766.log;then break;fi
 sleep 5
done
grep -q '"width":1440' dashboard-dogfood/verify-766.log
./build-ascii-portable.sh > ascii-portable-build.log 2>&1
export PATH="$r/local-bin:$t/blood-home/toolchains/v0.0.26:$t/clang-root/usr/bin:$PATH" LD_LIBRARY_PATH="$t/clang-root/usr/lib/x86_64-linux-gnu" BLOOD_HOME="$t/blood-home" BLOOD_JOBS=2 XDG_CACHE_HOME="$r/ascii-portable-test-cache"
(cd "$r/ascii-portable-experiment/blood-port/format" && blood test --offline --engine native --release -k 'ASCII portable path exact reference differential') > "$r/ascii-portable-native-test.log" 2>&1
for mode in single all;do
 taskset -c 2 python many_existing_dogfood_race.py --approved-timing --count 1000 --layout flat --edit-mode "$mode" --pairs 6 --base "$r/dir-batch-bounded-bundle/pebble-blood" --candidate "$r/ascii-portable-bundle/pebble-blood" --audit-dir "$t/add-audit" --go-reader "$t/go-verified-reader" --report "ascii-portable-$mode.json" > "ascii-portable-$mode.log" 2>&1
done
for c in flat1000 nested;do
 if [ "$c" = flat1000 ];then count=1000;layout=flat;else count=512;layout=nested;fi
 taskset -c 2 python many_flat_dogfood_race.py --approved-timing --count "$count" --layout "$layout" --pairs 6 --base "$r/dir-batch-bounded-bundle/pebble-blood" --candidate "$r/ascii-portable-bundle/pebble-blood" --audit-dir "$t/add-audit" --go-reader "$t/go-verified-reader" --report "ascii-portable-$c.json" > "ascii-portable-$c.log" 2>&1
done
