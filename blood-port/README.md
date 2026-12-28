# Pebble Blood rewrite — experimental, side by side

Goal: make Pebble a genuinely better version-control system for source and large binary assets. The Go implementation remains intact while the Blood implementation is built and evaluated. This is work in progress, not a replacement or production-ready tool.

- [Product workflows and adoption priorities](WORKFLOWS.md)
- [Architecture and parity plan](PORT_PLAN.md)
- [Acceptance tickets](TICKETS.md)
- [ROCK benchmark](../experiments/blood-rock/README.md)

## Implemented foundation

- [Canonical v2 object codec and typed IDs](format/README.md): six object types; 164/164 scoped fixture checks passed, 6 Blood tests, native property testing and VM fuzzing. Graph validation, repository writes and protocol records are not implemented by this codec.
- [Pinned Go contract oracle](oracle/): 190 frozen fixture vectors verified with the original contract test. This is not the full Go end-to-end suite.

- [Read-only verified loose and packed graph](format/GRAPH_README.md), [packed reader](format/PACK_README.md) and [refs/HEAD/ordered history](format/REFS_README.md): 124 graph, 65 pack and 114 refs integration scenarios.
- [Repository initialization/discovery](repo-foundation/README.md), [immutable durable publication](durability/README.md) and [first-pack batch publication](pack-writer/README.md): 37, 42 and 39 integrated disposable fixture checks respectively. First-pack scope is an empty destination, not full ingestion.
- [Integrated workspace](WORKSPACE.md): 19 native test definitions, zero lint findings and all four native release builds.

Next: guarded ref CAS, worktree ingestion and staging, then commit, checkout, recovery and multi-pack publication. Preserve useful behavior and deliberate compatibility while improving designs that actually benefit developers. See tickets for gates. Do not use the partial CLI implementations on valuable or untrusted repositories.
