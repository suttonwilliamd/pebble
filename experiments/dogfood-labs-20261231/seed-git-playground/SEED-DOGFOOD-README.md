# Seed a safe Pebble playground from a Git commit

For Linux x86-64 using the previously tested guarded bundle at 7fc40d5. This utility does **not** convert an existing repository, change Git history, or set up remotes. It reads a single pinned *committed* Git snapshot and creates a separate Pebble working copy; uncommitted or untracked changes are intentionally excluded. The source remains untouched.

Save `seed-dogfood-from-git.py` beside the extracted bundle or anywhere accessible, and run:

```bash
python3 seed-dogfood-from-git.py \
  --bundle ~/pebble-guarded-linux-x86_64-7fc40d5 \
  --git-repo ~/projects/your-project \
  --ref HEAD --output ~/pebble-playground
```

For a large repository, optionally add e.g. `--subtree blood-port --subtree internal` to select only committed directories, retaining their root-relative names.

Use a **new directory outside** the original Git repo. Parent directory must exist. This is a conservative dogfood helper: maximum 1,000 regular files, 128 MiB of blob content, and 96 KiB selection arguments. It rejects unsupported symlinks, submodules, case-folding collisions, reserved/unsafe paths and empty snapshots before creating output. Git attributes/smudge/export filters aren't applied: the script copies exact committed blob bytes, including binary files. Git executable bits are applied to the playground files. It runs Pebble ADD, COMMIT, full fsck and reads back every committed file with `show HEAD -- path`, verifying the original SHA-256 and length. Per-file readback can be slow. A successful manifest records the source Git commit and hashes of all verified committed file contents, but does not claim historical Git metadata, commit IDs or every filesystem attribute are replicated.

On failure, the script retains only its newly created playground for inspection; no existing destination is overwritten or removed. Keep the original Git repository and backups. Retain the private intent directories. This is explicitly an experimental branch, not a production migration.

After PASS, the Pebble repository lives at `~/pebble-playground/repo`. Use the bundle's existing smoke/demo commands to make edits and practice staging, committing, status, diff, and recovery there. Use new 0700 intent directories for each new ADD and COMMIT; retain prior directories for exact retry. The copied tree has one independent Pebble commit, not the original Git history. Do not use it as your only repository copy.

The tests use an independent tiny disposable Git fixture with binary, Unicode, space-containing, hidden and executable files, dirty/untracked source files, path/collision refusal, and a pinned older ref. Native Windows/WSL execution remains untested; Python and Git must be available locally.
