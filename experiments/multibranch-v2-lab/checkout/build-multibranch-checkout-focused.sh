#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);t="$r/../pebble-toolchain-dec30"
src="$r/multibranch-checkout-experiment/blood-port";b="$r/multibranch-checkout-bundle"
export PATH="$r/local-bin:$t/blood-home/toolchains/v0.0.26:$t/clang-root/usr/bin:$PATH" LD_LIBRARY_PATH="$t/clang-root/usr/lib/x86_64-linux-gnu" BLOOD_HOME="$t/blood-home" BLOOD_JOBS=2 XDG_CACHE_HOME="$r/multibranch-checkout-cache"
mkdir -p "$b"
(cd "$src" && blood check --all-errors --offline) > "$r/multibranch-checkout-check.log" 2>&1 || { tail -80 "$r/multibranch-checkout-check.log"; exit 1; }
(cd "$src/guarded-checkout" && blood build --release --offline pebble.guardedcheckout.main -o "$b/pebble-guardedcheckout") > "$r/multibranch-checkout-build.log" 2>&1 || { tail -80 "$r/multibranch-checkout-build.log"; exit 1; }
for f in pebble-nestedrestore pebble-repo pebble-native-add pebble-native-commit pebble-inspect pebble-diff-log pv2-codec;do ln -sfn "$r/multibranch-restored-integrated-bundle/$f" "$b/$f";done
cp "$r/multibranch-restored-integrated-bundle/pebble-blood" "$b/pebble-blood"
sha256sum "$b/"*
