# Moving between Git and Pebble

Pebble converts to and from Git repositories natively: it reads and writes
Git's on-disk object format itself and never runs Git or fetches over the
network. Git remains a separate tool you can keep using alongside.

## Import a Git repository

    pebble git import <git-repository> <new-pebble-directory>

- `<git-repository>` is a local Git working tree (with `.git`) or a bare
  repository. To import from a server, clone it with Git first and import the
  clone; URLs are refused rather than fetched.
- `<new-pebble-directory>` must not exist. The repository is built and verified
  privately and published there only when complete; a refused or failed import
  leaves nothing behind.
- Every branch and tag is imported, with the Git repository's `HEAD` branch as
  Pebble's `HEAD`, and that branch's files are written to the new working tree.
  Remote-tracking refs, notes and stashes are ignored (the count is reported).

Preserved exactly: every file's bytes and path, the executable bit, symbolic
links, commit parents (including merges), author and committer names and
emails, author time and time-zone offset, and messages. A record of the mapping
from Git commit names to Pebble commit IDs is kept in `.pebble/git-import.json`.

Reported, not silently kept:

- Signatures and other extra commit headers (`gpgsig`, `encoding`, `mergetag`)
  are not stored by Pebble; their count is printed.
- Pebble records one time per commit, the author's. Commits whose committer
  time differs (rebased or amended work, web merges) keep the author time; their
  count is printed.
- Annotated tags become plain tags of their commits; tags of trees or blobs are
  skipped and named.

Refused, with the commit or path named, and nothing created:

- paths Pebble cannot represent portably on every supported system (for
  example a `.pebble` directory, Windows reserved names such as `CON`, names
  ending in a dot or space, or names differing only in case);
- submodules; messages or identities that are not UTF-8 text without control
  characters (including carriage returns), or are over 64 KiB; more than 64
  parents;
- SHA-256 repositories, repositories using alternates, and linked worktrees;
- on Windows, a `HEAD` branch containing executable files, because Pebble
  cannot check out the executable bit there (import on Linux or macOS instead).

## Export to Git

Inside a Pebble repository:

    pebble git export <new-git-directory>

This writes a new **bare** Git repository (it must not exist, and must be
outside the Pebble working tree) containing every branch and tag (as
lightweight tags) and `HEAD`. Use it with stock Git, for example
`git clone <new-git-directory> work`. Sub-second commit times, which Git cannot
record, are rounded down to the second and counted.

## Round-trip integrity checks

The test `TestGitImportExportRoundTrip` (in `cmd/pebble/git_exec_test.go`) runs
the real `pebble` binary with no Git on its `PATH` against a repository built
with stock Git, and checks:

1. **Import is complete and exact.** The source has text, binary (with NUL
   bytes), empty, Unicode-named and deeply nested files, an executable file and
   a symbolic link (set through Git's index so they work on every system), a
   second branch, a merge commit, a lightweight and an annotated tag, and was
   packed with `git gc --aggressive` (pack files, deltas and packed-refs) before
   one more loose commit. After `pebble git import`, the commit count equals
   `git rev-list --all --count`, `pebble status` is clean, `pebble fsck` passes,
   both branches exist, and every file of every branch and tag tip read with
   `pebble show` is byte-identical to `git show`.
2. **Export is valid Git.** `git fsck --strict` passes on the exported
   repository, `HEAD` is the same branch, and `git clone` of it produces the
   same bytes.
3. **History round-trips bit for bit.** The exported `main`, `feature` and `v1`
   point at the **same commit names** as in the original repository. Because a
   Git commit name is the SHA-1 of its tree, parents, identities, times and
   message, this proves that every tree, mode, parent, identity, time and
   message survived Git → Pebble → Git unchanged. (The annotated tag `v2`
   exports as a lightweight tag of the same commit.)

`TestGitImportRefusesWhatItCannotRepresent` checks the refusals above (URLs, a
`.pebble` path, an existing destination, Windows executable files), that a
refused import leaves no destination or staging directory, and that a commit
with a signature imports with the dropped header reported.

Commits round-trip to identical names when they have no extra headers and the
same author and committer time; others round-trip with the reported losses.
