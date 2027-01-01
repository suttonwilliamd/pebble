#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r"
for i in $(seq 1 900);do
 if grep -q '^PASS' diff-dir-full-add-all.log 2>/dev/null;then break;fi
 if grep -q '^Traceback' diff-dir-full-{flat,nested,read-long1,read-edit16,add-single,add-all}.log 2>/dev/null;then exit 1;fi
 sleep 3
done
grep -q '^PASS' diff-dir-full-add-all.log
for c in first16 edit16 long1;do
 taskset -c 2 python3 diff_dir_large_write_control.py --case "$c" --pairs 6 --report "diff-dir-full-write-$c.json" >"diff-dir-full-write-$c.log" 2>&1
done
