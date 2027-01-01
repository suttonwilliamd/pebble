#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r"
export PATH="$r/local-bin:$r/blood-home/toolchains/v0.0.26:$r/clang-root/usr/bin:$PATH" LD_LIBRARY_PATH="$r/clang-root/usr/lib/x86_64-linux-gnu" BLOOD_HOME="$r/blood-home" BLOOD_CC="$r/clang-root/usr/bin/clang-19" BLOOD_JOBS=2 BLOOD_TOOLCHAIN=local BLOOD_TOOLCHAIN_AUTO=0 BLOOD_CALLS=off BLOOD_OFFLINE=1
bash labs/experiments/dogfood-labs-20261231/dogfood-start/build-qualified-dogfood-bundle.sh "$r/dirty-manifest-qualified-source" "$r/dirty-manifest-full-bundle"
(cd "$r/dirty-manifest-full-bundle" && sha256sum -c SHA256SUMS)
for initial in "$r/dirty-manifest-full-bundle/"pebble-* "$r/dirty-manifest-full-bundle/pv2-codec"; do n=${initial##*/};printf '%s ' "$n";if cmp -s "$initial" "$r/diff-dir-full-bundle/$n";then echo 'same as qualified base';else echo 'DIFFERENT from qualified base';fi;done
sha256sum "$r/dirty-manifest-full-bundle/pebble-diff-log" "$r/dirty-manifest-batch-bundle/pebble-diff-log"
echo 'DONE exact dirty-manifest full build'
