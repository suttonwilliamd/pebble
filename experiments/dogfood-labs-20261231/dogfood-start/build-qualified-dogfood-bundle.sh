#!/usr/bin/env bash
# Build the qualified experimental Linux bundle; no git checkout changes.
# Passed source tree must correspond to the documented exact commit.
set -euo pipefail
[[ $# == 2 ]] || { echo "Usage: $0 /path/to/pebble-checkout /path/to/new-empty-bundle" >&2;exit 2; }
root=$(cd "$1" && pwd); src="$root/blood-port"
[[ -f "$src/workspace.blood" ]] || { echo "Missing blood-port/workspace.blood" >&2;exit 2; }
command -v blood >/dev/null || { echo "Blood v0.0.26 must be installed on PATH" >&2;exit 2; }
mkdir -p "$2"; b=$(cd "$2" && pwd)
[[ -z $(find "$b" -mindepth 1 -maxdepth 1 -print -quit) ]] || { echo "Bundle directory must be empty" >&2;exit 2; }
if [[ "$b" == "$root" || "$b" == "$root/"* ]];then echo "Bundle must be outside source checkout" >&2;exit 2;fi
build=$(mktemp -d "${TMPDIR:-/tmp}/pebble-dogfood-build.XXXXXXXX")
trap 'rm -rf -- "$build"' EXIT
export BLOOD_JOBS="${BLOOD_JOBS:-2}" XDG_CACHE_HOME="$build/cache"
(cd "$src" && blood check --all-errors --offline)
for row in 'format-cli pv2cli.main pv2-codec' 'repo-foundation pebble.repo.main pebble-repo' 'add-workflow pebble.addworkflow.main pebble-native-add' 'commit-workflow pebble.commitworkflow.main pebble-native-commit' 'public-cli pebble.publiccli.main pebble-blood' 'nested-restore pebble.nestedrestore.main pebble-nestedrestore' 'guarded-checkout pebble.guardedcheckout.main pebble-guardedcheckout';do
 read -r member entry out <<< "$row"
 (cd "$src/$member" && blood build --release --offline "$entry" -o "$b/$out")
done
# Reduced exact package closures for read-only inspection and diff/log helpers.
for row in 'inspection pebble.inspection.main pebble-inspect' 'diff-log pebble.difflog.main pebble-diff-log';do
 read -r target entry out <<< "$row";reduced="$build/$target";mkdir -p "$reduced"
 closure=$(cd "$src" && python3 ci/check-layout.py --closure "$target")
 mapfile -t members <<< "$closure"
 { printf 'Workspace { members: [';sep='';for member in "${members[@]}";do printf '%s"%s"' "$sep" "$member";sep=',';mkdir -p "$reduced/$member";cp "$src/$member/"*.blood "$reduced/$member/";for file in "$src/$member/"*.blood;do cmp "$file" "$reduced/$member/${file##*/}";done;done;printf '] }\n'; } > "$reduced/workspace.blood"
 export XDG_CACHE_HOME="$build/$target-cache"
 (cd "$reduced/$target" && blood build --release --offline "$entry" -o "$b/$out")
done
(cd "$b" && sha256sum pebble-* pv2-codec > SHA256SUMS)
echo "Built qualified experimental bundle; verify with the disposable smoke script."
