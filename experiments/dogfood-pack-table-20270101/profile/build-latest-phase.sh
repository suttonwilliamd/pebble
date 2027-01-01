#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);t="$r/../pebble-toolchain-dec30"
export PATH="$r/local-bin:$t/blood-home/toolchains/v0.0.26:$t/clang-root/usr/bin:$PATH" LD_LIBRARY_PATH="$t/clang-root/usr/lib/x86_64-linux-gnu" BLOOD_HOME="$t/blood-home" BLOOD_JOBS=2
for lane in base table;do
 src="$r/latest-phase-$lane-experiment/blood-port";b="$r/latest-phase-$lane-bundle";mkdir -p "$b"
 export XDG_CACHE_HOME="$r/latest-phase-$lane-cache"
 for n in add commit;do
  (cd "$src/$n-workflow" && blood build --release --offline "pebble.${n}workflow.main" -o "$b/pebble-native-$n") > "$r/latest-phase-$lane-$n-build.log" 2>&1 || { tail -60 "$r/latest-phase-$lane-$n-build.log";exit 1; }
 done
 sha256sum "$b/"*
done
