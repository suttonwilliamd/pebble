# Reconciliation plans: a better Pebble team-merge workflow

**Status:** design proposal, not implemented or benchmarked. First milestone deliberately small.

**Evidence reviewed:** Go performance-branch snapshot dcfe56146158d83b9e70fb5f7a7cfacd4feeffe6 (cmd/pebble/main.go, internal/storev2/refs.go, README.md, docs/git-interop.md, docs/contracts/v2.md); native Blood checkout public-cli/main.blood and REWRITE_README.md as inspected 2026-12-28. These are observed capabilities, not a promise about future commits.

## Actual places Git wins

| Reproducible team scenario | Git today | Pebble today |
|---|---|---|
| Two developers branch from release, edit different paths or different lines of one source file, integrate both, then replay the topic on new main. | Three-way merge, recursive bases, rename handling, conflict stages, rebase/continue/abort. | Go supports branch and guarded checkout but CLI rejects pull/merge; no rebase. Combine prototype is not an integrated three-way workflow. Blood guarded checkout is narrower and public dispatcher explicitly rejects merge. |
| Two artists edit the same binary or a topic repeatedly hits a source conflict. Keep both variants and remember resolutions while fixing another task. | Git keeps conflict variants, has rerere and separate worktrees. It also supports merge-tree without touching worktree/index. | Go protects unsaved work during checkout/restore but no public merge conflict workflow or multiple linked worktrees observed. Blood has no reconciliation command. |
| Two PRs each pass tests against yesterday's main but break build combined. Review/test candidate and publish only if current. | GitHub merge queue tests a candidate against current target and changes ahead in the queue. Git ref expected-old CAS is available. Required reviews/checks handled by hosting. | Go has expected-old ref publication, local web browsing and optional local issues, not comparable review/CI or format2 collaboration. Blood native lower-level ref CAS is not a team service. |
| A contractor has a Git repository with a signed release, rebased author/committer times, submodule and existing CI. Join without requiring colleagues to switch VCS. | Existing Git remotes, worktrees, CI, history, signed objects and tag semantics. Git fast-export/import supports conversion workflows. | Go local native import/export is real and tested for supported unsigned histories, but no Git protocol push. Conversion drops extra commit headers/signatures, distinct committer times and annotated-tag semantics; refuses SHA-256, linked worktrees, alternates and submodules. Blood public dispatcher has no Git interop. |

One stale Go README bullet says Git import/export is unavailable, contradicted by explicit CLI router, detailed interop docs and executable TestGitImportExportRoundTrip. Correct that sentence separately; do not claim network bridging.

Primary documentation:

