#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
reader="$1";feature="$2";src="next-dogfood-experiment/blood-port"
case "$reader" in integrated|inventory-extend|touched-transition|combined-reader) ;; *) exit 2;; esac
case "$feature" in fast-show-experiment|fast-work-diff-experiment) ;; *) exit 2;; esac
test ! -e "$src";mkdir -p "$src";cp -a fast-history-experiment/blood-port/. "$src/"
if [ "$reader" != integrated ];then
 for file in format/incremental_reader.blood format/incremental_add.blood;do cp "integrated-$reader-experiment/blood-port/$file" "$src/$file";done
fi
for file in format/incremental_history.blood format/incremental_patch.blood format/refs.blood inspection/main.blood diff-log/main.blood;do cp "$feature/blood-port/$file" "$src/$file";done
if [ "$feature" = fast-work-diff-experiment ];then cp "$feature/blood-port/format/incremental_worktree.blood" "$src/format/";fi
for file in nested-restore/main.blood nested-restore/incremental.blood public-cli/main.blood;do cp "fast-root-restore-experiment/blood-port/$file" "$src/$file";done
diff -qr fast-history-experiment/blood-port "$src" || [ "$?" = 1 ]
