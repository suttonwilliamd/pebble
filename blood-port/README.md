# Pebble Blood rewrite — experimental, side by side

Goal: make Pebble a genuinely better version-control system for source and large binary assets. The Go implementation remains intact while the Blood implementation is built and evaluated. This is work in progress, not a replacement or production-ready tool.

- [Product workflows and adoption priorities](WORKFLOWS.md)
- [Architecture and parity plan](PORT_PLAN.md)
- [Acceptance tickets](TICKETS.md)
- [Competitive workflow challenges and proposed differentiators](beyond-git/README.md)
- [ROCK benchmark](../experiments/blood-rock/README.md)

## Implemented foundation

- [Canonical v2 object codec and typed IDs](format/README.md): six object types; 164/164 scoped fixture checks passed, 6 Blood tests, native property testing and VM fuzzing. Graph validation, repository writes and protocol records are not implemented by this codec.
- [Pinned Go contract oracle](oracle/): 190 frozen fixture vectors verified with the original contract test. This is not the full Go end-to-end suite.

- [Read-only verified loose and packed graph](format/GRAPH_README.md), [packed reader](format/PACK_README.md) and [refs/HEAD/ordered history](format/REFS_README.md): 124 graph, 65 pack and 114 refs integration scenarios.
- [Repository initialization/discovery](repo-foundation/README.md), [immutable durable publication](durability/README.md) and [first-pack batch publication](pack-writer/README.md): 37, 42 and 39 integrated disposable fixture checks respectively. First-pack scope is an empty destination, not full ingestion.
- [Guarded loose-object ref CAS and symbolic HEAD updates](ref-writer/README.md): exact Go wire format, ancestry and durability checks, 28 disposable integration scenarios.
- [Selected-leaf ingestion planner](ingest/README.md): canonical ROCK chunk, file manifest and tree addresses; 21 Go-oracle scenarios, including 53 matching reachable objects across 9 leaves. No writes or staging yet.
- [Read-only staging index planner](staging/README.md): 37 exact Go-oracle checks for selected capture/delete, neutral/prepared index and stale/malformed metadata. No publication.
- [Durable bounded raw-pack append](pack-append/README.md): 35 disposable scenarios including dedup, exact pack/index/catalog, interrupted publication repair, concurrency and Go/Blood interoperability. Mixed loose or compressed stores not supported.
- [Packed ref CAS](packed-ref-writer/README.md): 36 disposable exact Go wire, fault/race, raw-pack graph and durability scenarios.
- [Canonical stage transport](stage-transport/README.md): 24 Go/Blood checks; exact canonical object bytes, pack append dedup, and prospective index parity. [Publication design](stage-transport/PUBLICATION_DESIGN.md) explicitly separates prepublication and durable index CAS.
- [Guarded native staged-index writer](stage-writer/README.md): 54 disposable cases, exact Go-compatible bytes; Go status, fsck, commit and show verify its output, including fault and retry behavior. Requires staging enabled and complete raw packs.
- [Native add workflow](add-workflow/README.md): 59 cases covering native init, marker enablement, canonical packing, exact durable intent, guarded stage publication and interruption. [Bounded multi-pack add](multi-add/QUALIFICATION.md) qualified 4252 canonical objects and native exact 66-file history; original Go full fsck/show timed out, separate full closure proof and original Go staged index/status/wire parity passed.
- [Deterministic commit intent](commit-intent/README.md) and [guarded commit writer](commit-writer/README.md): 18 and 41 disposable cases; exact Go commit bytes, two native staged commits, reverse recovery interoperability, preserved unstaged and untracked bytes. [Transaction design](commit-transaction/DESIGN.md).
- [Read-only status and show](inspection/README.md): 51 exact Go-output cases, including native packed history, ignore rules, raw binary reads and commit display.
- [Restore/checkout preview and external reconstruction](restore-preview/README.md): 36 cases, exact selected historical bytes, mode, raw literal links and namespace safety. Actual worktree mutation remains a separate transaction.
- [Native diff and log](diff-log/README.md): 78 exact Go-output cases, including tracked-only working changes, staged and revision diffs, ordered merge history, and pending recovery reads.
- [Guarded root-leaf restore](single-restore/README.md) and [nested existing-parent regular-file restore](nested-restore/README.md): 43 and 49 disposable transactions; exact Go v4 journal recovery in both directions, anchored directory identities, later foreign file changes fail closed. Directory transitions and broad checkout remain unsupported.
- [Guarded checkout](guarded-checkout/README.md): same-tree branch switching and up to 32 clean root-level regular-file replacements, bounded combined 128 MiB, exact Go v5 journal recovery in both directions. 138 additional native/public qualification cases passed; no general checkout claim.
- [Native commit workflow](commit-workflow/README.md) and [public CLI bundle](public-cli/README.md): exact-intent commit/resume, one public command dispatches to eleven native executables; no Go or Python fallback. The public bundle also routes bounded guarded checkout and explicit v5 recovery.
- [Standalone reconciliation preview](reconcile-preview/README.md): read-only supported path-level unique-base comparison, eight Go/Git-matched scenarios and four refusals; restricted ASCII TSV output and no publication.
- [Offline transfer planner](planner/README.md): 24 valid invocations and 14 refusals against a pinned old-Go oracle; exact selected object demand in complete quiescent v2 stores, not network transfer.
- [Native historical status capture](../experiments/native-status-snapshot/REPORT.md): exact historical capture, 38 cross-language cases and two observed races; ordinary status remains unchanged.
- [Intent retention design and read-only preview](intent-retention/README.md): potentially redundant object payload in a completed intent, no bytes reclaimed; safe compaction requires durable retention proof.
- [Native CI qualification](ci/README.md): pinned toolchain, full source checks and explicit executable roots; local full qualifier passed, hosted run is separate.
- [Integrated workspace](WORKSPACE.md): current qualified 32 packages, 70 native test definitions, 28 native release roots and two documented advice-only lint findings.

