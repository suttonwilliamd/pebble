#!/usr/bin/env bash
set -euo pipefail
[[ $# == 2 ]] || { echo "Usage: $0 /path/to/qualified-final-bundle /path/to/new-output.tar.gz" >&2;exit 2; }
root=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);b=$(cd "$1" && pwd)
out=$(realpath -m "$2");[[ ! -e "$out" && ! -L "$out" ]] || { echo "Output exists" >&2;exit 2; }
(cd "$b" && sha256sum -c "$root/SHA256SUMS.qualified")
name=pebble-studio-linux-x86_64-3b9e7fb
work=$(mktemp -d "${TMPDIR:-/tmp}/studio-package.XXXXXXXX");trap 'rm -rf -- "$work"' EXIT
d="$work/$name";mkdir "$d"
while read -r hash file;do cp "$b/$file" "$d/$file";done <"$root/SHA256SUMS.qualified"
for file in README.md GUARDED-REFERENCE.md SEED-DOGFOOD-README.md seed-dogfood-from-git.py pebble-playground.py pebble-playground-branch.py test-playground-branch.py smoke.sh;do cp "$root/$file" "$d/";done
(cd "$d" && sha256sum pebble-* pv2-codec README.md GUARDED-REFERENCE.md SEED-DOGFOOD-README.md seed-dogfood-from-git.py test-playground-branch.py smoke.sh >SHA256SUMS)
tar --sort=name --mtime='UTC 2027-01-01' --owner=0 --group=0 --numeric-owner -C "$work" -cf - "$name" | gzip -n >"$out"
mkdir "$work/extracted";tar -xzf "$out" -C "$work/extracted";e="$work/extracted/$name"
(cd "$e" && sha256sum -c SHA256SUMS)
bash "$e/smoke.sh" "$e"
python3 "$e/test-playground-branch.py" "$e"
for f in "$e"/pebble-* "$e"/pv2-codec;do [[ "$f" == *.py ]] && continue;readelf -h "$f"|grep -E 'Class:|Machine:'|tr '\n' ' ';echo " $(basename "$f") max symbol version $(readelf -V "$f"|grep -oE 'GLIBC_[0-9.]+'|sort -Vu|tail -1)";done
sha256sum "$out"
echo 'PASS extracted exact Studio dogfood bundle'
