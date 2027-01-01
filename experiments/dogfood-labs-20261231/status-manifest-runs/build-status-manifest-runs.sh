#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);t="$r/../pebble-toolchain-dec30";src="$r/status-manifest-runs-experiment/blood-port"
export PATH="$r/local-bin:$t/blood-home/toolchains/v0.0.26:$t/clang-root/usr/bin:$PATH" LD_LIBRARY_PATH="$t/clang-root/usr/lib/x86_64-linux-gnu" BLOOD_HOME="$t/blood-home" BLOOD_JOBS=2 XDG_CACHE_HOME="$r/status-manifest-runs-cache"
b="$r/status-manifest-runs-bundle";mkdir -p "$b";cp "$r/dir-batch-bounded-bundle/"* "$b/"
(cd "$src" && blood check --all-errors --offline) > "$r/status-manifest-runs-check.log" 2>&1 || { tail -80 "$r/status-manifest-runs-check.log"; exit 1; }
reduced="$r/status-manifest-runs-inspection-closure";mkdir -p "$reduced"
closure=$(cd "$src" && python3 ci/check-layout.py --closure inspection)
mapfile -t members <<< "$closure"
{ printf 'Workspace { members: [';sep='';for member in "${members[@]}";do printf '%s"%s"' "$sep" "$member";sep=',';mkdir -p "$reduced/$member";cp "$src/$member/"*.blood "$reduced/$member/";for file in "$src/$member/"*.blood; do cmp "$file" "$reduced/$member/${file##*/}";done;done;printf '] }\n'; } > "$reduced/workspace.blood"
(cd "$reduced/inspection" && blood build --release --offline pebble.inspection.main -o "$b/pebble-inspect") > "$r/status-manifest-runs-inspection-build.log" 2>&1 || { tail -80 "$r/status-manifest-runs-inspection-build.log"; exit 1; }
sha256sum "$b/"pebble-* "$b/pv2-codec"
