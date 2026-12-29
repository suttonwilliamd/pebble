# Native reconciliation immutable receipt (MR-02a)

Experimental first part of MR-02 on top of qualified MR-01 native preview, source 5a1ecb5797f3b996aab6f6788a6b4bb9f5e7bb74. A local historical plan receipt only, no resolution revisions, family pointer CAS, candidate seal, application, merge commit, materialization, checkout, ref writes, remote push, or GC roots. Existing v2 format and MR-01 preview output unchanged. A future GC policy must preserve inputs; external receipt alone does not ensure later object availability. Missing objects fail inspection.

## Commands

    pebble-reconcile-preview preview /absolute/repo main topic
    pebble-reconcile-preview create-plan /absolute/repo main topic /absolute/existing-external-dir
    pebble-reconcile-preview inspect-plan /absolute/repo /absolute/existing-external-dir mrplan:sha256:...
    pebble-reconcile-preview reaffirm-plan /absolute/repo /absolute/existing-external-dir mrplan:sha256:...

External directory must already exist, not be source worktree or descendant, and explicit path cannot traverse symlinks or dot-dot components. Fixed digest-derived filename rather than arbitrary filename input. Plan identity portable across exact histories and same selector observations, not tied to machine/inode/absolute path. Source and destination directory bindings checked per operation; no source metadata or worktree writes.

Branches normalize to exact heads/... spelling; HEAD records symbolic branch and pinned typed commit; explicit typed IDs are historical pinned inputs without branch authority. Caller retains returned mrplan:sha256:<digest>, required for inspection/reaffirmation. Ordered target/topic; exactly one verified maximal common ancestor required. Unrelated and multiple-base previews still available in MR01 but MR02a creation refuses. MR01 limitations apply (portable ASCII, conservative namespace clashes, no text/rename inference).

Output: five receipt lines (plan-id, plan-state, plan-operation, target-selector, topic-selector), then exact legacy MR01 TSV bytes including typed target/topic/base, full per-path variant evidence and selections, collision groups. Current means observed named selectors currently match; not a lease, transaction or integration authorization. Stale means a live selector moved, unavailable means live selector cannot be verified. Historical evidence remains inspectable, never silently updated. Exit status 0 current, 4 verified historical stale/unavailable, 1 invalid/pre-publication failure, 3 uncertain durability or postpublication failure. Create that sees stale input before publication refuses; selector moving after publication leaves exact historical receipt intact. Changed selectors yield new digest and leave old record unchanged.

## Receipt bytes

- Eight-byte ASCII domain magic PBMRPLAN; big-endian u32 version 1.
- Target and topic selector in order: u8 kind (0 explicit ID, 1 branch, 2 HEAD), big-endian u32 selector name length (0 for explicit, at most 4096; canonical valid heads name otherwise), raw UTF-8 name, exact 33-byte typed commit ID (type 5 + SHA-256 digest).
- Big-endian u64 evidence length (bounded 16 MiB), exact MR01 deterministic TSV UTF-8 payload.
- SHA-256 of all prior bytes (32 bytes). Domain magic, version, selectors, pinned IDs and full evidence bound. Filename plan-<64 lowercase hex>.mrplan, identity mrplan:sha256:<64 lowercase hex>.

External versioned receipt, not v2 object type. Untrusted parser checks exact frame, bounds, version, selector grammar, typed commit kind, digest, caller-retained identity and canonical re-encoding. Inspect independently re-verifies pinned reachable history and rerenders exact evidence using pinned IDs; checksum-only forged evidence rejected. Valid stale receipts cannot mutate anything.

## Durability and concurrency

Create builds evidence then resolves current selectors again. Publish in external dir: random exclusive 0600 temporary, full write, file fsync, close, fresh source/destination bindings and complete historical evidence/selector revalidation, stage identity and exact bytes, Linux renameat2 NOREPLACE, final filename identity/bytes, directory fsync, recheck bindings/bytes. Identical concurrent writer wins publication; loser accepts only byte-exact same receipt and freshly fsyncs file+directory. Foreign same-name occupant refused, never replaced. Different plans coexist. Exact retry reaffirms existing bytes without replacement. Crash before rename can leave unreferenced .pebble-plan-tmp-* file, ignored by reads/creation; no automatic deletion of unknown files. Crash after rename leaves complete visible receipt; deterministic digest recoverable from exact name, explicit reaffirmation repeats verification and barriers without replacement. Selector change after rename may make receipt stale; explicit stale reaffirmation supported. Injected nonkill failures clean up only writer's temporary inode, not foreign files.

Linux prototype, not true power-loss/device or hostile arbitrary concurrent mutation guarantee. Anchors and explicit checks detect observed changes; no cross-repo global lock and no source mutation. Separately qualified resolution revision and mutable family pointer expected-old CAS, GC protection, guarded candidate seal and checked-out integration remain future milestones. No production or Git-superiority claim.

## Reproduce

Use exact isolated source, Blood 0.0.26 / Clang19 Linux, reduced workspace format/reconcile-preview:

    blood check --all-errors
    blood lint pebble_reconcile_preview
    blood test pebble_reconcile_preview --engine native
    (cd reconcile-preview && blood build --release --offline pebble.reconcile.main -o pebble-reconcile-preview)

Rerun existing MR01 verify_native.py differential against stock Git and qualified Go reconcile-reference binary with new disposable output directory only. Use generated Pebble fixture as read-only input to MR02a harness (copies it, mutates disposable copies only):

    python test_receipts.py --native /path/to/pebble-reconcile-preview \
      --go /path/to/qualified/Go-reconcile-reference \
      --fixture /path/to/generated-MR01/pebble --report results.json