The first bounded native init/add/commit prototype is operational. It is not yet a full command-compatible replacement for Go or Git.

The first [bounded native benchmark](../experiments/blood-native-first/REPORT.md) verifies all nine histories and shows 7.78x initial and 3.27x repeat add+commit speedup relative to original Go on that workload. Git is faster on measured medians.

The guarded root/nested restore materialization now uses an operation-local validated pack session: [paired 1 MiB restore qualification](../experiments/blood-restore-benchmark/session-candidate/REPORT.md) reports a 2.79x speedup (1.009 to 0.362 s) over the previous Blood helper without removing transaction integrity checkpoints; it is not a cross-language speed claim. The [earlier matched four-way restore comparison](../experiments/blood-restore-benchmark/REPORT.md) still shows Git leading.

Next: broader guarded checkout/restore/recovery, streaming ingestion beyond the bounded two-pack path, measured native performance improvements, Git interop and remaining workflow parity. Preserve useful behavior and deliberate compatibility while improving designs that actually benefit developers. See tickets for gates. Do not use the partial CLI implementations on valuable or untrusted repositories.

Qualified [operation-local staging checkpoint proof](../experiments/blood-native-16m-benchmark/diagnostic-repeat/PAIRED_REPORT.md) reduces the matched sixth-revision 16 MiB add+commit median 17.104 to 13.900 seconds without changing canonical object/pack/intent bytes (except physical repository binding). All transaction checks retained; no across-checkpoint cache. The combined historical-status capture regression passed 38 capture, 2 observed-race and 51 ordinary inspection cases. The separate earlier five-revision benchmark remains unchanged.

### Additional experimental helpers

- [MR-02a immutable reconciliation receipts](../experiments/blood-mr02a/REPORT.md): local external create/inspect/reaffirm of pinned MR-01 evidence; no resolution, merge, application or branch publication.
- [Native retention receipt and pin](retention-receipt/README.md): advisory seal of the currently installed exact staged intent, without deletion, compaction or effective GC capability.
- [Explicit native completed-add compact continuation](retention-compact/README.md): sealed exact current installed stage only, opt-in disposable private directory and advisory no-GC pin protocol; actual full-bundle reconstruction and guarded exchange/retirement. No production or default compaction.
- [Retired nested-restore archive inspection and explicit recipe publication](retirement-inspect/README.md): archive duplicate verification and opt-in immutable durable recipe; both original dirty preimage and duplicate remain. No deletion or active restore changes.
- [Native regression-hunt graph exporter](hunt-graph/README.md): verified bounded immutable commit-parent graph for offline data-only planning, not a bisect runner or checkout.

These stand-alone helpers are not wired into the public CLI, its add/commit path, or any active policy.

- [Native retention inventory preview](retention-inventory/README.md): verifies explicitly supplied sealed or compacted intent evidence against current roots and pinned closure, reports zero deletable under the advisory no-GC gate. No required capability activation, deletion or public routing.

- [Native Git pack reader, strict import planner and metadata-only publication](git-pack-reader/README.md): bounded read-only source and exact new-repository migration; no working tree materialization or public launcher routing.
