# RH-01: native verified parent graph exporter (experimental)

Read-only bridge from the Blood format2 store to the bounded data-only
regression-hunt planner. **Not bisect execution, a durable hunt session,
branch/ref operations, checkout, runner, hosted CI or remote transfer.**
No speed claim. Exact source base:
5bdbb3ac48cc88359b47f19652fb3cc018a294fc,
tree 460bf4b32dd8118386634ca3d24897ae1bade214.

## CLI

From the existing Blood workspace:

    blood check pv2 pebble_huntgraph
    blood test pv2 pebble_huntgraph --engine native
    blood lint pv2 pebble_huntgraph
    (cd hunt-graph && blood build --release -o pebble-hunt-graph)

Run standalone (not wired into public launcher):

    ./pebble-hunt-graph export /path/to/v2-repository BAD_COMMIT_ID GOOD_COMMIT_ID [GOOD_COMMIT_ID...]

IDs must be full canonical lowercase pv2:commit:sha256:<64 hex> typed
IDs. Resolve any branch names independently via the existing verified
revision resolver. The graph exporter itself never reads HEAD, index,
mutable ref records or dirty working files, accepts no branch or revision
suffix, and performs no writes. It verifies that every named good bound
is inside the bad tip's full ancestry, not that those nodes actually pass
a regression predicate. The evidence recipe must establish that separately.
At least one distinct good bound, no duplicates or bad=good.

Output is exactly a schema-1 JSON graph:
    {"schema":1,"nodes":[{"id":"pv2:commit:sha256:...","parents":[]},...]}

Rows are sorted by canonical typed ID; parent order is exactly the
canonical ordered parent sequence. Graph includes only commits in the
bad tip's parent closure, never unrelated revisions or history from
another ref. Every validation completes before first successful output;
on failure nonzero and diagnostic stderr, no successful partial JSON.
The data-only planner accepts this shape unchanged; evidence file retains
the supplied exact good/bad bounds, recipe digest and observations.

## What is verified

New format/hunt_graph.blood calls the existing anchored store verifier
for the exact typed root once. Full object closure, raw file manifests,
canonical typed addresses, all referenced loose/packed physical copies,
capability markers and existing graph limits remain verified. Parent edges
come directly from verified GraphNode metadata; no second per-parent
object reopen or unverified commit parse. The stricter planner projection
has 4096 commit nodes, 32768 parent edges, <=64 parents per node, distinct
parents, full closure, acyclic iterative validation and bound membership.
The previous underlying store graph/memory/read bounds are still active
and can reject earlier. Graph projection cap does not turn full-history
verification into a cheap metadata-only or incremental audit.

The path is Linux native only; existing format2 repository and guarded
directory structure required. Re-open named root/metadata/objects
directories, revalidate capability marker and full pack namespace before
success. This matches the established read-only graph/storage trust
model, not an atomic snapshot against arbitrary hostile external writes
to a loose object's bytes after the last verified read. Use a quiescent
cooperating immutable store. Unrelated loose objects outside selected
closure are not inventoried; no whole-repository fsck claim. Corrupt
physical pack or reachable object always refuses; no recovery, repairs
or fallback to an unverified copy.

The pure projected graph validator independently detects synthetic
cycles, missing or duplicate parent links, duplicate/disconnected nodes,
invalid/missing bounds and explicit projected node/edge limits. Actual
cryptographically addressed cycle construction would require an address
collision; tests of synthetic parent data distinguish graph logic from
physical corrupt object and malformed valid-address envelope tests.

## Planned integration and evidence

New files in blood-port/format/hunt_graph.blood and
blood-port/hunt-graph/{package.blood,main.blood,verify_exporter.py,README.md}.
Append "hunt-graph" to blood-port/workspace.blood; add a release root
row to blood-port/ci/builds.tsv with member hunt-graph,
entry pebble.huntgraph.main, output hunt-graph/pebble-hunt-graph,
mode workspace. Existing format package remains a library and has no
standalone build target. No other source changes or dispatcher wiring.
Existing CI native inventory automatically discovers the new test package
and tests in pv2; full check/native tests/lint remain required. Applied
the supplied integration.patch to a fresh pinned source archive and
ran the actual layout checker: 29 workspace members, 25 executable roots,
23 test packages, 63 test definitions. This was a static integration
inventory check, not another full native build/test of every package.

Disposable fixture harness invocation:

    python3 hunt-graph/verify_exporter.py --exporter hunt-graph/pebble-hunt-graph --go /path/to/trusted/original-go --native-root /path/to/trusted/prebuilt/blood-port --planner /path/to/hunt_plan.py --out /new/disposable-run

The harness creates its own real Git DAG with ordered merges, unrelated
history and criss-cross joins, imports to Pebble with trusted Go CLI and
compares exact canonical typed parent graph to real Git rev-list mapping.
It also creates separate actual Go loose and native packed-only histories
and validates independent old Go fsck/history. The exported graph feeds
the already-qualified data-only planner against the synthetic marker
fixture to verify its actual typed graph input. Success and refusal paths
check comprehensive dirty metadata/worktree byte/mode snapshots. No
imported scripts are executed. Preserve original Go and native binaries;
their checksums are fixture producer provenance, not release artifacts.

## Qualified implementation and exact evidence

Native Blood 0.0.26 / local Clang 19 Linux: format + standalone package
check passed, 20 selected native definitions executed and passed (15
existing, five new), zero skipped/refused/failed; lint zero findings;
release executable built. The new tests exercise ordered parent output,
cycle/duplicate/missing/disconnected rejection, invalid and duplicate
bounds, explicit projected node/edge limits, and canonical JSON.

Actual final harness passed 7 exact graph exports and 18 explicit refusals.
Every success repeated byte-identical stdout with exact ordered parent
IDs against independent oracle and preserved all dirty working/metadata
bytes and modes. The three Git-imported graph exports included a divergent
merge, criss-cross join and selected subtopic; unrelated commit excluded.
Exact typed export succeeded with intentionally malformed mutable HEAD or
index on synthetic fixture (no repair or parsing of those records).
Actual Go loose history and native packed-only history each exported
three commits in correct order. The latter independently passed pinned
old Go fsck and ordered log check.

All refusal cases emitted no successful stdout and mutated nothing:
outside-tip/descendant/missing/duplicate/equal/no good bound, missing
bad ID, noncommit typed ID, HEAD/revision suffix/uppercase digest,
symlink root, invalid UTF-8 argument, missing/corrupt ancestor,
valid-address malformed commit, corrupt loose duplicate of a valid pack,
physical pack corruption. The exported real typed merge graph feeds the
previous independently qualified pure planner and finds its exact known
boundary in three probes after bounds. This is a correctness fixture,
not a throughput, benchmarking or production safety claim.
See results/report.json, graph inputs and native-planner evidence/result.

Producer provenance: Go original b27e8fbd38d37e4f79c57dc45133321165f36f6e
binary used in earlier experiments, and separately verified native
public bundle from f1683f448a642800d12c340a6eb839ec503ac3a8 full local
qualification. Actual binary hashes are recorded in provenance.txt.
No binary or generated repo has been shipped with this source bundle.
The native exporter source itself is from the stated 5bdbb3ac base plus
the two new source additions (format API and CLI package); existing
format sources were copied byte-for-byte from that base.
