#!/usr/bin/env bash
# Reconstruct the native development dependencies in a caller-owned directory.
# Debian 13, x86_64 only. No sudo, no modifications to an existing repository.
# The explicitly pinned package hashes were obtained from Debian trixie index
# and the Blood checksums from the qualified Pebble CI configuration.
set -euo pipefail
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
[[ $# == 1 || $# == 2 ]] || { echo "Usage: $0 <toolchain-dir> [--verify-only]" >&2; exit 2; }
[[ $(uname -m) == x86_64 ]] || { echo "Requires x86_64" >&2;exit 2; }
grep -q '^VERSION_ID="13"' /etc/os-release && grep -q '^ID=debian' /etc/os-release || { echo "Tested component packages target Debian 13 only." >&2;exit 2; }
mode=${2:-}; [[ -z "$mode" || "$mode" == --verify-only ]]
mkdir -p "$1";root=$(cd "$1" && pwd);mkdir -p "$root/downloads"
fetch_checked() {
 local url=$1 name=$2 expected=$3 dest="$root/downloads/$2"
 if [[ ! -f "$dest" ]]; then
  [[ "$mode" != --verify-only ]] || { echo "Missing $dest" >&2;exit 1; }
  curl --proto '=https' --proto-redir '=https' --fail --location --silent --show-error --retry 2 --max-time 300 "$url" -o "$dest.partial"
  printf '%s  %s\n' "$expected" "$dest.partial" | sha256sum -c
  mv -T "$dest.partial" "$dest"
 fi
 printf '%s  %s\n' "$expected" "$dest" | sha256sum -c
}
asset=blood-0.0.26-linux-x86_64.tar.gz
blood_hash=48d8559540831112ae35d5699db990eec5176566eee8e3ac29505fd34e62c1e6
fetch_checked "https://github.com/anomalyco/blood/releases/download/v0.0.26/$asset" "$asset" "$blood_hash"
fetch_checked "https://raw.githubusercontent.com/anomalyco/blood/5e39bf1df33b6f948a10ad29dc8060682bf0233d/tools/install/install.sh" install.sh 274a4dcb8b763c0f565110f77aa764f26b1d46dd071cbed569ecf195ede8adb3
for group in clang go;do
 while IFS=$'\t' read -r path hash version;do
  fetch_checked "https://deb.debian.org/debian/$path" "${path##*/}" "$hash"
 done < "$here/$group-packages.tsv"
done
[[ "$mode" != --verify-only ]] || { echo "PASS pinned download verification";exit 0; }
# Never replace an existing installed toolchain. Use a separate target dir
# if any install directory exists; downloads may be reused.
for d in blood-home clang-root go-root local-bin;do [[ ! -e "$root/$d" ]] || { echo "Already exists: $root/$d" >&2;exit 1; };done
mkdir "$root/blood-home" "$root/clang-root" "$root/go-root" "$root/local-bin"
printf '%s  %s\n' "$blood_hash" "$asset" > "$root/downloads/SHA256SUMS.txt"
/bin/sh "$root/downloads/install.sh" --version 0.0.26 --repo anomalyco/blood --root "$root/blood-home" --archive "$root/downloads/$asset" --checksums "$root/downloads/SHA256SUMS.txt" --no-default
for group in clang go;do
 while IFS=$'\t' read -r path hash version;do
  dpkg-deb -x "$root/downloads/${path##*/}" "$root/$group-root"
 done < "$here/$group-packages.tsv"
done
ln -s "$root/clang-root/usr/bin/clang-19" "$root/local-bin/clang"
ln -s "$root/clang-root/usr/bin/clang++-19" "$root/local-bin/clang++"
cat > "$root/environment.sh" <<ENV
# Generated only for this caller-owned toolchain directory.
export BLOOD_HOME=$(printf '%q' "$root/blood-home")
export BLOOD_CC=$(printf '%q' "$root/clang-root/usr/bin/clang-19")
export BLOOD_TOOLCHAIN=local BLOOD_TOOLCHAIN_AUTO=0 BLOOD_CALLS=off BLOOD_OFFLINE=1
export GOROOT=$(printf '%q' "$root/go-root/usr/lib/go-1.24")
export PATH=$(printf '%q' "$root/local-bin:$root/blood-home/toolchains/v0.0.26:$root/clang-root/usr/bin:$root/go-root/usr/lib/go-1.24/bin"):\$PATH
export LD_LIBRARY_PATH=$(printf '%q' "$root/clang-root/usr/lib/x86_64-linux-gnu"):\${LD_LIBRARY_PATH:-}
ENV
source "$root/environment.sh"
blood --version;clang --version;go version
echo "Source $root/environment.sh before building."
