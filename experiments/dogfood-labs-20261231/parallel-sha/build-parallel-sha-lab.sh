#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);t="$r/../pebble-toolchain-dec30"
export PATH="$r/local-bin:$t/blood-home/toolchains/v0.0.26:$t/clang-root/usr/bin:$PATH" LD_LIBRARY_PATH="$t/clang-root/usr/lib/x86_64-linux-gnu" BLOOD_HOME="$t/blood-home" BLOOD_JOBS=2 XDG_CACHE_HOME="$r/parallel-sha-lab-cache"
cd "$r/parallel-sha-lab"
blood build --release --offline pebble.parallel_sha_lab.main -o "$r/parallel-sha-lab-bin"
sha256sum "$r/parallel-sha-lab-bin"
