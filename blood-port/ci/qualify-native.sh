#!/usr/bin/env bash
set -euo pipefail
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
cd "$root"

# Do not hide a failed inventory behind process substitution.
test_names=$(python3 ci/check-layout.py --tests)
mapfile -t test_packages <<< "$test_names"
test "${#test_packages[@]}" -gt 0
python3 ci/check-layout.py
reduced=$(mktemp -d "${RUNNER_TEMP:-/tmp}/pebble-native-ci.XXXXXX")
trap 'rm -rf -- "$reduced"' EXIT
blood --version
blood check --all-errors --offline
blood test "${test_packages[@]}" --engine native --offline 2>&1 | tee "$reduced/native-test.log"
# Require the pinned compiler to actually execute and pass every inventoried
# definition, not just return zero after skipped/cached verdicts.
expected=$(python3 ci/check-layout.py --count)
grep -Fx "ok listed=0 picked=$expected executed=$expected passed=$expected failed=0 skipped=0 refused=0" "$reduced/native-test.log"
# Advice remains visible; lint exits nonzero for warnings.
blood lint
while IFS=$'\t' read -r -u 3 member entry output mode; do
  [[ -n "$member" && "$member" != \#* ]] || continue
  printf 'Building native %s (%s)\n' "$member" "$mode"
  # Never accept a stale preexisting executable as a successful new build.
  if [[ -e "$root/$output" || -L "$root/$output" ]]; then
    echo "Preexisting executable path: $root/$output" >&2
    exit 1
  fi
  if [[ "$mode" == closure-reduced ]]; then
    # 0.0.26 refuses standalone main needs for a dependency package in
    # the full workspace. Build that root in its exact transitive dependency
    # closure; no source rewrite or alternate implementation.
    closure=$(python3 ci/check-layout.py --closure "$member")
    mapfile -t closure_members <<< "$closure"
    standalone="$reduced/$member"
    mkdir "$standalone"
    {
      printf 'Workspace { members: ['
      sep=''
      for package in "${closure_members[@]}"; do
        printf '%s"%s"' "$sep" "$package"
        sep=','
        mkdir "$standalone/$package"
        cp -- "$root/$package/"*.blood "$standalone/$package/"
        for file in "$root/$package/"*.blood; do
          cmp -- "$file" "$standalone/$package/${file##*/}"
        done
      done
      printf '] }\n'
    } > "$standalone/workspace.blood"
    (cd "$standalone/$member" && blood build --release --offline "$entry" -o "$root/$output")
  else
    (cd "$root/$member" && blood build --release --offline "$entry" -o "$root/$output")
  fi
  test -x "$root/$output"
done 3< ci/builds.tsv

# Independently executed native processes: frozen codec corpus, disposable
# initialization, durable object publication and public helper bundle.
python3 format/check_goldens.py format/pv2-codec
# Explicit data-only IV01 canonical/proof oracle; no repository activation.
python3 integrity-codec/check_oracle.py --blood "$(pwd)/integrity-codec/pebble-integrity-codec" --out "$reduced/iv01-oracle"
python3 -c 'import json,sys; assert json.load(open(sys.argv[1]))["passed"] == 1204' "$reduced/iv01-oracle/results.json"
python3 repo-foundation/test_integration.py --blood repo-foundation/pebble-repo
python3 durability/test_integration.py --blood durability/pebble-durability --init repo-foundation/pebble-repo
bundle="$reduced/bundle"
sh public-cli/install-bundle.sh "$bundle"
"$bundle/pebble-blood" --help
