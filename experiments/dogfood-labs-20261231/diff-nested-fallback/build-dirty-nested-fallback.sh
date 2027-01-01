#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);src="$r/dirty-nested-fallback-experiment/blood-port"
export PATH="$r/local-bin:$r/blood-home/toolchains/v0.0.26:$r/clang-root/usr/bin:$PATH" LD_LIBRARY_PATH="$r/clang-root/usr/lib/x86_64-linux-gnu" BLOOD_HOME="$r/blood-home" BLOOD_CC="$r/clang-root/usr/bin/clang-19" BLOOD_JOBS=2 BLOOD_TOOLCHAIN=local BLOOD_TOOLCHAIN_AUTO=0 BLOOD_CALLS=off BLOOD_OFFLINE=1 XDG_CACHE_HOME="$r/dirty-nested-fallback-cache"
b="$r/dirty-nested-fallback-bundle";mkdir -p "$b";cp "$r/dirty-manifest-full-bundle/"pebble-* "$r/dirty-manifest-full-bundle/pv2-codec" "$b/"
(cd "$src" && blood check --all-errors --offline) > "$r/dirty-nested-fallback-check.log" 2>&1 || { tail -80 "$r/dirty-nested-fallback-check.log"; exit 1; }
reduced="$r/dirty-nested-fallback-closure";mkdir -p "$reduced"
closure=$(cd "$src" && python3 ci/check-layout.py --closure diff-log);mapfile -t members <<< "$closure"
{ printf 'Workspace { members: [';sep='';for member in "${members[@]}";do printf '%s"%s"' "$sep" "$member";sep=',';mkdir -p "$reduced/$member";cp "$src/$member/"*.blood "$reduced/$member/";for file in "$src/$member/"*.blood;do cmp "$file" "$reduced/$member/${file##*/}";done;done;printf '] }\n'; } > "$reduced/workspace.blood"
(cd "$reduced/diff-log" && blood build --release --offline pebble.difflog.main -o "$b/pebble-diff-log") > "$r/dirty-nested-fallback-native.log" 2>&1 || { tail -80 "$r/dirty-nested-fallback-native.log";exit 1; }
(cd "$b" && sha256sum pebble-* pv2-codec)
