# Pebble Blood Studio dogfood bundle — Linux
Exact experimental source 3b9e7fbf498cdda52b1fc8fe29d55e3adc64900b, based on the guarded 7fc40d5 implementation, with new exact read-only fast format commit metadata/tree/review queries. The nine primary release helpers were rebuilt from that source and compared byte-for-byte with the independently tested isolated bundle; the strict single-restore auxiliary is the original separately qualified binary, retained deliberately (a fresh rebuild was different and not used). No release, default migration, or production readiness claim. Preserve your original Git repository and previous guarded bundle.

**Compatibility:** Linux x86-64 ELF, dynamic glibc; see exact tested symbol requirements in package evidence. Native Windows/WSL not validated. Run in a Linux shell using a user-writable local directory. Git and Python 3 required for the seed/branch convenience scripts and branch test.

```bash
tar -xzf pebble-studio-linux-x86_64-3b9e7fb.tar.gz
cd pebble-studio-linux-x86_64-3b9e7fb
sha256sum -c SHA256SUMS
bash smoke.sh "$PWD"
python3 test-playground-branch.py "$PWD"
```

For actual safe dogfood, see SEED-DOGFOOD-README.md; use the same pinned-snapshot seed script on a **new** directory, outside the original Git project. The new optional `pebble-playground-branch.py` wrapper extends existing daily commands, with read-only checkout preview and same-tree branch commands. Example after seeding:

```bash
BUNDLE="$PWD"
PLAYGROUND=~/pebble-playground
python3 "$BUNDLE/pebble-playground-branch.py" --bundle "$BUNDLE" --playground "$PLAYGROUND" branch-create lab
python3 "$BUNDLE/pebble-playground-branch.py" --bundle "$BUNDLE" --playground "$PLAYGROUND" checkout-plan lab
python3 "$BUNDLE/pebble-playground-branch.py" --bundle "$BUNDLE" --playground "$PLAYGROUND" branch-switch lab
```

Checkout preview is not a transaction or authorization to modify files. Actual checkout still supports the original bounded clean root-only replacements, with no general divergent nested checkout, merge or remote. Strict Studio audit before and after a query is intentionally correctness-first, not a speed optimization. Existing writers unchanged. Full smoke and branch tests create and remove only disposable test repositories.

Source and evidence: https://github.com/suttonwilliamd/pebble/tree/3b9e7fbf498cdda52b1fc8fe29d55e3adc64900b/experiments/dogfood-labs-20261231/studio-fast-review
