#!/usr/bin/env bash
set -euo pipefail
C=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
# Activated Blood 0.0.26/Clang19 externally.
for variant in old new;do
 root="$C/$variant/blood-port"
 reduced="$C/$variant/closure-reduced";mkdir -p "$reduced"
 while IFS=$'\t' read -r member entry output mode;do
  case "$member" in format-cli|repo-foundation|ingest|staging|packed-ref-writer|stage-transport|stage-writer-cli|add-workflow|commit-intent-cli|commit-writer|inspection|diff-log|single-restore|nested-restore|guarded-checkout|commit-workflow|public-cli) ;; *) continue;; esac
  test ! -e "$root/$output"
  if [[ "$mode" == closure-reduced ]];then
    closure=$(python3 "$root/ci/check-layout.py" --root "$root" --closure "$member");mapfile -t closure_members <<< "$closure"
    standalone="$reduced/$member";mkdir "$standalone"
    { printf 'Workspace { members: [';sep='';
      for package in "${closure_members[@]}";do printf '%s"%s"' "$sep" "$package";sep=',';mkdir "$standalone/$package";cp "$root/$package/"*.blood "$standalone/$package/";done
      printf '] }\n';} > "$standalone/workspace.blood"
    (cd "$standalone/$member" && blood build --release --offline "$entry" -o "$root/$output")
  else
    (cd "$root/$member" && blood build --release --offline "$entry" -o "$root/$output")
  fi
  test -x "$root/$output"
 done < "$root/ci/builds.tsv"
 sh "$root/public-cli/install-bundle.sh" "$C/$variant/bundle"
 (cd "$C/$variant/bundle";sha256sum * > "$C/$variant/binary-sha256.txt")
done
