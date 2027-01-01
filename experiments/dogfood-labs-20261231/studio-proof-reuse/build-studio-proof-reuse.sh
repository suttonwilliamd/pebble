#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);src="$r/studio-proof-reuse-experiment/blood-port"
export PATH="$r/local-bin:$r/blood-home/toolchains/v0.0.26:$r/clang-root/usr/bin:$PATH" LD_LIBRARY_PATH="$r/clang-root/usr/lib/x86_64-linux-gnu" BLOOD_HOME="$r/blood-home" BLOOD_CC="$r/clang-root/usr/bin/clang-19" BLOOD_JOBS=2 BLOOD_TOOLCHAIN=local BLOOD_TOOLCHAIN_AUTO=0 BLOOD_CALLS=off BLOOD_OFFLINE=1 XDG_CACHE_HOME="$r/studio-proof-reuse-cache"
b="$r/studio-proof-reuse-bundle";mkdir -p "$b";cp "$r/studio-fast-final-bundle/"pebble-* "$r/studio-fast-final-bundle/pv2-codec" "$b/"
(cd "$src" && blood check --all-errors --offline)
(cd "$src/format-cli" && blood build --release --offline pv2cli.main -o "$b/pv2-codec")
(cd "$b" && sha256sum pebble-* pv2-codec)
