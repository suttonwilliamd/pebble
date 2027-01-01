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

## Less repetitive daily commands

The optional `pebble-playground.py` convenience wrapper uses the same exact guarded CLI and your separate seeded playground. It creates and retains unique private native intent directories automatically, never stages unspecified work, and keeps existing ADD/COMMIT recovery semantics. It doesn't provide implicit restore, checkout, remotes, a Git migration or production support.

Set shell variables to your own local paths and invoke the wrapper:

```bash
BUNDLE=~/pebble-guarded-linux-x86_64-7fc40d5
PLAYGROUND=~/pebble-playground
python3 pebble-playground.py --bundle "$BUNDLE" --playground "$PLAYGROUND" status
python3 pebble-playground.py --bundle "$BUNDLE" --playground "$PLAYGROUND" diff
python3 pebble-playground.py --bundle "$BUNDLE" --playground "$PLAYGROUND" add src/file.txt
python3 pebble-playground.py --bundle "$BUNDLE" --playground "$PLAYGROUND" commit "My change" --author "Your Name" --email "your@example.invalid"
python3 pebble-playground.py --bundle "$BUNDLE" --playground "$PLAYGROUND" fsck
```

Edit files inside the playground's `repo/` directory, not the original Git repo. Rename/move is not automatic: perform an explicit add and, if appropriate, an explicit `--delete old/path` after removing the old tracked file in the playground. `add` accepts multiple explicit paths and repeated `--delete`. Commit identity defaults to a disposable Dogfood identity if omitted. Use quotes around paths containing spaces. For option-like paths, use `--` before positional files. The wrapper supports `status`, `diff`, `log`, `fsck`, `show REVISION [PATH]`, `add FILE...`, `commit MESSAGE`, and `resume OPERATION_ID`.

Each write reports its operation ID and retains a mode-0700 directory under the playground's `operations/`. If a write is interrupted and an intent was durably prepared, use the exact reported ID with `resume`; the underlying native CLI may refuse a stale or incomplete intent. Do not delete evidence or blindly retry a different selection. The wrapper never automatically retries or purges prior intent directories.

Verification: a disposable local fixture passed explicit stage/add/delete/commit, both exact successful-intent reaffirmations, native injected interruption after pack publication followed by exact wrapper resume, invalid/duplicate selection refusals, and unrelated dirty-file preservation. A separate disposable copy of the same verified real 400-file Blood source playground passed a selected edit, new binary file, explicit deletion, retained unrelated dirty bytes, strict fsck, and byte/hash readback of every committed file; original seeded repository and its intent directories were unchanged. This is workflow convenience evidence, not a speed benchmark or proof for untested platforms.
