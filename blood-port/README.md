# Pebble Blood rewrite — experimental, side by side

Goal: make Pebble a genuinely better version-control system for source and large binary assets. The Go implementation remains intact while the Blood implementation is built and evaluated. This is work in progress, not a replacement or production-ready tool.

- [Product workflows and adoption priorities](WORKFLOWS.md)
- [Architecture and parity plan](PORT_PLAN.md)
- [Acceptance tickets](TICKETS.md)
- [ROCK benchmark](../experiments/blood-rock/README.md)

## Implemented foundation

- [Canonical v2 object codec and typed IDs](format/README.md): six object types; 164/164 scoped fixture checks passed, 6 Blood tests, native property testing and VM fuzzing. Graph validation, repository writes and protocol records are not implemented by this codec.
- [Pinned Go contract oracle](oracle/): 190 frozen fixture vectors verified with the original contract test. This is not the full Go end-to-end suite.

- [Repository foundation](repo-foundation/README.md): Linux init and read-only discovery, 39 disposable integration scenarios, byte/mode compatibility, and Go workflows on Blood-initialized repositories.

Next: native durability primitives; verified loose object storage and history reading; then staging, commit, checkout and recovery. Preserve useful behavior and deliberate compatibility while improving designs that actually benefit developers. See [GitHub issues #32–44](https://github.com/suttonwilliamd/pebble/issues?q=is%3Aissue+PB-BLD) for gates.
