#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);t="$r/../pebble-toolchain-dec30"
export PATH="$r/local-bin:$t/blood-home/toolchains/v0.0.26:$t/clang-root/usr/bin:$PATH" LD_LIBRARY_PATH="$t/clang-root/usr/lib/x86_64-linux-gnu" BLOOD_HOME="$t/blood-home" BLOOD_JOBS=2 XDG_CACHE_HOME="$r/bounded-phase-cache"
src="$r/bounded-phase-experiment/blood-port"; b="$r/bounded-phase-bundle";mkdir -p "$b"
cp "$r/dir-batch-bounded-bundle/"* "$b/"
(cd "$src" && blood check --all-errors --offline) > "$r/bounded-phase-check.log" 2>&1
for n in add commit;do
 (cd "$src/$n-workflow" && blood build --release --offline "pebble.${n}workflow.main" -o "$b/pebble-native-$n") > "$r/bounded-phase-$n-build.log" 2>&1
done
sha256sum "$b/pebble-native-add" "$b/pebble-native-commit"
