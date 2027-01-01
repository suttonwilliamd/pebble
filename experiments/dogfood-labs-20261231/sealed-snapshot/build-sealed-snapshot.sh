#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);t="$r/../pebble-toolchain-dec30"
export PATH="$r/local-bin:$t/blood-home/toolchains/v0.0.26:$t/clang-root/usr/bin:$PATH" LD_LIBRARY_PATH="$t/clang-root/usr/lib/x86_64-linux-gnu" BLOOD_HOME="$t/blood-home" BLOOD_JOBS=2 XDG_CACHE_HOME="$r/sealed-snapshot-cache"
src="$r/sealed-snapshot-experiment/blood-port";b="$r/sealed-snapshot-bundle";mkdir -p "$b"
cp "$r/dir-batch-bounded-bundle/"* "$b/"
(cd "$src" && blood check --all-errors --offline) > "$r/sealed-snapshot-check.log" 2>&1
(cd "$src/add-workflow" && blood build --release --offline pebble.addworkflow.main -o "$b/pebble-native-add") > "$r/sealed-snapshot-add-build.log" 2>&1
(cd "$src/public-cli" && blood build --release --offline pebble.publiccli.main -o "$b/pebble-blood") > "$r/sealed-snapshot-public-build.log" 2>&1
sha256sum "$b/"pebble-* "$b/pv2-codec"
