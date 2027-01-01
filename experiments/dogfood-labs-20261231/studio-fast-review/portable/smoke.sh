#!/usr/bin/env bash
# Disposable-only smoke test for qualified experimental Linux native bundle.
set -euo pipefail
if [[ $# -ne 1 ]];then echo "Usage: $0 /absolute/path/to/native-bundle" >&2;exit 2;fi
bundle=$(cd "$1" && pwd);cli="$bundle/pebble-blood"
for bin in pebble-blood pebble-native-add pebble-native-commit pebble-repo pebble-inspect pebble-diff-log pebble-nestedrestore pebble-guardedcheckout pv2-codec;do
 [[ -x "$bundle/$bin" ]] || { echo "Missing helper: $bin" >&2;exit 2;}
done
scratch=$(mktemp -d "${TMPDIR:-/tmp}/pebble-dogfood-smoke.XXXXXXXX")
trap 'rm -rf -- "$scratch"' EXIT
repo="$scratch/repo";mkdir -m 700 "$repo";mkdir "$repo/src"
printf 'hello first revision\n' > "$repo/src/a.txt"
printf 'unrelated original\n' > "$repo/src/b.txt"
(cd "$repo" && "$cli" fast-init-branches)
mkdir -m 700 "$scratch/add1" "$scratch/commit1"
"$cli" add "$repo" "$scratch/add1" --file src/a.txt --file src/b.txt
"$cli" resume-add "$repo" "$scratch/add1"
"$cli" commit "$repo" "$scratch/commit1" Dogfood dogfood@example.invalid Dogfood dogfood@example.invalid 1800000000 0 +0000 'initial smoke'
"$cli" resume-commit "$repo" "$scratch/commit1"
"$cli" fsck "$repo"
printf 'hello second revision\n' > "$repo/src/a.txt"
printf 'unrelated local dirty\n' > "$repo/src/b.txt"
"$cli" status "$repo"
"$cli" diff "$repo"
mkdir -m 700 "$scratch/add2" "$scratch/commit2"
"$cli" add "$repo" "$scratch/add2" --file src/a.txt
"$cli" commit "$repo" "$scratch/commit2" Dogfood dogfood@example.invalid Dogfood dogfood@example.invalid 1800000001 0 +0000 'second smoke'
"$cli" log "$repo"
"$cli" show "$repo" HEAD -- src/a.txt
printf 'temporary dirty edit\n' > "$repo/src/a.txt"
"$cli" restore "$repo" HEAD src/a.txt
[[ $(cat "$repo/src/a.txt") == 'hello second revision' ]]
[[ $(cat "$repo/src/b.txt") == 'unrelated local dirty' ]]
"$cli" fsck "$repo"
# Same-tree branch switch requires a clean tracked worktree.
printf 'unrelated original\n' > "$repo/src/b.txt"
mkdir -m 700 "$scratch/branch" "$scratch/switch"
"$cli" branch-create "$repo" "$scratch/branch" heads/smoke
"$cli" branch-switch "$repo" "$scratch/switch" heads/smoke
"$cli" fsck "$repo"
"$cli" status "$repo"
echo 'PASS disposable dogfood smoke: add, retry, commit, diff, show, preserve unrelated dirty content, restore, same-tree branch, fsck'
