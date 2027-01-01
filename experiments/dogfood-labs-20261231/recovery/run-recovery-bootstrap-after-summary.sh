#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r"
for i in $(seq 1 240);do
 if [[ -f summary-16m-retry.log ]] && grep -q '^PASS 36 exact healthy-worktree summary status comparisons' summary-16m-retry.log;then
  bash reproducibility/bootstrap-debian-trixie.sh "$r" --verify-only > recovery-bootstrap-verify.log 2>&1
  root="$r/reproducibility-clean-test";mkdir "$root";mkdir "$root/downloads"
  # Copy immutable, pinned downloads only (no existing install, no user data).
  cp downloads/blood-0.0.26-linux-x86_64.tar.gz downloads/install.sh "$root/downloads/"
  for x in clang go;do while IFS=$'\t' read -r p hash version;do cp "downloads/${p##*/}" "$root/downloads/";done < reproducibility/"$x-packages.tsv";done
  bash reproducibility/bootstrap-debian-trixie.sh "$root" > recovery-bootstrap-clean.log 2>&1
  source "$root/environment.sh"
  bash labs/experiments/dogfood-labs-20261231/dogfood-start/build-qualified-dogfood-bundle.sh "$r/baseline" "$root/bundle" > recovery-bootstrap-build.log 2>&1
  bash labs/experiments/dogfood-labs-20261231/dogfood-start/dogfood-smoke-b27420b.sh "$root/bundle" > recovery-bootstrap-smoke.log 2>&1
  exit 0
 fi
 if grep -q 'Traceback (most recent call last)' summary-16m-retry.log 2>/dev/null;then exit 1;fi
 sleep 5
done
exit 2
