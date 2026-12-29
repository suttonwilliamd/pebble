# Pebble regression hunts: build a first-class evidence trail

**Status:** independent design plus qualified bounded data-only prototype.
Not a native Pebble command, durable session implementation, sandbox,
production runner, or performance claim.

## Where Git wins today

A team has 50 good commits followed by a failing CI build. A developer can
already run git bisect start, mark known good/bad commits, run the external
test repeatedly with git bisect run, skip revisions that cannot be evaluated,
save/replay its log, and reset. Git handles merge DAGs and has a no-checkout
mode for tests that can inspect immutable objects; its first-parent mode
answers a narrower integration-history question. Git documentation also
recommends keeping the test script outside a repository to avoid revision
interactions. A skipped boundary can produce an explicit list of possible
first-bad commits rather than pretending certainty.

Primary references: [Git bisect](https://git-scm.com/docs/git-bisect),
[Git rev-list / bisect ranking](https://git-scm.com/docs/git-rev-list/),
[Git worktrees](https://git-scm.com/docs/git-worktree).

Current inspected Go Pebble CLI supports verified revision resolution,
ordered-parent history and protected restore/checkout but not bisect.
The Blood public launcher and separate verified native history/graph
readers have no regression-hunt coordinator. The recent actual CI failure
from an incomplete archived Go source being discovered in a root build
illustrates the product need: build failure itself can be the target
signature, not always an environmental skip. This proposal does not
reproduce that production incident or claim Git is unable to accomplish
the workflow with scripts.

## Differentiation: one durable, isolated evidence object

Git is excellent at graph search. The product bet is a resumable,
machine-readable, explicitly reproducible test campaign with:
- exact immutable revision and test/environment configuration;
- distinct outcomes for reproduced target failure, pass, skipped,
  inconclusive infrastructure/test errors, and flaky contradictory runs;
- original evidence, candidate interval, next suggested probe and
  uncertainty all inspectable together;
- multiple independent test workers sharing immutable observations;
- isolated, separate materialization (or metadata-only test) without
  disturbing the developer's dirty checkout or hidden stashing;
- opt-in execution of trusted test recipes, never reading a historical
  repo's test scripts and automatically executing them without authorization.

None of these individual mechanisms is claimed novel. Git already has
log/replay, refs, worktrees, no-checkout and skip. The opportunity is
an integrated, transparent human/AI debugging workflow with a durable
typed evidence model, explicit test semantics and safe defaults.

## Proposed workflow (not implemented)

    pebble hunt start --good <commit> --bad <commit> --recipe-file <trusted-config>
    pebble hunt show <hunt-id>
    pebble hunt next <hunt-id> --json
    pebble hunt record <hunt-id> --revision <id> --result bad --evidence <receipt>
    pebble hunt run <hunt-id> --approved-recipe <digest>
    pebble hunt retry <hunt-id> --revision <id>
    pebble hunt verify-boundary <hunt-id>
    pebble hunt export <hunt-id> --out <new-path>

Default start/next only plan; no execution or checkout. Multiple good
bounds permitted if ancestors of selected bad tip. Exact typed commit IDs
are pinned; ref names are presentation metadata only. Advance a hunt by
appending an immutable receipt; never silently overwrite a prior result.
A new test configuration creates a distinct lane/hunt, not incomparable
evidence in the same search. One bad endpoint per hunt scope in v1.
First-parent search can be a separately labeled future strategy, never
silently substituted for full ancestry.

### Test configuration and outcome contract

Canonical versioned test configuration hash covers exact argv/executable
content identity, recipe version, relevant environment allowlist (never
secrets), compiler/dependency lock versions, fixture digest, platform,
materialization policy, time and resource limits, expected failure
signature, timeout/exit classification and repetition policy. A test exit
code alone is not the target signature. E.g. a specific compiler missing-
symbol error is bad for a compiler regression hunt if matched, but unrelated
license/network/build-host failure is inconclusive, not proof of the
regression. Define meaningful recipe-specific classifications before running.

| Outcome | Candidate pruning |
|---|---|
| good: required predicate confirmed absent/passing | Exclude possible introducing commits in this revision's ancestry under stated model. |
| bad: same target predicate reproduced | Restrict possible introducing commits to this revision's ancestry under stated model. |
| skipped: explicit decision to avoid testing this revision | No pruning; remain a possible boundary. |
| inconclusive: infrastructure, timeout, unrelated failure, no trustworthy result | No pruning; remain possible. |
| flaky: contradictory good and bad or designated unstable observation | No pruning; remain possible and show all attempts. |

A skipped/inconclusive observation can explain an attempt that yielded no
valid predicate result. A verified good/bad result under the exact same
recipe remains evidence if there are only unrelated aborted attempts;
contradictory valid outcomes or an explicit flaky classification override
definite labels. Users or workers can approve retry, but planner does not
automatically rerun these blocked revisions forever. Every observation
retains exact recipe hash and unique evidence receipt. For performance
regressions, use defined deltas, repeated paired runs with controlled
conditions and an evidence policy; a noisy single metric must be
inconclusive, not a binary proof. This prototype times nothing.

### Durable record model

A hunt has a canonical immutable scope: schema/algorithm version, repository
identity, verified graph snapshot/closure, typed endpoints, test config
digest, creator, resource-policy version and protected object roots.
The current hunt-state pointer refers to an immutable append-only record
chain. Each receipt includes previous record digest, immutable commit
and materialized tree identity, exact recipe hash, attempt ID, worker
identity, timestamps, exit/termination, observed signature, classification
and reason, stdout/stderr and artifact digests or protected local references,
and optional test environment attestation. A SHA digest alone authenticates
neither a worker nor the correctness of its result; remote/team use requires
authenticated roles and provenance verification.

Publish atomically under a writer guard and expected-old generation CAS:
stage receipt privately, sync file, publish validated immutable record, sync
directory, then atomically update expected-old state pointer and sync.
Preserve losing concurrent attempts as separately discoverable evidence
until merged explicitly; never last-writer-wins away a failure. Journal
prepared/running/completed attempts. Crash before receipt completion leaves
a visible interrupted/inconclusive attempt; never infer good/bad from crash.
Resume reads exact recorded state and obtains fresh validated graph data.
A clean new user worktree/session is not a recovery requirement. Old readers
must preserve protected object roots or fail closed on required capability.

### Graph reasoning, with honest limits

Scope is the full parent closure of one bad tip. The **explicit model**
assumes a single introducing commit and monotonic inheritance of the target
predicate by all descendants. Let A(r) be the ancestor set of r including r.

    candidates = A(bad_tip)
    candidates &= A(each positively observed bad revision)
    candidates -= A(each positively observed good revision)

A direct bad ancestor of a direct good contradicts monotonicity. Empty
candidate intersection indicates the single-origin model cannot explain all
observations. Distinct origins on separate branches, a bug fixed and then
reintroduced, or an environment-dependent predicate require different
scope/model or broad direct investigation, not an invented "first bad".
If two parents pass and their merge fails, the merge commit itself is a
valid possible boundary.

The prototype's minimax policy considers only untested candidate commits,
ranks by the larger of the remaining origin counts under good/bad,
and selects deterministic lexical tie-break. That is a narrow selection
rule, not a claim of superior Git DAG search. Later candidates outside
the possible origin set could still provide discriminating evidence, and
weighted parallel scheduling can account for test cost; qualify these
independently. If blocked candidates remain and no informative untested
candidate exists, emit explicit ambiguity. Never remove a revision just
because it is skipped, inconclusive or flaky.

A singleton is only **unique conditional**, not certainty. Suggest direct
candidate and each immediate parent confirmation where not already
observed. Only a directly bad candidate with directly good parents gets
tested-boundary-under-model, still not proof of causality or absence of
untested earlier nonmonotone behavior. Preserve contradictions; offer
explicit exhaustive/expanded search rather than misleading certainty.

The current data-only prototype uses a bounded parent-first iterative
topological order and bitset ancestor closure (4096 vertices, 32768 edges,
8192 observations, input byte cap 8 MiB each). Reject malformed/duplicate
IDs or JSON keys, missing parents, cycles, unrelated good boundaries,
out-of-tip observations, mixed recipe digests, duplicate receipt IDs.
It accepts explicitly supplied graph/evidence files only. Graph exporter
must independently verify actual typed objects and complete parent
closure before exposing those inputs; Python model does not authenticate
Pebble storage. Every invocation is stateless and deterministic with
canonical graph hash, evidence hash, candidates, statuses and next probe.
The CLI has no repo access, subprocess calls, write operations or user
recipe execution.

## Isolated execution, safety and trust

Future runner is a separate opt-in component. Before execution, user
approves specific recipe/executable and authority; imported/past revision
scripts are untrusted code. Never execute an arbitrary historical build
script just because it exists in a commit. A checked-out file tree is not
a trust boundary, nor is a content hash proof that code is safe.

For an approved test adapter, verify complete target content, materialize
exact revision into an absent disposable directory or use a metadata-only
reader. Worktree/index/HEAD of the person's repo are read-only and
unchanged. Enforce isolated filesystem writable only inside sandbox,
no ambient credentials, no network by default, limited CPU/time/memory/
process count, explicit approved input/output locations, no shell
interpolation (direct argv), safe path handling, and process termination
tracking. Do not claim an OS process with cwd in a temporary directory is
sandboxed. A sandbox backend must independently satisfy these properties;
until then only plan and manually supplied evidence. Artifacts are private
unless intentionally shared with the approved collaborators. Keep no
recipe secrets in repo history or diagnostic logs.

If test processes crash or exceed limits, classify inconclusive unless
the exact target predicate defines that event as reproduced bad.
No automatic retries after uncertain side effects. Build actions can only
touch disposable tree, never real checkout. Resume test using the recorded
immutable recipe and revision; if environment no longer matches, report
drift and start a distinct lane. Old revisions needing compatibility
patches receive an explicit recipe digest binding that adaptation.
Protect pinned roots and receipts through GC/compaction. Failed/rejected
evidence remains reviewable; no fabricated pass or automatic ref mutation.

## Actual prototype results

Synthetic fixture uses real Git 2.56.1 to create immutable histories.
Strong baseline uses stock git bisect run --no-checkout on a **separate
disposable bare clone** and a fixed trusted external flag-reading script.
The planner consumes graph data exported from those known Git fixtures,
not native Pebble graph execution. No arbitrary script from a repository
is executed. Each plan is recomputed from serialized graph and evidence
on every iteration; original dirty tracked/untracked files and all
metadata bytes and modes are preserved.

| Fixture | New planner probes after supplied endpoints | Git probes after supplied endpoints | Result |
|---|---:|---:|---|
| 17-commit linear, one known introduction | 4 | 4 | Exact same tested boundary as actual Git |
| Two branches/merge, one known introduction | 3 | 3 | Exact same tested boundary as actual Git |
| Culprit adjacent to bad observation, explicit skip | 4 | 4 | Exactly same two candidate commit IDs; ambiguous |

24 adversarial/pure tests pass: malformed graph/evidence failures,
nonmonotonic observed contradiction, no single-origin branch situation,
flaky evidence, skip and inconclusive retention, conditional singleton
confirmation, merge boundary, deterministic graph ordering. Separate
standalone CLI replay matched all three final plan JSON files byte-for-byte;
duplicate JSON key refuses with exit 2 and no successful output.

This demonstrates a correctness shape, **not faster Git or mature Pebble
feature parity**. Standard Git has more advanced search selection and
worktree integration today. Probe count equality is only for these three
fixtures; no latency or scaling comparison. Stored fixture outputs are
under results/. To reproduce in a new isolated directory:

    python3 verify_hunt.py --out new-disposable-run
    python3 hunt_plan.py --graph results/dag-graph.json --evidence results/dag-evidence.json

## Small buildable milestones

**RH-01: qualify the read-only algorithm.** This prototype and fixture are
implemented. Review bounded input, exact JSON semantics, direct parent
confirmation and monotone assumptions. Next implement native verified
Pebble graph exporter using existing immutable parent reads; compare
canonical parent/order graph from real imported Git and native histories.
Adapter must not access dirty worktree or write refs, and no test execution.

**RH-02: native durable external hunt receipts.** Add canonical bounded
session wire format, versioned history, expected-old CAS pointer and
append-only attempts. Pin exact graph and config digests. Fault-test every
sync/publication boundary, stale concurrent workers, corruption,
incomplete receipts, duplicate attempts and resumption. Run read-only
planner against durable observations and compare pure oracle. No execution.

**RH-03: isolated controlled runner.** Read-only metadata adapters first,
then proven OS-backed sandbox materialization. Explicitly approved
recipes only; fixture artifact content vs typed commit IDs, environment
drift, process termination/timeouts, unrelated failure, SIGKILL, later
foreign edits and no repository mutation tested. Do not use this as an
automatic arbitrary shell runner.

**RH-04: team/CI evidence.** Authenticated recipe/worker/result identities
and exact artifact binding, isolated parallel independent probes, CA/role
policies and audit. Scope test matrix and evidence export. Accept explicit
nonmonotone/uncertain output. A CI regression report may link exact
observed boundary and logs rather than just blame a commit. Existing Git
export bridge can preserve compatibility for supported histories.

**Evaluation:** Compare against standard Git bisect log/replay, worktree
and a competent external-script recipe on matched linear, merge-heavy,
flaky, skipped and nonmonotone histories. Measure correct interval
coverage, false-certainty rate, lost dirty bytes, test-config repeatability,
number of probes, interruption/recovery time and user actions. Parallel
probes or sparse data hydration must compare actual fixture/test
budgets. Claim benefit only with observed improvement in reliability or
user workflow, not merely equivalent algorithm behind another command.
