#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r";t="$r/../pebble-toolchain-dec30"
./build-expansion-scoped.sh > expansion-scoped-build.log 2>&1
python expansion_scoped_hostile_gate.py > expansion-scoped-hostile-gate.log 2>&1
export PATH="$r/local-bin:$t/blood-home/toolchains/v0.0.26:$t/clang-root/usr/bin:$PATH" LD_LIBRARY_PATH="$t/clang-root/usr/lib/x86_64-linux-gnu" BLOOD_HOME="$t/blood-home" BLOOD_JOBS=2 XDG_CACHE_HOME="$r/expansion-scoped-test-cache"
(cd "$r/expansion-scoped-experiment/blood-port/staging" && blood test --offline --engine native --release -k 'bounded lowercase index exact original replacement relation') > "$r/expansion-scoped-native-test.log" 2>&1
# Independent first speed gates: both expansion workloads and both ordinary
# existing edits, same CPU2 on all three engines, nine balanced rotations.
for count in 128 1000;do
 taskset -c 2 python many_expansion_dogfood_race.py --approved-timing --count 1000 --layout flat --new-count "$count" --pairs 9 --base "$r/dir-batch-bounded-bundle/pebble-blood" --candidate "$r/expansion-scoped-bundle/pebble-blood" --audit-dir "$t/add-audit" --go-reader "$t/go-verified-reader" --report "expansion-scoped-$count.json" > "expansion-scoped-$count.log" 2>&1
done
for mode in single all;do
 taskset -c 2 python many_existing_dogfood_race.py --approved-timing --count 1000 --layout flat --edit-mode "$mode" --pairs 9 --base "$r/dir-batch-bounded-bundle/pebble-blood" --candidate "$r/expansion-scoped-bundle/pebble-blood" --audit-dir "$t/add-audit" --go-reader "$t/go-verified-reader" --report "expansion-scoped-$mode.json" > "expansion-scoped-$mode.log" 2>&1
done
