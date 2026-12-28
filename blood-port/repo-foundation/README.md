# Pebble Blood: repository foundation

Experimental standalone Linux x86-64 package for **initialization and
read-only repository discovery**, against Pebble Go commit
`b27e8fbd38d37e4f79c57dc45133321165f36f6e`. This is the first part of a
side-by-side rewrite, not a replacement CLI or production/backup tool.

## Build

Use the official Blood v0.0.26 toolchain and Clang >=16:

```sh
blood check
blood test
blood lint
blood build --release -o pebble-repo
python3 test_integration.py --blood ./pebble-repo
# Optional: use a Go Pebble CLI built at the pinned commit.
python3 test_integration.py --blood ./pebble-repo --go /path/to/pebble
```

Run the resulting executable only in disposable worktrees during this stage:

```sh
mkdir /tmp/pebble-foundation-example
cd /tmp/pebble-foundation-example
/path/to/pebble-repo init
mkdir subdir
cd subdir
/path/to/pebble-repo discover
```

The latter prints the physical root and symbolic ref, one per line. It is
an experimental diagnostic subcommand; the Go CLI performs discovery
internally before delivering ordinary commands.

## Verified

* The Go CLI initialized layout, modes and exact bytes match Blood: 0700
  `.pebble/`, `objects/`, `refs/`; 0600 `format`, `HEAD`, empty persistent
  `write.guard`; 0644 default `.pebbleignore`. Existing user files are kept.
* Exact new marker is `pebble-format 2\nrequires filesystem-v1\n`; symbolic
  HEAD is `ref: heads/main\n`. Discovery also accepts the exact original
  format-2 and both staging-v1 markers. Unknown markers fail closed; no
  implicit migration or repairs.
* The nearest .pebble entry must be valid, including ordinary (not symlink)
  metadata directories, bounded regular files and legal symbolic HEAD.
  Malformed nested repositories never silently fall back to a parent.
* Anchored Linux directory descriptors, nofollow reads, O_EXCL creation and
  a staging directory with fsync-before-publication. Linux
  `renameat2(..., RENAME_NOREPLACE)` atomically publishes initialization
  without replacing even a pre-existing empty target. The initializer
  refuses existing/partial metadata and stale lock/stage names
  case-insensitively; persistent `write.guard` is never unlinked.
* Native tests: format marker grammar, ref grammar, no-replace primitive
  with inode checks on both directories. Check + 3/3 tests + lint 0 + release
  build passed.
* 39 disposable integration scenarios passed with the pinned Go binary:
  exact mode/content parity; Go branch/status/fsck after Blood init; Go
  stage/commit/branch/checkout on that Blood-created repo; Blood discovery of
  both Go-created and Go-advanced refs. Edge scenarios include nonempty
  worktree, reserved case aliases, old/unknown markers, malformed HEAD,
  linked/FIFO metadata, ignore symlink/dir/file preservation and 12 concurrent
  initializers (exactly one winner); no failed request mutated tested state.

## Deliberate limitations and future acceptance gates

* Linux-only because of the explicit renameat2 capability and Linux flag
  constants. It fails closed on an unsupported no-replace filesystem/kernel;
  we must separately implement equivalent macOS/Windows primitives.
* This foundation creates no actual version-control objects and does not
  implement staging, commit, refs, branch switches, checkout, recovery,
  object validation, or synchronization. Returning a symbolic HEAD from
  discovery does not imply a verified commit or dependency graph.
* No automatic cleanup after failed publication. A reserved lock/stage from
  an interruption is intentionally retained to fail closed for inspection,
  rather than risk deleting a foreign entry. Recovery UX and fault-injected
  interruption tests are required before broader use. Successful init clears
  our own lock after checking its identity; sync errors after publication are
  not yet separately typed as publication-uncertain.
* Practical coarse identity checks are not a complete hostile-concurrent-
  namespace defense: an unrelated actor with worktree access can race names
  between checks/syscalls; Go parity on independent path mutation is not
  exhaustively tested. Existing ordinary metadata is not replaced, but
  discovery is not an immutable snapshot lease and should not be used as
  authorization for future writes without reopening/revalidating.
* Tested on Linux disposable fixtures only. No power-loss qualification,
  adversarial concurrent rename fault injection, real asset migration or
  Windows/Linux interchange beyond the verified empty repository and
  successful Go workflow shown above.
