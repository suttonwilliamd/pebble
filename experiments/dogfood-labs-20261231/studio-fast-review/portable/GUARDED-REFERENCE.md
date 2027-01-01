# Pebble Blood guarded Linux dogfood (2027-01-01)

This is the exact recommended guarded experimental native Linux build from source commit 7fc40d53f288230540bdff3f26d150d796c5bf3f, not the newer optional cap128 or write labs. It is a prebuilt bundle, not a release and not a migration tool. All helper files are required in the same directory. The source remains on GitHub; no Blood compiler is needed to run these already-built Linux executables.

**Compatibility:** x86-64 Linux ELF, glibc symbol requirements up to GLIBC_2.34, dynamic libc and Linux loader. That is a binary inspection result, not a guarantee for every distribution. Verified in the Dot Linux environment. Native Windows and WSL execution have not been verified. On a Linux shell or WSL, extract into a Linux filesystem (not an existing Git project), then try the included disposable smoke. Keep originals and Git backups. Do not make this your only repository copy.

```bash
tar -xzf pebble-guarded-linux-x86_64-7fc40d5.tar.gz
cd pebble-guarded-linux-x86_64-7fc40d5
sha256sum -c SHA256SUMS
bash smoke.sh "$PWD"
```

The smoke creates and then removes a fresh temp repository. It verifies init, explicit ADD, resume, commit, resume, status/DIFF/log/show, selected restore (retains unrelated dirty work), same-tree branch creation/switch and full fsck. The explicit experimental v2 marker is only applied inside that temp repo.

For a manual disposable repository, run the commands in smoke.sh as a reference. Note explicit --file selection, external private mode-700 intent directories retained for retry, explicit commit identity/time/message, no implicit conversion. General merges/remotes and native Windows are not qualified. Same-tree switch and limited guarded checkout only; preserve the original. Do not run in a real working Git tree.

Source: https://github.com/suttonwilliamd/pebble/tree/7fc40d53f288230540bdff3f26d150d796c5bf3f
Build guide: https://github.com/suttonwilliamd/pebble/blob/7fc40d53f288230540bdff3f26d150d796c5bf3f/experiments/dogfood-labs-20261231/diff-directory-proof/full-confirm/DIFF-DOGFOOD-20270101.md
Benchmark preview: https://william64.com/lab/pebble-7fd6c2a91b4e.html
Latest continuation: https://github.com/suttonwilliamd/pebble/blob/c76e89086a42bf1cc2f00d9af6626563f91da037/experiments/dogfood-labs-20261231/JAN1-DOGFOOD-CONTINUATION.md

The included SHA256SUMS includes the nine validated helpers plus the unchanged strict auxiliary single-restore helper and this README/smoke script. The source's qualification report contains the original nine-helper SHA manifest and all previous safety/timing results. No claim of universal Git parity: ordinary writes and all-dirty DIFF still often slower.
