#!/usr/bin/env bash
set -u
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);t="$r/../pebble-toolchain-dec30"
export PATH="$r/local-bin:$t/blood-home/toolchains/v0.0.26:$t/clang-root/usr/bin:$PATH" LD_LIBRARY_PATH="$t/clang-root/usr/lib/x86_64-linux-gnu" BLOOD_HOME="$t/blood-home" BLOOD_JOBS=2
for candidate in gear-capture-stream-lab;do
 src="$r/$candidate-experiment/blood-port";b="$r/integrated-$candidate-bundle";mkdir -p "$b";export XDG_CACHE_HOME="$r/integrated-$candidate-cache"
 (cd "$src" && blood check --all-errors --offline) > "$r/integrated-$candidate-check.log" 2>&1;rc=$?
 if [ "$rc" -ne 0 ];then echo "$candidate check failed";tail -80 "$r/integrated-$candidate-check.log";continue;fi
 for row in 'add-workflow pebble.addworkflow.main pebble-native-add' 'commit-workflow pebble.commitworkflow.main pebble-native-commit';do
  read -r member entry out <<< "$row"
  (cd "$src/$member" && blood build --release --offline "$entry" -o "$b/$out") > "$r/integrated-$candidate-$member-build.log" 2>&1;rc=$?
  if [ "$rc" -ne 0 ];then tail -80 "$r/integrated-$candidate-$member-build.log";break;fi
 done
 echo "$candidate rc=$rc"
 [ "$rc" -ne 0 ] || sha256sum "$b/"*
done
