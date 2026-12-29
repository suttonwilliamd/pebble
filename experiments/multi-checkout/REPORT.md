# Bounded multi-root-file guarded native checkout

Isolated production patch against source
274aa284ae81997c3bacc545883595963d7901c0 plus the already-qualified,
committed public checkout candidate. No shared-root source,
upstream, real user repositories or previously measured binaries
modified. User-facing interface remains checkout/recover-checkout;
only help expands its scope. No timed benchmark claims.

**Supported now:** same-tree no working change, or up to 32 clean
changed root-level ASCII portable regular files present in both
immutable trees; 64 MiB per file, combined original+target bytes
128 MiB. Aggregate arithmetic tested exact and overflow bounds;
no measured RSS or full 128 MiB workload claim. All files preflight
before semantically clean index normalization and journal publication,
independent exact original backups, canonical Go v5 sorted Files
array, indexed six-digit slots and v3 indexed tickets bound to full
intent SHA/target identity. All originals retained in sorted order
before any target install, then all installs in sorted order.
All-file slot/ticket and exact history/state checks before each move,
after durable install intent, before final HEAD CAS and journal
retirement. Native accepts optional exact original Go zero-byte
private probe directory; corrupted/foreign entries fail closed.
Prior guard order and deferred exact recovery maintained. The already
integrated verified manifest materialization API is reused for each
target/before image; no cache across transaction boundaries.

Conservative explicit refusal still includes additions/deletions,
nested changes, symlink/directory changes, non-root or alias paths,
missing/dirty selected leaf, substantive staged content, invalid
branches or marker, stale index, >32 files, oversized aggregate,
corrupt/malformed/out-of-scope journal, conflicting/foreign state.
No automatic native conflict reconciliation or fallback to Go. Actual
original Go explicit recovery in the test can abort/reconcile the
native-authored journal, preserve later foreign version, restore absent
unaffected originals and archive preimages, and report "requested
operation was NOT completed" despite CLI status 0. This is a
separate original-Go test, not a native automatic fallback.

## Verified

- Whole integrated source-only workspace: check passed.
- Native guarded checkout: **2/2** unit definitions, zero lint, release
  binary built.
- Original guarded checkout 71/71, public CLI 44/44, public checkout
  46/46 (one formerly unsupported clean multi-file test now succeeds).
- New **138/138** dedicated public native checkout checks:
  actual native raw-packed histories, three selected paths preserving
  unrelated dirty/untracked/hardlink content, exact modes/bytes/refs;
  each 0-based retain/install/ticket fail stage for every file
  (30 injected failures + retries); reciprocal actual pinned Go
  v5 recovery at first/middle/last retain/install plus journal/HEAD;
  native SIGKILL at middle retained/installed and final ticket;
  no-clobber and foreign edit refusal (including already-installed
  earlier leaf edited before later move); guard concurrency; corrupt
  backup, extra slot, re-encoded wrong path or ticket index refusal;
  actual original Go archive/abort after native foreign-edit refusal;
  mixed same-content/different-manifest Go-created Keep plus two
  replacements, native/native and both Go recovery directions;
  actual 32-file checkout passes and 33-file selection refuses.
- Original pinned Go fsck confirms every successful synthesized
  checkout/retry. No real personal data used.

See the exact test records under results/. This prototype is bounded,
not arbitrary Git replacement. No hostile atomic filesystem snapshot
guarantee under arbitrary non-cooperating mutation; guards and fresh
checks preserve versions and fail closed at observed conflicts.

## Reproduce

Apply two patches separately from a checkout with the committed public
checkout routing. If concurrent launcher changes exist, merge only
the help line in public-cli/main.blood. No package membership changes.

```sh
patch -p1 < multi-checkout-production.patch
patch -p1 < multi-checkout-qualification.patch
blood check --all-errors
blood lint pebble_guardedcheckout
blood test pebble_guardedcheckout --engine native
(cd guarded-checkout && blood build --release -o pebble-guardedcheckout)
(cd public-cli && blood build --release -o pebble-blood)
```

See guarded-checkout/README.md for all helper commands. Build
original Go b27e8fbd38d37e4f79c57dc45133321165f36f6e actual test helpers
in separate pinned Go source. The new fixture is intentionally under
testdata, not a production Go package; copy to the disposable original
source only for the test binary:

```sh
cp guarded-checkout/testdata/go_multifile_helper_test.go \
   /path/to/pinned/go-source/internal/repository/blood_multifile_helper_test.go
(cd /path/to/pinned/go-source && go test -c -o /path/to/go-multifile-helper ./internal/repository)
python3 guarded-checkout/test_multifile.py \
   --go /path/to/pinned/original/go-pebble \
   --go-multifile-helper /path/to/go-multifile-helper \
   --report guarded-checkout/multifile-results.json
```

The occurrence helper invokes actual original Go Repository.Checkout
and Recover with its real instance-local fault seam; mixed Keep
fixture uses original storev2 constructors and branch CAS. It is never
included in the eleven-executable runtime bundle. All fixture paths
are passed explicitly; no environment-specific absolute paths required.
