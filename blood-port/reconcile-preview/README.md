# Native reconciliation preview (MR-01, experimental)

Native Blood standalone helper, separate from public dispatcher; requires the
existing pv2 format package. This is not merge, branch publication, text or
binary automatic conflict resolution, rebase, or remote collaboration.
ASCII portable paths only (non-ASCII explicitly refused). No rename inference;
path-level clean classification is not a published merge result. Filesystem
normalization aliases require later materialization preflight. Immutable target
and topic observations are not transaction pins.

Integration path: add this directory at blood-port/reconcile-preview, append
"reconcile-preview" to blood-port/workspace.blood members. No changes to
public CLI, other packages or Go source required. The pv2 dependency's exact
tested source SHA256s are recorded; check these or rerun native fixture suite
against the intended newer codec if they differ.

From blood-port:

    blood check pebble_reconcile_preview
    blood lint pebble_reconcile_preview
    (cd reconcile-preview && blood build --release -o pebble-reconcile-preview)

Invoke (separate executable, repository path explicit):

    ./pebble-reconcile-preview preview /path/to/repo main topic

Output is deterministic version-1 tab-separated records:
schema, strategy, target and topic typed IDs, zero or more base IDs,
relation, outcome, paths (path, disposition, base/target/topic/selected
variants), zero or more collision groups. A variant field is "-" for
absence or comma-separated typed manifest ID, mode, length and raw SHA256.
Portable ASCII names reject controls including tabs. A nonzero error prints
no successful plan, and no source state is modified. This native format
is intentionally smaller than the Go JSON reference. The oracle parser
in verify_native.py compares every native semantic field against Go JSON.

Graph root verification uses existing verified native format package reads;
bounded iterative ancestor traversal finds maximal common ancestors in a
linear scan. Unrelated histories and multiple maximal bases produce explicit
unsupported outcomes. Each candidate path is compared by presence, mode,
length and verified raw checksum; selected manifest identities are exact.
Conservative namespace conflicts group case/prefix aliases. No refs, index,
working files or plans are written.

## Evidence

Standalone helper typecheck and native release build passed. Native lint reports
one advisory (Entry is an 80-byte Copy struct versus 64-byte threshold); the
bounded preview uses value copies of exact small immutable typed records and
does not advertise latency. No hide/suppress. Existing verified format
dependency is used without modification.

Actual stock Git created a mixed source/binary test repo, imported to Pebble
using separately built Go reference. The helper and Go reference matched all
semantic preview fields in eight scenarios: clean disjoint, true binary
conflict, fast-forward, ancestor, equal, criss-cross multibase refusal,
unrelated histories, case and prefix collisions. Every native invocation
repeated exact stdout, every comprehensive worktree/metadata byte and
mode snapshot unchanged, including unrelated dirty actual working files.
Actual Git merge-tree clean result matches every selected file's raw SHA256,
mode and length; Git conflicted stages 1/2/3 match all three reported
binary variants. Missing branch, Unicode unsupported, invalid suffix and
physical corruption each refused with no partial successful output or
mutation. See native-results.json. This is a correctness fixture, not a
performance benchmark or parity claim.

Native fixture reproduction:

    python3 verify_native.py --go /path/to/go-reference-pebble \
      --blood /path/to/pebble-reconcile-preview --out /new/disposable-dir

Go reference is intentionally experimental sidecar: apply go-reference.patch
to an isolated checkout of commit dcfe56146158d83b9e70fb5f7a7cfacd4feeffe6;
do not apply to master. Build Go 1.24.4 with GOFLAGS=-buildvcs=false:

    go build -trimpath -o pebble ./cmd/pebble
    go test ./internal/repository -run 'TestMergePreview|TestRevisionResolutionAndOrderedHistory|TestReadOnly'
    go test ./cmd/pebble -run 'TestReconcilePreviewDifferentialCLI|TestGitImportExportRoundTrip|TestGitImportRefusesWhatItCannotRepresent'

Reference tests passed: repository unit family and revision/read-only
regression (0.092 s), actual CLI differential and old Git interop tests
(3.633 s), native fixture (8 success, 4 explicit failures, no latency claim).
Go uses JSON, handles existing valid portable Unicode paths subject to
filesystem preflight, and additionally tests raw-equal/different physical
chunk manifests, mode differences, graph corruption and collision groups.
The proposed product path is documented separately in RECONCILIATION-PLANS.md.

## MR-02a: explicitly requested external receipt (experimental)

The standalone helper additionally accepts `create-plan`, `inspect-plan`, and `reaffirm-plan` for immutable external receipt files. The original preview remains read-only and unchanged. See [exact protocol and limitations](../../experiments/blood-mr02a/DESIGN.md) and [qualification evidence](../../experiments/blood-mr02a/REPORT.md). No resolution, merge application, candidate/family pointer, GC root or public CLI routing.