- [Git merge](https://git-scm.com/docs/git-merge), [rebase](https://git-scm.com/docs/git-rebase)
- [Git rerere](https://git-scm.com/docs/git-rerere), [worktree](https://git-scm.com/docs/git-worktree)
- [Git merge-tree](https://git-scm.com/docs/git-merge-tree), [update-ref](https://git-scm.com/docs/git-update-ref)
- [GitHub merge queue](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-a-merge-queue)
- [Git fast-export](https://git-scm.com/docs/git-fast-export), [fast-import](https://git-scm.com/docs/git-fast-import)

## Differentiator: one coherent, durable reconciliation object

Git already has the pieces. Do not claim that three-way or tree-only merging, CAS, conflict reuse or queues are novel. The design bet: single named inspectable resumable object, with typed binary conflicts, reduces coordination friction for people and AI contributors without making a mutable working checkout the coordination primitive.

Imagine an artist's 800 MB scene conflicts with another artist's changes while two AI workers are editing related source. Instead of scattering conflict markers through the shared project or assembling ad hoc stash/worktree/patch arrangements, a plan records exact base/target/topic identities, conflict variants, chosen resolutions and exact tested result. Each contributor can create independent plans without altering main checkout; another process resumes the same plan by ID. Stale integration cannot silently overwrite newly advanced target. Earlier resolutions and failed candidates remain inspectable. Future CI binds to immutable candidate, not a branch name.

### Proposed CLI

    # M1 only: metadata preview, versioned deterministic JSON
    pebble reconcile preview --target main --topic assets --json

    # M2+, after M1:
    pebble reconcile create --target main --topic assets
    pebble reconcile show PLAN
    pebble reconcile export PLAN --path world/scene.bin --side topic --out /new/file
    pebble reconcile resolve PLAN --path world/scene.bin --take target
    pebble reconcile resolve PLAN --path world/scene.bin --file /edited/scene.bin
    pebble reconcile seal PLAN --message "Integrate scene changes"
    pebble reconcile checkout CANDIDATE --to /new/test-directory
    pebble reconcile integrate CANDIDATE --expect TARGET_ID
    # Stale: refuse and preserve; explicit successor
    pebble reconcile refresh PLAN --onto main

Names illustrative. Export requires an absent destination, never overwrites a worktree. Resolve --file captures exact selected bytes through existing canonical ingestion and path safety, not a pointer to what may be at path later. --take explicit for every conflict; no silent binary selection. --json provides versioned codes for agents. Validate all reads under current strict policy. Multi-plan concurrency is proposed, not implemented.

### Data model and merge algorithm

M1 is deterministic read-only plan document, schema 1:

- targetRef, targetCommit, topicRef, topicCommit, baseCommit typed IDs; strategyVersion; canonical sorted path records with exact mode, typed manifest ID and verified length/raw checksum or explicit absence for each side; path collision groups; classification/reason. No persisted plan or source state changes.
- Resolve refs to immutable commits, verify reachable closure using existing graph API, find unique maximal common ancestor. Multiple-base criss-cross or no-common-history explicitly unsupported in M1, never approximated by first parent. Ancestor/equal cases distinguish trivial fast-forward/already-integrated.
- Three-way semantic equality of entries (presence/type/mode/verified body length+raw checksum): target==topic choose target's manifest; target==base choose topic; topic==base choose target; otherwise conflict. Different chunk policy can produce different canonical manifest IDs for identical bytes; do not create false content conflict. Preserve original typed IDs and select target's ID deterministically when semantic identity matches. Both delete chooses absence. Never invent a merge or use unverified data.
- Prefix file/directory and case-fold collision groups surface before forming any tree. Detect at least unambiguous exact-manifest rename/modify and divergent rename conservatively; report conflict clusters or explicit unsupported, no claim of Git-equivalent rename detection. Literal symlink targets are not traversed.
- Two edits to separate lines of one text file remain conservative conflicts in M1 until bounded, proven three-way text driver. M1 is no Git merge parity.

M2 adds immutable plan revisions. Family ID identifies original target/topic intent. Revision ID domain-separated SHA256 over canonical record binding base/target/topic, ordered conflict/resolution records, prior plan revision and policy version. Current revision pointer has expected-old CAS. Earlier revision immutable. Resolution records bind exact base/target/topic triple, path/type, result; reuse only exact triple and matching policy/context or explicitly reconfirm. Never infer intent on merely similar binary conflicts.

Seal constructs ordinary existing canonical Tree and two-parent Commit (target,topic); caller-supplied deterministic commit metadata is part of identity. No target advance. Local informational test receipt binds exact candidate commit/policy/tool identity/output digest. M3+ authenticated team receipts additionally bind signer, review role, policy and check identities; server checks revocation and exact candidate. Changes invalidate old results.

Persistence requires separate decision: feature-gated plan store with canonical validated records, durable CAS pointer and GC roots. Old engines unable to preserve required roots must refuse feature, or use explicit compatible roots. Do not invent undocumented refs/plans namespace; present contract supports heads/tags. Future GC must preserve every candidate and unresolved selected content. M1 avoids format issue entirely by emitting output only.

### Publish safely

Merge commit's first parent is pinned target. Use existing expected-old fast-forward ref guard. Compare target under writer lock. Topic movement is reported; integrate exact pinned topic, not its successor, and team policy may require topic still current. Stale target returns structured conflict; preserves candidate/receipt; no mutation of target/index/worktree. Refresh generates successor plan and proves unchanged input resolution triples; no silent manual selection reuse.

First publishing target must not be checked out in the currently supported single worktree. If it is, refuse and guide caller; never advance HEAD without synchronizing index/files. Later use existing recoverable worktree transaction and journal binding candidate + expected old identity. Materializing exact candidate into a brand-new directory is explicit, all objects verified, no traversal. Existing publication, lock, metadata sync, mutation and recovery safety gates remain. No automatic pushes.

Inputs, plan records, binary data, plugins and CI results untrusted. Bound graph/path count, bytes, time, depth and allocation; reject unsafe paths, ambiguous Unicode/case, dangling refs, malformed records, invalid signer/policy, unknown required features. Format-specific merge drivers later run in approved sandbox without ambient secrets/network; cannot advance refs or offer result not captured as verified canonical bytes.

### Migration and adoption

Pilot in disposable separate Go native Git import. Original .git intact. Preserve supported imported identity and report existing conversion losses. No implicit shared mutable Git/Pebble metadata, network push or LFS hydration. A sealed conventional Pebble merge commit can export into new bare Git repository (supported subset); run git fsck --strict and compare all file bytes/modes/ordered parents. No claim of preserving headers or annotated tags mapper drops.

Later incremental bridge tracks verified Git/Pebble ID mapping plus source ref snapshot, stages incoming privately and checks both baselines before exporting new Git ref. Never force-update team branch on migration. GitHub review/CI remains usable via explicit separate Go export for supported histories; live bridge is future. Blood needs verified native interop or explicitly declared offline Go bridge, not hidden fallback.

## Buildable tickets

**MR-01: read-only merge base and path preview, no durable writes.**

1. Use existing verified Go repository/tree APIs and iterative bounded DAG walk to find unique common ancestor. Independent Go/Blood fixture comparison for exact canonical tree/commit IDs and selected base. Test linear, divergent, diamond, ancestor, two-maximal-base criss-cross, unrelated history, malformed/corrupt object, cycle, stale/malformed ref; unsupported multiple/no-base fails without changes.
2. Enumerate verified flat path entries, classify equality, group collisions. Stable sorted JSON process-independent. Add/add same/different, delete/delete, delete/modify, equal edits, same bytes/different manifests, disjoint changes, binary conflict, executable change, symlink/type and directory/leaf incompatibility, rename/modify and divergent rename, Unicode/case conflict.
3. Snapshot every existing metadata/worktree file before and after preview in a dirty repo; no writes, staging/ref changes, conflict markers, extra worktree or subprocess effects. Bad input/corruption fails closed with stable codes; independent previews do not interfere.
4. Differential Git oracle: git merge-tree --write-tree on equivalent **disposable** Git fixture. Supported clean path bytes/modes equal Git result; supported conflict stages equal inputs. Report intentional conservatism on same-file text/rename/criss-cross, not pretend parity. Verify bytes, not counts.
5. Measure preview elapsed, peak RSS, inspected objects, modified metadata and preserved working bytes using deterministic mixed 16 MiB fixture and 100+ paths. Repeat under longer histories and n>=3. Include exact Git command and no-worktree guarantee. M1 success is correct useful read-only plan, not speed win.

**MR-02: immutable local plan receipt & resolution, after MR-01.** Durable external plan directory initially; explicit root/capability strategy before repo-local records; canonical digest and CAS, old revisions retained, safe selection and bounded reconstruction. Fault-test each write/sync/publish/pointer step; simultaneous resolves one wins, both preserved. Strictly reverify referenced chunks at seal, assess corrupt selected/unselected inputs.

**MR-03: exact candidate seal & guarded local integration, after MR-02.** Existing tree/ordered-parent commit; no checkout to seal. New-directory materialization and fsck/byte checks. Publish only to nonchecked-out branch with old ref CAS and complete closure; concurrent target advance refuses. Crash recovery old or new complete ref, never partial history. Checked-out integration requires later qualification of existing worktree transaction.

**MR-04: bounded text driver and Git export acceptance.** Three-way line merge against Git's clean/conflict oracle, disabled until qualified. Exact supported unsigned merge history export into fresh bare Git repo; strict fsck and verified ordered parents/bytes/modes. Report unsupported signature/tag/submodule/SHA-256 limitations. No live push bridge yet.

**MR-05: independent plans, exact review and CI receipts.** After MR-03/04. Two candidates on same target, include massive binary conflict; no shared uncommitted edits. Both separately green but combined fails CI: stale candidate cannot slip through integration; rebuild exact candidate and invalidate prior checks. Distinguish local informational receipts from authenticated remote security policy. Hosted tests for retry, revoked role, forged/wrong-candidate receipt, conflicting plans and audits.

## Define success against the strongest Git baseline

Ask independent participants including automated agents to resolve a source+binary conflict and resume after forced interruption while unrelated work remains dirty. Compare normal Git merge/rerere/worktree **and** competent Git merge-tree/worktree scripting, not a weak Git setup. Record setup/actions, time to identify base/target/topic, wrong side selections, lost unsaved bytes, time to resume and exact tested tree reproducibility. Include failed cases.

Proposed threshold: zero lost/corrupt data or stale approvals, complete exact variant receipt, fewer user/agent actions or less confusion in interrupted mixed-asset task. Repeat after MR-05 on pair of candidates individually green but combined CI fails; compare actual hosted Git merge queue. No superior Git-market performance claim until measured. If unified plan model fails to show advantage, retain only justified correctness and interoperability work.
