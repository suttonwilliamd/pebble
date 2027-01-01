#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r";t="$r/../pebble-toolchain-dec30"
./build-tree-spelling.sh > tree-spelling-build.log 2>&1
export PATH="$r/local-bin:$t/blood-home/toolchains/v0.0.26:$t/clang-root/usr/bin:$PATH" LD_LIBRARY_PATH="$t/clang-root/usr/lib/x86_64-linux-gnu" BLOOD_HOME="$t/blood-home" BLOOD_JOBS=2 XDG_CACHE_HOME="$r/tree-spelling-test-cache"
(cd "$r/tree-spelling-experiment/blood-port/staging" && blood test --offline --engine native --release -k 'tree spelling map matches exact original error order') > "$r/tree-spelling-native-test.log" 2>&1
for mode in single all;do
 taskset -c 2 python many_existing_dogfood_race.py --approved-timing --count 1000 --layout flat --edit-mode "$mode" --pairs 6 --base "$r/dir-batch-bounded-bundle/pebble-blood" --candidate "$r/tree-spelling-bundle/pebble-blood" --audit-dir "$t/add-audit" --go-reader "$t/go-verified-reader" --report "tree-spelling-$mode.json" > "tree-spelling-$mode.log" 2>&1
done
for c in flat1000 nested;do
 if [ "$c" = flat1000 ];then count=1000;layout=flat;else count=512;layout=nested;fi
 taskset -c 2 python many_flat_dogfood_race.py --approved-timing --count "$count" --layout "$layout" --pairs 6 --base "$r/dir-batch-bounded-bundle/pebble-blood" --candidate "$r/tree-spelling-bundle/pebble-blood" --audit-dir "$t/add-audit" --go-reader "$t/go-verified-reader" --report "tree-spelling-$c.json" > "tree-spelling-$c.log" 2>&1
done
