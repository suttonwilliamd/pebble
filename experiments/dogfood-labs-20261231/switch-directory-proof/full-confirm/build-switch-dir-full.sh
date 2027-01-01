#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r"
export PATH="$r/local-bin:$r/blood-home/toolchains/v0.0.26:$r/clang-root/usr/bin:$PATH" LD_LIBRARY_PATH="$r/clang-root/usr/lib/x86_64-linux-gnu" BLOOD_HOME="$r/blood-home" BLOOD_CC="$r/clang-root/usr/bin/clang-19" BLOOD_JOBS=2 BLOOD_TOOLCHAIN=local BLOOD_TOOLCHAIN_AUTO=0 BLOOD_CALLS=off BLOOD_OFFLINE=1
bash labs/experiments/dogfood-labs-20261231/dogfood-start/build-qualified-dogfood-bundle.sh "$r/switch-dir-experiment" "$r/switch-dir-full-bundle"
(cd "$r/switch-dir-full-bundle" && sha256sum -c SHA256SUMS)
for bin in "$r/switch-dir-full-bundle/"pebble-* "$r/switch-dir-full-bundle/pv2-codec";do n=${bin##*/};printf '%s ' "$n";if cmp -s "$bin" "$r/switch-dir-bundle/$n";then echo 'same as isolated switch bundle';else echo 'DIFFERENT';fi;done
