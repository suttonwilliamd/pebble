# Public native guarded-checkout routing

Isolated source/export from integrated Pebble Blood source
274aa284ae81997c3bacc545883595963d7901c0, with integrated restore-session
optimization. No actual repositories, upstream writes, measured
executables, or shared-root source changed. Existing guarded-checkout
writer is unchanged. This patch only exposes its qualified narrow
checkout and v5 recovery operations in the public launcher:

- pebble-blood checkout <repo> <existing-short-branch>
- pebble-blood recover-checkout <repo>

Direct exec of colocated native pebble-guardedcheckout, exact arguments,
stdio, signals, return/uncertainty status retained; no shell, PATH
lookup, generic recovery detection, Go fallback or automatic repair.
Existing explicit recover-root and recover-nested route to v4 helpers.
Checkout helper must see coherent exact Go v5 checkout journal to resume;
a v4 journal or mismatched state fails closed. Refuse unqualified cases
rather than attempt fallback. Exact helper bounds in guarded-checkout
README: committed existing HEAD/target branch, verified staging-v1
index, same canonical tree with working files untouched or one clean
changed root-portable regular file present in both trees. No arbitrary
revision/detached checkout, branch creation, addition/deletion, nested
or multiple changes, changed symlink/dir, substantive staged changes,
unsafe live edits, general conflict resolution.

The installer now checks and copies **eleven** matching native release
executables, including guarded-checkout, and still requires a new
destination. No generic unsupported command fallback; absent helper
returns 127. Native helper's error/uncertainty semantics unchanged.

## Qualification

- Full combined source-only workspace check passed.
- Two public launcher native route unit tests, zero lint.
- Existing 44/44 public bundle integration checks pass, changing only
  the negative unsupported checkout example to unsupported merge.
- New 46/46 public checkout integration checks on actual native-created
  raw packed synthetic histories:
  - exact matching eleven binaries/installer no-clobber and preflight;
  - same tree dirty/missing preservation; one clean regular replacement
    with executable-mode and symbolic branch update; every unrelated
    working inode/byte, object/ref/catalog inode/byte retained;
  - dirty or deleted leaf, symlink/directory/case alias, substantive
    staged content, missing/tag/full-head/HEAD selectors, additions/
    deletions, multi/nested changes fail without journal mutation;
  - native v5 journal uncertainty, wrong v4 or generic recovery refuses,
    explicit recover-checkout succeeds; v4 root restoration still
    creates, refuses checkout recovery, then resumes through old route;
  - pinned actual original Go recovery on native-created v5 at
    journal-published and install-published, reverse original Go fault
    helper-produced v5 native public recovery at both seams;
  - foreign later edit, independent preimage and active journal retained;
    SIGKILL through public exec and exact recovery;
  - PATH spoof ignored, absent native helper exit127, help correct.
  - actual original Go fsck/status after successful native checkouts and
    reciprocal recovery.
- Existing standalone guarded checkout implementation remains unchanged
  (previous independent qualification 71 cases). No benchmark claim.

Tests use temporary synthetic native repositories only. The launcher
and guarded checkout, root and nested restore native helpers were rebuilt
in the isolated source copy at the current integrated source. Other
previously qualified matching helper binaries copied from the original
checkout build; exact build hashes captured separately.

## Reproduce

Apply public-checkout.patch to a separate source checkout at the source
above. It is limited to public-cli/main.blood, install-bundle.sh,
test_integration.py, README.md, .gitignore and new test_checkout.py.
No workspace membership or other source changes needed. Build using
pinned Blood 0.0.26/native Clang 19, and all matching eleven release
helpers per package READMEs. For actual old Go fault helper, follow
single-restore README to build original pinned Go
b27e8fbd38d37e4f79c57dc45133321165f36f6e repository test binary in an
isolated source checkout; it must include TestWorktreeProcessHelper.

```sh
patch -p1 < public-checkout.patch
blood check --all-errors
blood lint pebble_public
blood test pebble_public --engine native
(cd public-cli && blood build --release -o pebble-blood)
(cd guarded-checkout && blood build --release -o pebble-guardedcheckout)
sh public-cli/install-bundle.sh /path/to/new-bundle
python3 public-cli/test_integration.py --go /path/to/old-go-pebble \
  --report public-cli/public-cli-results.json
python3 public-cli/test_checkout.py --go /path/to/old-go-pebble \
  --go-helper /path/to/pinned/go-restore-helper \
  --report public-cli/checkout-results.json
```

The test helper is for synthetic qualification only; no Go binary is
installed in the production native bundle. No user repositories touched.
