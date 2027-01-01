#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);src="$r/status-summary-cache-experiment/blood-port"
export PATH="$r/local-bin:$r/blood-home/toolchains/v0.0.26:$r/clang-root/usr/bin:$PATH" LD_LIBRARY_PATH="$r/clang-root/usr/lib/x86_64-linux-gnu" BLOOD_HOME="$r/blood-home" BLOOD_CC="$r/clang-root/usr/bin/clang-19" BLOOD_JOBS=2 BLOOD_TOOLCHAIN=local BLOOD_TOOLCHAIN_AUTO=0 BLOOD_CALLS=off BLOOD_OFFLINE=1 XDG_CACHE_HOME="$r/status-summary-cache-cache"
b="$r/status-summary-cache-bundle";mkdir -p "$b";cp "$r/baseline-bundle/"pebble-* "$r/baseline-bundle/pv2-codec" "$b/"
(cd "$src" && blood check --all-errors --offline) > "$r/status-summary-cache-check.log" 2>&1 || { tail -80 "$r/status-summary-cache-check.log"; exit 1; }
(cd "$src/public-cli" && blood build --release --offline pebble.publiccli.main -o "$b/pebble-blood") > "$r/status-summary-cache-public.log" 2>&1 || { tail -80 "$r/status-summary-cache-public.log"; exit 1; }
reduced="$r/status-summary-cache-inspection-closure";mkdir -p "$reduced"
closure=$(cd "$src" && python3 ci/check-layout.py --closure inspection);mapfile -t members <<< "$closure"
{ printf 'Workspace { members: [';sep='';for member in "${members[@]}";do printf '%s"%s"' "$sep" "$member";sep=',';mkdir -p "$reduced/$member";cp "$src/$member/"*.blood "$reduced/$member/";for file in "$src/$member/"*.blood;do cmp "$file" "$reduced/$member/${file##*/}";done;done;printf '] }\n'; } > "$reduced/workspace.blood"
(cd "$reduced/inspection" && blood build --release --offline pebble.inspection.main -o "$b/pebble-inspect") > "$r/status-summary-cache-inspection.log" 2>&1 || { tail -80 "$r/status-summary-cache-inspection.log"; exit 1; }
(cd "$b" && sha256sum pebble-* pv2-codec)
