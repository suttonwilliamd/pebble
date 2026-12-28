# Deterministic commit intent / prepared-state validator (read-only)

Independent Blood candidate for the prepared-index transaction described in
../commit-transaction/DESIGN.md. **No mutation or locks** in this module;
read-only planner output is not a durable publication, CAS acknowledgment,
or authorization to modify a repository. All verification used synthetic
disposable roots. Exact original Go contract pinned at
b27e8fbd38d37e4f79c57dc45133321165f36f6e, specifically storev2.CreateCommit,
ReadIndex/WriteIndex and repository.Commit/index semantics.

## Build / reproduce

The common workspace includes commit-intent.
Activate the existing Blood and pinned Go compiler environments as appropriate.

```sh
# Activate Blood 0.0.26 with native Clang 19.
cd commit-intent
blood check pebble_commitintent
blood test pebble_commitintent
blood lint pebble_commitintent
(cd ../commit-intent-cli && blood build --release pebble.commitintentcli.main -o ../commit-intent/pebble-commitintent)
# Build real Go constructor oracle inside a disposable *copy* of pinned module.
# Activate Go 1.24.4 and use the pinned source checkout.
mkdir -p .verify-workspace/go-oracle
cp -a /path/to/pinned/pebble-source/. .verify-workspace/go-oracle/
cp go_oracle.go .verify-workspace/go-oracle/commit_intent_oracle.go
(cd .verify-workspace/go-oracle && go build -trimpath -buildvcs=false \
   -o ../../go-commit-oracle ./commit_intent_oracle.go)
python3 test_integration.py --blood ./pebble-commitintent \
  --go /path/to/pinned/go/pebble --oracle ./go-commit-oracle
```

Independent Blood workspace: copy commit-intent/*.blood into
commit-intent/.verify-workspace/commit-intent and sibling format, staging,
ingest *.blood files into adjacent directories within that workspace.
Also copy commit-intent-cli/*.blood into the adjacent commit-intent-cli child.
Manifest `Workspace {members:["commit-intent","commit-intent-cli","format","staging","ingest"]}`.
Build isolated CLI member output with `-o ../../pebble-commitintent`.
Local pv2 and pebble_stageplan dependencies both use allow_ffi true and
no additional native symbols in this package. Python fixture helper import
is sibling durability/test_integration.py. Go oracle calls actual pinned
Store.CreateCommit/Copy, so it creates an object in its **synthetic fixture
only**, unlike the read-only Blood planner; do not run on a real repository.

## Intent API / CLI

```
pebble-commitintent plan|wire|prepared <repo> \
  <author> <email> <committer> <committer-email> <signed-seconds> <nanos> <offset> <message>
pebble-commitintent resume|resume-wire|resume-prepared <repo>
```

Use explicit identity and time; no fabricated default identity, timestamp or
timezone. The summary prints mode, full symbolic head, Base (or "-"), staged
Tree, proposed/known Next, and prior index byte SHA-256 fingerprint. The
binary output commands emit exact canonical object envelope or prepared
index bytes to stdout, never a repository file. They refuse consumed state.
Resume summary reports mode=consumed for already-published Next, permitting
future exact consumed cleanup without constructing a second commit.

Public functions:
- construct(tree,base,identity) -> canonical commit envelope. Kind 5,
  first edge exactly Tree, zero or one Base parent (ordinary commit).
  Explicit nonblank author/email/committer/committer email/message,
  exact signed second bits, fractional nanos, timezone spelling, Unicode
  and text whitespace preserved; shared canonical codec validates.
- plan(root,identity) -> CommitPlan with exact mode, Head, Base, Tree, Next,
  previous index fingerprint, wire and prepared-index bytes. Uses verified
  staging.inspect; staging-v1 and explicit staged/valid prepared state
  required. Parent tree same as staged canonical tree means nothing staged;
  initial explicitly staged empty tree permitted. Neutral, stale,
  malformed or missing index and pending worktree recovery refused.
- resume(root) -> existing prepared Next or consumed summary. Reads
  exact verified Next envelope, reconstructs its ordinary intent to prove
  byte equality, verifies original staged tree/parent relation and current
  state through shared reader. No new timestamp/message generated.
- In prepared state, plan accepts **only** byte-identical complete intent
  with same typed Next; different metadata or seconds/nanos is rejected,
  even if tree/base same. Pinned Go can construct a replacement prepared
  object while Base remains unchanged; this narrower prototype chooses
  explicit exact resume rather than automatically replacing it. It accepts
  valid Go-prepared state but does not advertise different-intent replacement.

For all accepted plans, re-run staging.inspect and compare head/current/
tree/state/index fingerprint and capability values immediately before
returning. This is read-only change detection, not a pinned transaction or
hostile-ABA guarantee. A future publisher must reopen/revalidate under
persistent worktree then store guards, compare exact bytes/stat and graph
durability, publish prepared index before branch CAS, and only clear index
after exact consumed Next. No working file read/capture is part of a
staged-only plan; no commit --all, empty-neutral implicit commit, stage
publication, HEAD write, ref mutation, or physical object write.

## Verified qualification

- Blood check, one native deterministic framing test, zero lint findings,
  native release build passed. **18 disposable repository scenarios passed**.
- Actual pinned Go Store.CreateCommit constructor oracle produces exact
  matching canonical object envelopes and typed SHA-256 IDs for six complete
  intent/tree/base cases: unborn root, parent with staged deletion, explicit
  empty initial tree, signed seconds min/max, fractional nanos, timezone
  -0000/+0000/+0530/-1230, non-ASCII and whitespace/line breaks. Exact
  independently framed prepared index bytes verified.
- Fixture prepared Next recognized and exact resume wire/index emitted;
  same complete intent recognized and divergent message/time refused.
  Simulated exact consumed Next reports consumed and refuses binary/new
  plan output, original Go fsck validates consumed states. Wrong prepared
  tree/parent, missing Next, stale HEAD/base, neutral/same tree, missing/
  malformed index, pending journal, blank required identity/message and
  invalid signed time/nanos/zone are refused.
- Every Blood invocation (including failures) compares full fixture path,
  inode/mode/mtime and byte snapshots before/after; unchanged. Test fixture
  creation and the separate Go oracle intentionally write only disposable
  directories. No upstream repo mutation, no GitHub push. No production
  readiness or timing claim.

Next: adapt to actual stage-writer commit transaction under shared lock-owned
primitives, add exact cross-reader process fault tests for prepared publication,
ref CAS, consumed cleanup and races. Do not call independently locking
wrappers from within the same held nonreentrant lock.
