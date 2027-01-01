#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")";r="$PWD";t="$r/../pebble-toolchain-dec30"
export PATH="$r/local-bin:$t/blood-home/toolchains/v0.0.26:$t/clang-root/usr/bin:$PATH" LD_LIBRARY_PATH="$t/clang-root/usr/lib/x86_64-linux-gnu" BLOOD_HOME="$t/blood-home" BLOOD_JOBS=2 XDG_CACHE_HOME="$r/adaptive-chunk-lab-cache"
src="$r/adaptive-chunk-lab-experiment/blood-port";b="$r/adaptive-chunk-lab-bundle"
mkdir -p "$b"
(cd "$src" && blood check --all-errors --offline) > "$r/adaptive-chunk-lab-check.log" 2>&1
(cd "$src/add-workflow" && blood build --release --offline pebble.addworkflow.main -o "$b/pebble-native-add") > "$r/adaptive-chunk-lab-build.log" 2>&1
sha256sum "$b/pebble-native-add" "$r/featurefinal-bundle/pebble-native-add" "$r/featurefinal-bundle/pebble-native-commit"
