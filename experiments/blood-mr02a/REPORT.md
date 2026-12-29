# MR-02a native immutable local reconciliation receipt — qualified WIP

**Implemented and qualified initial MR02 receipt creation and inspection only.** Source base 5a1ecb5797f3b996aab6f6788a6b4bb9f5e7bb74, Linux Blood 0.0.26 / Clang19. Production patch adds receipt.blood and publication.blood and changes only the reconciliation-preview package FFI declaration and standalone command dispatcher. The original MR01 preview algorithm is unchanged; no changes to v2 format, source repositories, refs, index, worktree or public CLI. No push. Four exact production source files and patch, base/final source hashes and binary hash preserved.

## Results

- Full isolated workspace typecheck passed; one native definition passed. Lint retained existing MR01 advisory (80-byte Entry Copy structure, unchanged), no new findings.
- Existing MR01 differential against actual stock Git and pinned qualified Go: eight successful semantic scenarios (disjoint, binary conflict, ancestor/fast-forward/equal, multiple bases, unrelated and namespace conflicts); four explicit refusals; exact clean tree bytes/modes and binary conflict stage parity; original dirty workspace unchanged.
- **83/83 MR02a receipt cases** passed: normalized selector digest identity, exact pinned target/topic/base and conflict evidence; deterministic cross-copy equality; stale target/HEAD, missing selector, historical explicit IDs; refusal of unrelated/multibase, malformed and unsafe paths, bad checksums/version/kind, rehashed forged evidence, oversized/FIFO/symlink; same-address collision protection; concurrent identical and distinct plans; four prepublication and three postpublication fault points, five forced SIGKILL seams; two explicit reaffirmation fault points and exact retries; observed stale selector, directory/root rebound, modified temp, foreign publication race and same-byte inode replacement. Source fixture metadata/worktree bytes/modes/inodes observed unchanged by plan commands; pinned Go fsck succeeds.
- **4/4 independent raw-packed receipt scenarios**: generated MR01 imported history's 56 canonical objects packed into a fresh disposable native-format repo via actual native pack writer (exact fixture marker/refs/index copied for test only). Actual Go fsck verifies the packed history. Disjoint, binary conflict and namespace-conflict plan receipts are byte-identical across loose and packed representations, cross-store inspect succeeds; corrupted pack refuses historical inspection without mutation. Not a claim native created the imported commit history.

Runtime commands and format, constraints, recovery and limitations defined in DESIGN.md. Tests use disposable copies only. Exact external immutable address covers selectors, pinned graph IDs and canonical MR01 evidence; inspect rerenders with immutable IDs, so a checksummed invented conflict variant is invalid. Named stale/unavailable state is historical observation and exit 4; never integration approval. Publish no-replace and file/directory fsync; separately named reaffirmation for complete crash-visible receipts. No resolution edits/family pointer, sealed candidate, GC root, arbitrary hostile concurrent mutation guarantee, true power-loss test, team authentication, remote or performance claim.

## Artifact layout

Use mr02a-receipts.patch or the four source files under src/reconcile-preview/. Exact baseline/final source hashes relative to src/, binary digest relative to artifact root. Reproduce with DESIGN.md, existing MR01 differential script, test_receipts.py, test_packed_receipts.py and exact external oracle/fixture-only native pack/init binaries. Raw test outputs results.json, packed-results.json, mr01-regression/report.json and test-results.log. No generated fixture, executable or actual user repo is part of public artifact list.

Packed test reproduction after MR01 fixture generation:

    python test_packed_receipts.py --native /path/to/pebble-reconcile-plan \
      --go /path/to/qualified/Go-reconcile-reference \
      --pack /path/to/native-packwriter --init /path/to/native-init \
      --fixture /path/to/generated-MR01/pebble --report packed-results.json
