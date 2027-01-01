#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);t="$r/../pebble-toolchain-dec30"
src="$r/multibranch-restore-experiment/blood-port";b="$r/multibranch-restore-bundle"
export PATH="$r/local-bin:$t/blood-home/toolchains/v0.0.26:$t/clang-root/usr/bin:$PATH" LD_LIBRARY_PATH="$t/clang-root/usr/lib/x86_64-linux-gnu" BLOOD_HOME="$t/blood-home" BLOOD_JOBS=2 XDG_CACHE_HOME="$r/multibranch-restore-cache"
mkdir -p "$b"
(cd "$src" && blood check --all-errors --offline) > "$r/multibranch-restore-check.log" 2>&1 || { tail -80 "$r/multibranch-restore-check.log"; exit 1; }
for row in 'nested-restore pebble.nestedrestore.main pebble-nestedrestore' 'public-cli pebble.publiccli.main pebble-blood';do
 read -r member entry out <<< "$row"
 (cd "$src/$member" && blood build --release --offline "$entry" -o "$b/$out") > "$r/multibranch-restore-$member-build.log" 2>&1 || { tail -80 "$r/multibranch-restore-$member-build.log";exit 1;}
done
for f in pebble-repo pebble-native-add pebble-native-commit pebble-inspect pebble-diff-log pv2-codec;do ln -sfn "$r/multibranch-integrated-bundle/$f" "$b/$f";done
sha256sum "$b/"*
