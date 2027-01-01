#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r"
export PATH="$r/local-bin:$r/blood-home/toolchains/v0.0.26:$r/clang-root/usr/bin:$PATH" LD_LIBRARY_PATH="$r/clang-root/usr/lib/x86_64-linux-gnu" BLOOD_HOME="$r/blood-home" BLOOD_CC="$r/clang-root/usr/bin/clang-19" BLOOD_JOBS=2 BLOOD_TOOLCHAIN=local BLOOD_TOOLCHAIN_AUTO=0 BLOOD_CALLS=off BLOOD_OFFLINE=1
bash labs/experiments/dogfood-labs-20261231/dogfood-start/build-qualified-dogfood-bundle.sh "$r/diff-dir-experiment" "$r/diff-dir-full-bundle"
cd "$r/diff-dir-full-bundle";sha256sum -c "$r/diff-dir-bundle/SHA256SUMS" 2>/dev/null || true
for bin in pebble-* pv2-codec;do printf '%s ' "$bin"; if cmp -s "$bin" "$r/diff-dir-bundle/$bin";then echo 'same as tested bundle';else echo 'DIFFERENT';fi;done
