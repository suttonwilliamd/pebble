#!/usr/bin/env bash
# Reproduce exact prebuilt package from an independently built verified bundle.
set -euo pipefail
[[ $# == 2 ]]||{ echo 'Usage: package.sh /path/to/verified-bundle /path/to/output-dir' >&2;exit 2;}
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
b=$(cd "$1" && pwd);mkdir -p "$2";out=$(cd "$2" && pwd)
(cd "$b" && sha256sum -c "$r/SHA256SUMS.qualified")
name=pebble-guarded-linux-x86_64-7fc40d5
[[ ! -e "$out/$name.tar.gz" ]]||{ echo 'Output already exists; use an empty directory.' >&2;exit 2;}
work=$(mktemp -d "${TMPDIR:-/tmp}/guarded-portable-work.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT
d="$work/$name";mkdir "$d"
while read -r _ bin;do cp "$b/$bin" "$d/$bin";done <"$r/SHA256SUMS.qualified"
cp "$r/README.md" "$d/README.md";cp "$r/smoke.sh" "$d/smoke.sh"
(cd "$d" && sha256sum pebble-* pv2-codec README.md smoke.sh > SHA256SUMS)
tar --sort=name --mtime='UTC 2027-01-01' --owner=0 --group=0 --numeric-owner -C "$work" -cf - "$name" | gzip -n > "$out/$name.tar.gz"
mkdir "$work/extracted";tar -xzf "$out/$name.tar.gz" -C "$work/extracted"
e="$work/extracted/$name";(cd "$e" && sha256sum -c SHA256SUMS)
bash "$e/smoke.sh" "$e"
(cd "$out" && sha256sum "$name.tar.gz")
echo "PASS extracted exact guarded bundle"
