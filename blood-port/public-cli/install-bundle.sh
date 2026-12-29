#!/bin/sh
# Install matching native helpers for a source checkout build. No network.
set -eu
[ "$#" = 1 ] || { echo "usage: $0 NEW-bundle-directory" >&2; exit 2; }
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
for b in public-cli/pebble-blood repo-foundation/pebble-repo add-workflow/pebble-native-add commit-workflow/pebble-native-commit inspection/pebble-inspect diff-log/pebble-diff-log format/pv2-codec packed-ref-writer/pebble-packedref single-restore/pebble-singlerestore nested-restore/pebble-nestedrestore guarded-checkout/pebble-guardedcheckout; do
    [ -x "$ROOT/$b" ] || { echo "Missing native build: $b" >&2; exit 1; }
done
mkdir -- "$1"
for b in public-cli/pebble-blood repo-foundation/pebble-repo add-workflow/pebble-native-add commit-workflow/pebble-native-commit inspection/pebble-inspect diff-log/pebble-diff-log format/pv2-codec packed-ref-writer/pebble-packedref single-restore/pebble-singlerestore nested-restore/pebble-nestedrestore guarded-checkout/pebble-guardedcheckout; do
    cp -- "$ROOT/$b" "$1/"
done
