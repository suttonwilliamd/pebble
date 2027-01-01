#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);src="$r/switch-dir-experiment/blood-port"
export PATH="$r/local-bin:$r/blood-home/toolchains/v0.0.26:$r/clang-root/usr/bin:$PATH" LD_LIBRARY_PATH="$r/clang-root/usr/lib/x86_64-linux-gnu" BLOOD_HOME="$r/blood-home" BLOOD_CC="$r/clang-root/usr/bin/clang-19" BLOOD_JOBS=2 BLOOD_TOOLCHAIN=local BLOOD_TOOLCHAIN_AUTO=0 BLOOD_CALLS=off BLOOD_OFFLINE=1 XDG_CACHE_HOME="$r/switch-dir-cache"
b="$r/switch-dir-bundle";mkdir -p "$b";cp "$r/diff-dir-full-bundle/"pebble-* "$r/diff-dir-full-bundle/pv2-codec" "$b/"
(cd "$src" && blood check --all-errors --offline) > "$r/switch-dir-check.log" 2>&1 || { tail -80 "$r/switch-dir-check.log"; exit 1; }
(cd "$src/commit-workflow" && blood build --release --offline pebble.commitworkflow.main -o "$b/pebble-native-commit") > "$r/switch-dir-native.log" 2>&1 || { tail -80 "$r/switch-dir-native.log";exit 1; }
(cd "$b" && sha256sum pebble-* pv2-codec)
