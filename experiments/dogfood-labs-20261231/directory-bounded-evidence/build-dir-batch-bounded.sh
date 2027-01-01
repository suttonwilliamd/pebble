#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
t="$r/../pebble-toolchain-dec30";src="$r/dir-batch-bounded-experiment/blood-port"
export PATH="$r/local-bin:$t/blood-home/toolchains/v0.0.26:$t/clang-root/usr/bin:$PATH" LD_LIBRARY_PATH="$t/clang-root/usr/lib/x86_64-linux-gnu" BLOOD_HOME="$t/blood-home" BLOOD_JOBS=2 XDG_CACHE_HOME="$r/dir-batch-bounded-cache"
b="$r/dir-batch-bounded-bundle";mkdir -p "$b"
(cd "$src" && blood check --all-errors --offline) > "$r/dir-batch-bounded-check.log" 2>&1 || { tail -80 "$r/dir-batch-bounded-check.log"; exit 1; }
for row in 'format-cli pv2cli.main pv2-codec' 'repo-foundation pebble.repo.main pebble-repo' 'add-workflow pebble.addworkflow.main pebble-native-add' 'commit-workflow pebble.commitworkflow.main pebble-native-commit' 'public-cli pebble.publiccli.main pebble-blood' 'nested-restore pebble.nestedrestore.main pebble-nestedrestore' 'guarded-checkout pebble.guardedcheckout.main pebble-guardedcheckout'; do
 read -r member entry out <<< "$row"
 (cd "$src/$member" && blood build --release --offline "$entry" -o "$b/$out") > "$r/dir-batch-bounded-$member-build.log" 2>&1 || { tail -70 "$r/dir-batch-bounded-$member-build.log"; exit 1; }
 echo "Built $out"
done
for row in 'inspection pebble.inspection.main pebble-inspect' 'diff-log pebble.difflog.main pebble-diff-log';do
 read -r target entry out <<< "$row"
 reduced="$r/dir-batch-bounded-$target-closure";mkdir -p "$reduced"
 closure=$(cd "$src" && python3 ci/check-layout.py --closure "$target")
 mapfile -t members <<< "$closure"
 { printf 'Workspace { members: [';sep='';for member in "${members[@]}";do printf '%s"%s"' "$sep" "$member";sep=',';mkdir -p "$reduced/$member";cp "$src/$member/"*.blood "$reduced/$member/";for file in "$src/$member/"*.blood;do cmp "$file" "$reduced/$member/${file##*/}";done;done;printf '] }\n'; } > "$reduced/workspace.blood"
 export XDG_CACHE_HOME="$r/dir-batch-bounded-$target-cache"
 (cd "$reduced/$target" && blood build --release --offline "$entry" -o "$b/$out") > "$r/dir-batch-bounded-$target-build.log" 2>&1 || { tail -80 "$r/dir-batch-bounded-$target-build.log"; exit 1; }
 echo "Built $out"
done
sha256sum "$b/"pebble-* "$b/pv2-codec"
