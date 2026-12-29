# Pebble product-experience backlog

Each ticket is a proposed scope with gates, not a completed capability. No remote instance/publishing until authorization and test plan. Consult existing core tickets before changes; fixture-only first. Define exact accepted CLI/API contract rather than inventing outputs. “Ready” means demonstrated through public path.

| Ticket / order | Deliverable | Acceptance and blockers |
|--|--|--|
| UX-00 / now | Offline static Studio prototype and deterministic test model | Start review, choose asset delta, resolve conflict, renew current target basis, review/check then simulate enqueue. Target advance blocks old approvals/checks. Export synthetic plan. Responsive 390 and 1440, keyboard, no network or external assets; label every mocked operation. No real backend. |
| UX-01 / next | Read-only fixture-first snapshot browser adapter | Stable versioned JSON for tree/show/log/diff/status or explicit unsupported; allowed repository handle and revision not free path/shell. Text escape, size and time bounds, safe names. Roundtrip against canonical 66-file native fixture and strict Go oracle. No actual dynamic actions, no network exposure. |
| UX-02 / next, depends UX-01 | Change capsule/revision model and immutable draft ledger | Deterministic canonical revision ID binds base/candidate/policy; comments and issues do not change ID; replacement creates a new envelope; 2 independent clients can read stale revision; old IDs remain inspectable. Change-local proof marked scoped, separate full fsck. |
| UX-03 / after UX-02 + existing MR paths | Conflict workbench with exact plan data | Unique merge base explicitly pin; reject crisscross/unsupported paths until proven. Three paths, text and binary type conflict; draft choices survive restart; keep both only safe collision-free path; later target moves, prior plan remains nonauthorizing. Exact before/after bytes and modes compare with independent reference. |
| UX-04 / parallel after UX-01 | Asset delta summary + availability plan | Compute ordered chunk alignment with exact raw lengths/IDs; 1 GB, shifts and compressed cases, repeated chunk IDs, duplicate/ambiguous chunks; transfer estimate only if receiver inventory verified at specific version. Refuse unknown formats for semantic previews; safe isolated bounded adapter, no script/SVG execution. Compare actual bytes, storage incl recovery, RSS and network. No claim based on demo. |
| UX-05 / after UX-02 | Reviews & change-since-last-view | Review threads anchored immutable before/after typed IDs/ranges; same pair can mark viewed but whole-candidate approval invalidates. 250 paths, 500 discussions, alter three paths; only changed pairs marked new, outdated/ambiguous comments still accessible. Permission/snapshot tests. Generated-file policy visible, not silently hidden. |
| UX-06 / after UX-02 | Workspace lanes + private draft recovery | Dirty draft stays untouched when creating quick-fix or agent lane; independent ownership and immutable base, availability; crash/restart then inspect both exact byte trees. External change to path and symlink refusal. Safe private undo vs new shared revert. Not general concurrent worktree until core validates. |
| UX-07 / after UX-01 and remote auth | Repo role/access and audit | Explicit read, draft, review, policy maintain, runner scopes. IDOR tests through object/metadata/search endpoints, stale/revoked auth, cross-tenant cache and object lookup, least privilege, append-only audit. Token not in URL/localStorage; no secrets in logs. Test dedicated private repo and fail closed. |
| UX-08 / after UX-07 | Candidate checks and gated queue | Required reviewer/owner/check provider identity + exact base/parent/candidate/config/policy version. Test target move, stale review, wrong runner, spoofed check name, replay, canceled/failed/timeout. Combined changes fail even if isolated green. Candidate CAS durable and idempotent with crash after publish-before-reply. Check reuse only under explicit complete equivalent input contract; default rerun. |
| UX-09 / after UX-07 | Collaborative server transfer & locking UI | Bounded resumable upload/download under scoped auth, per-repo CAS, quarantine invalid objects. Two writers same target one wins; loser drafts retained. Lease stale/expired and offline editor cannot publish against valid lock. Unique offline edits pinned separately and recoverable. 1000 files/1GB interrupts, exact bytes. |
| UX-10 / after UX-07 | Issues and code search | Tasks/assignee/dependencies/review links, pinned code query with pagination and freshness. Users cannot discover filenames, counts/snippets or IDs outside authorization; test permission revocation invalidation and query abuse. Search excludes missing/hydration; marks index gaps. |
| UX-11 / parallel with earlier core Git interoperability | Non-destructive migration and CI bridge | Fresh destination, original untouched. Golden Git fixture branches/tags/merges, identities, author/time, raw paths, binary/text and modes; verify both sides with Git. Explicit unsupported/signature/LFS handling and report. Export checkouts and stable ID maps for existing CI. No fabricated preservation or missing asset treated as pointer content. |
| UX-12 / preview launch gate | Private team pilot and recovery | Real 2–6 consenting users, 5 realistic tasks with independent measurement and baseline. Actual deploy/auth/backups/recovery proven; snapshot retention and deletion authorized separately (no default GC). User-visible latency/storage measured across source, assets, low-connectivity, cross-platform; usability issues recorded. Only then discuss public release. |

## API contract sketch (proposal)

```
GET /repos/{handle}/revisions/{id}/tree?cursor=...
GET /repos/{handle}/revisions/{id}/files/{path-id}
GET /repos/{handle}/changes/{change-id}/revisions/{rev-id}
GET /repos/{handle}/changes/{change-id}/revisions/{rev-id}/delta?cursor=...
POST /repos/{handle}/changes/{id}/plans    { expected-base, expected-tip, input-revision, ... }
POST /repos/{handle}/plans/{id}/choices  { expected-plan-revision, path-id, chosen-typed-id, ... }
POST /repos/{handle}/reviews            { exact-candidate, exact-target, policy-version, decision }
POST /repos/{handle}/checks             { exact-candidate, config-revision, runner-attestation }
POST /repos/{handle}/publish            { idempotency-key, candidate, expected-target, policy-version }
```

Names illustrative. Authenticate and authorize each request server-side. Error types include `stale_target`, `stale_plan`, `missing_object`, `unsupported_shape`, `lock_conflict`, `policy_blocked`, `invalid_evidence`, `unknown_outcome_reconcile`. Responses include structured reason and recoverable draft ID; no path, secret or unauthorized information leak. Publication never uses a user-supplied flag to bypass required policy. All mutating actions default preview first and require exact expected state.
