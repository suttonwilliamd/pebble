# Blood Pebble implementation tickets

Baseline commit `b27e8fbd38d37e4f79c57dc45133321165f36f6e`. Scope and final acceptance are in [PORT_PLAN.md](PORT_PLAN.md). “Depends” means the prerequisite's acceptance, not merely its implementation. Work in an isolated port directory/repo; all original repos are read-only. No deployment, real-data migration, or replacement of the Go CLI in these tickets. Record exact command, toolchain, inputs and outcome for each gate; errors are part of compatibility.

## PB-BLD-00 — Oracle and repeatable compatibility harness
**Depends:** none. **Status:** partially complete.
- Keep pinned Go build, exact frozen 190-vector format corpus and compatibility V1 samples; verify their blob identities. Standalone copied oracle test already passed in 0.013s on Go 1.24.4 (`oracle/`). Previous ROCK input/output corpus and 59-case comparator are reusable. Do not mistake those for full-system parity.
- Create a tests-only runner invoking Go/Blood by explicit paths, disposable local repos, environment-controlled author/committer/clock where available; compare exit status, stdout/raw bytes, relevant stderr, refs/HEAD/index metadata, object IDs, worktree bytes/modes/link targets, no unexpected files. Normalize only volatile fields; golden time injected or compare decoded semantic timestamps rather than ignore identity-significant bytes. No network except isolated loopback fixtures. Pin Blood 0.0.26 and verify build assets.
- **Gate:** runner self-test catches deliberately wrong output, one changed byte, extra side-effect file and wrong exit code; deterministic fixture outputs; original Go full checkout's `go test ./...` and `go vet ./...` recorded on supported host or explicit blocker.

## PB-BLD-01 — Canonical PB2 byte codec and typed IDs
**Depends:** 00 oracle; pure implementation may run in parallel with 00. **Status:** native object-codec slice passed 164 scoped checks; graph, protocol and marker-related gates remain open. See `format/README.md`.
- Decode/encode all six object kinds, canonical fields/bounds/text/path/ref/mode/timestamps; disallow hidden truncation, extra bytes, malformed lengths, unsupported modes, duplicate/unordered records. Distinguish object addresses vs raw-file hash. Preserve committer extension and identity-significant ordering/offsets. Contract negotiation/ref-intent records parse without adding network service.
- **Gate:** original `TestV2GoldenContract` plus all supplied Blood-side valid/invalid vector assertions and exact output/ID round-trip; producer/consumer differential for random malformed inputs and special timestamp/path/UTF8 cases. The fixture contract's old marker tests do not substitute for current staging extension/capability tests. Do not report graph or store conformance merely from local parsing.

## PB-BLD-02 — Native platform durability and capabilities
**Depends:** 00; parallel to 01. **Status:** Linux init/no-replace foundation verified; complete durability and OS capability gates still open. See [repo-foundation](repo-foundation/README.md).
- Implement injected filesystem/lock/clock/crypto effects; POSIX anchored no-follow identity checks/exclusive namespace moves and same-dir atomic-file publication, directory fsync, process guards; Windows fixed local NTFS write-through backend and symlink/executable limits. Model terminal read errors, bounded buffers, context cancellation; unsupported or blocked native behavior fails closed. Never substitute ordinary rename for no-clobber guarantee.
- **Gate:** isolated native files/dirs/links; refused substitution and special paths; process lock release on kill; repeatable fault matrix before/after each publication barrier. Barrier failure must not falsely acknowledge; no guard deletion. Only supported Linux writes initially; unsupported platforms explicitly reject mutation, platform-specific tests before enabling.

## PB-BLD-03 — Verified loose store and graph/ref/HEAD publication
**Depends:** 01,02.
- Format marker variants (old v2/filesystem-v1/staging-v1/both), exact flat object/ref layout, immutable validated writes, bounded reads and graph verification (all parent/manifest dependencies, tag binding, ref collision rules); ref CAS/FF + closure durability and idempotence. HEAD symbolic updates, complete inventory/Verify incl unreachable/corrupt objects. Read-only open, no implicit repair.
- **Gate:** disposable Go→Blood read and Blood→Go read of exact typed objects and refs; same object and ref bytes. Production tests `TestProductionGoldenConformance`, `TestRefCASAncestryAndTags`, `TestIncompleteGraphsAndCorruptRefsCannotPublish`, `TestPublicationFailuresExposeOnlyCompleteValues`, `TestColdRefPublicationReestablishesClosureDurability`, `TestWriterLockAcrossProcesses`, `TestHEADProcessInterruptionAndRetry`. Error cases unchanged/ref unpublished or explicit uncertain complete new publication. Process kill, old guard, corrupted duplicate, resource limit.

## PB-BLD-04 — ROCK streaming ingestion, manifests and physical packs
**Depends:** 03 (can develop pure chunking in parallel).
- Reuse already-tested original-equivalent ROCK, chunk manifests/pages exact bounds, ordered repeats, raw SHA256, terminal read errors and immutable revisions. Stream copy/ingest bounded memory; no acknowledge failed manifest; complete orphan objects acceptable. Add PBPACK/INDX/CATL codecs + zlib, validate stored/raw lengths and exact compressed frame; derive indexes only in memory until explicit rebuild.
- **Gate:** original `TestManifestConstructionMatchesFrozenGoldens`, `TestIngestFragmentationAndCanonicalBounds`, `TestIngestReaderFailuresNeverAcknowledge`, `TestIngestNeverRepairsCorruptSharedChunk`, `TestCopyFileRejectsSemanticManifestFailures`. Cross-read mixed loose/packed Go and Blood; `TestPackOnlyReopenGraphsAndRebuild`, `TestCorruptPackCannotBeMaskedOrReindexed`, `TestPackCatalogRecoveryAndReadOnlyOpen`, `TestPackProcessInterruptionRecovery`. Memory limits measured on synthetic repeated 8MiB chunks, not entire file buffered. Pack format and logical identity unchanged. No GC.

## PB-BLD-05 — First usable vertical slice: read-only V2 CLI and browsing API
**Depends:** 03,04.
- Build CLI dispatcher with exact help/usage/error behaviors; repo discovery, revision resolution/history, `log`, `show`, `diff`, `branch` listing, `fsck`, store read APIs. Preserve binary raw output/no extra newline, positional CLI diff, text CRLF and final-newline semantics, all-parent ordering and revision ambiguity rejection. Read-only web API groundwork.
- **Gate:** Go creates mixed-history fixture, Blood reads full HEAD/path/tree and binary bytes; compare `log/show/diff/fsck` output/exit with Go by revision, no altered repository bytes/mtime. `TestRevisionResolutionAndOrderedHistory`, `TestRevisionInspectionCLI`, `TestRevisionInspectionReadOnlyDuringRecovery`, `TestRevisionInspectionCancellationAndOutputFailure`, `TestRevisionBinaryRegionsAndLengths`. Unsupported write commands explicit while staged.

## PB-BLD-06 — Local writable snapshot/staging/identity/ignore workflow
**Depends:** 02–05.
- `init` preserves existing workspace, correct default ignore and unborn state; selective immutable `add`/delete, tracked-only commit --all, two-column status/filter, branch creation, config global/local and environment precedence, Git-compatible ignore semantics and explanations, staging/index capability publication, explicit filesystem enablement. Defend path and metadata bounds.
- **Gate:** on *fresh disposable* repos run same init→add text/bin→edit after staging→status→commit→branch→modify/delete→add selected→commit sequence; deterministic compare tree/manifest IDs, staged/work bytes, status codes and identity. Blood-created repo read/Verify by Go and vice versa on copies, no overwrite or reinitialization. `TestStagingIdentityCLI`, `TestStatusScenariosFromLegacyPR5`, `TestIgnoreCLI`, `TestIdentityConfigSerializedLimitCLI`, `TestStagingInterruptedCommit`, `TestStagingIndexPublicationFailure`, `TestStagingOldConsumers`.

## PB-BLD-07 — Scoped checkout/restore with durable recovery
**Depends:** 02,06.
- Same checked path selection and all-conflict diagnostics as Go; preserve unrelated edits, no untracked overwrite, clean index checkout, restore from HEAD/arbitrary commit without staging/branch effects. Journal v1–v4 readers, exact native preimages/intent validation, pinned history and guard order, atomic/no-clobber transition and staged materialization. Retry/automatic safe abort, archive alternates and discoverable receipt. Older unknown dirty bytes cannot be reconstructed.
- **Gate:** `TestCheckoutCLIKeepsUnrelatedEditsAndNamesConflicts`, `TestCheckoutFailureExplainsStepAndRecovers`, `TestFilesystemCLI`, `TestCheckoutRecoveryEveryFaultBoundary`, `TestCheckoutRecoveryEveryProcessBoundary`, `TestRecoveryCanBeInterruptedRepeatedly`, `TestRestoreRecoveryRetainsDirtyOriginal`, `TestAutomaticRecoveryEveryProcessPhase`, no-clobber/permission/receipt tests, v1/v2/v3 compatibility and v4 source restore. Process kill both sides of each barrier, repeated restart and adversarial external edits/rename/parent replacement/symlink/Unicode alias/file↔dir. Required preimages byte-exact retained, stable ref/index; never report completion from abort. Native OS tests before declaring writable platform support; no power-loss claim.

## PB-BLD-08 — Legacy v1 read, migrate, and fixture compatibility
**Depends:** 03–07.
- V1 bounded JSON/base64 objects, content-only hashes, refs/index/tree/commit and bundle formats; separate explicit selected-history migration to new verified V2 dest, source ID map, abort on bad graph/unrepresentable metadata/aliases, destination overlap/race/cancellation, source change; preserve source unchanged. Test frozen V1 samples and generated histories.
- **Gate:** `TestExecutableMigration`, `TestMigrationAllAndSelectedReachableHistory`, `TestMigrationRejectsCorruptIncompleteAndUnsupportedInput`, `TestMigrationDestinationOverlapAndAliasGuards`, `TestMigrationInterruption`, `TestMigrationExecutableMetadataAndHead`. Byte-for-byte source intact; expected typed IDs and reconstructed history; existing destination never overwritten. V1 local commands explicitly reject rather than accidentally migrate.

## PB-BLD-09 — Native Git interoperability
**Depends:** 04–08.
- SHA1 loose and packed objects, OFS/REF deltas, packed refs, branch+tag graph, all parents, identities/author time offsets/modes/link bytes and mappings. Native verified import to new repo, write new bare repo without Git subprocess at runtime. Same reported losses and refusals; preserve source/destination boundaries.
- **Gate:** `TestGitImportExportRoundTrip`, `TestGitImportRefusesWhatItCannotRepresent`, `internal/gitobj` tests; fixture built with stock Git including merges, packed garbage collection, binary and links, annotations and extra headers; run Blood with Git removed from PATH, export checked by stock Git `fsck` and clone/tree/commit IDs. Unsigned representable history round-trips exact; refuse unsupported inputs before destination publication. Fresh-copy Go/Blood interoperability.

## PB-BLD-10 — Local loopback browser, issues and restore preview
**Depends:** 05,07.
- All current routes, pinned permalinks, reachable-commit checks, escaped visible/nonactive content, raw exact download/hash, size/line limits, search, file history, move detection and compare. Read-only default no writes. Issue JSON storage and revision/timeline, guarded atomic append/updates; loopback host, no proxy, same-origin token/limits before POST. Preview fingerprint checked again before restore.
- **Gate:** `TestWebCommandServesExplicitRepositoryOnLoopbackOnly`, `TestWebWriteModeKeepsIssuesAcrossRestart`, `TestBrowsingNeverModifiesRepository`, `TestDefensiveBoundaries`, `TestDownloadReturnsExactBytesOfTheSelectedRevision`, `TestSearchFindsFilesAndCommitMessages`, `TestIssueWritesNeverTouchHistory`, `TestWriteModeAcceptsOnlyLocalSameOriginForms`, `TestRestorePreviewChangesNothingUntilConfirmed`, `TestRestorePreviewShowsBlockedUntrackedCollision`. Full tree bytes/mtimes unchanged for reads; HTTP status/header/route parity, no XSS/active payload or arbitrary file access, no stale confirmation. Do not enable public write deployment.

## PB-BLD-11 — Legacy V1 remote and auxiliary modules
**Depends:** 08; web independent after local read.
- Mirror `pebbled` legacy server/token/health/timeout/shutdown and CLI push/fetch over bounded authenticated V1 bundles; loopback test only until independent crypto/TLS review. Preserve incompatible-format refusal. Experimental combine/remote-resumable/error/cache/legacy storage/ROCK SQLite pathname modules tested and clearly separated; do not activate outdated unsafe routes or GC in production. Reproduce development measurement entry points.
- **Gate:** `TestLegacyRemoteCLI`, `TestLegacyRemotePersistence`, `TestTwoClientRoundtrip`, `TestHTTPBoundaries`, `TestConcurrentCAS`, `TestInvalidGraphHTTP`, `TestClientTransportPolicy`, `TestReadTokenFile`: local two-client Go↔Blood interoperability, invalid token/oversized/graph/stale push rejection, restart persistence, fetch leaves worktree untouched, V2 refused. Legacy prototype/core library unit tests and SQLite schema cross-read/write isolated sample; no dependency on Go subprocess or unqualified external production crypto.

## PB-BLD-12 — Release parity audit, benchmarks, adoption and improvement proposals
**Depends:** 00–11.
- Full executable differential suite and Blood lint/tests across supported Linux/macOS/Windows with documented unsupported cases; Go and Git remain independently installable. Keep a feature/status matrix, tested vs untested, read/write guarantees, version pin and backups/migration instructions. Bench real CLI workflow including large binary revisions and compared Git/Git-LFS, equal algorithm and data, separate format/durability and native timing. Do not gate solely on being faster.
- **Gate:** all shipped surfaces demonstrably reproduced or explicit signed-off intentional change/refusal; zero known data-loss/corruption regressions, old-reader/write gates proven, stress/fault/security review complete before recommend production. Git conversion and basic workflows tested by nonauthor. Bench raw results with medians/range and reproducibility.
- **Follow-on proposals (not parity dependencies):** better user-facing help/restore diagnostics, optional read cache/index with corruption controls, format2 authenticated resumable clone/push/fetch, branch/merge conflict UX, hosting/account permissions, full Git compatibility expansion. Version/capability proposal before any incompatible object/metadata/stream change; separate migration and safety tests. No claim that plan alone implements these.


## Issue tracker
- [PB-BLD-00 — Oracle and repeatable compatibility harness](https://github.com/suttonwilliamd/pebble/issues/32)
- [PB-BLD-01 — Canonical PB2 byte codec and typed IDs](https://github.com/suttonwilliamd/pebble/issues/33)
- [PB-BLD-02 — Native platform durability and capabilities](https://github.com/suttonwilliamd/pebble/issues/34)
- [PB-BLD-03 — Verified loose store and graph/ref/HEAD publication](https://github.com/suttonwilliamd/pebble/issues/35)
- [PB-BLD-04 — ROCK streaming ingestion, manifests and physical packs](https://github.com/suttonwilliamd/pebble/issues/36)
- [PB-BLD-05 — First usable vertical slice: read-only V2 CLI and browsing API](https://github.com/suttonwilliamd/pebble/issues/37)
- [PB-BLD-06 — Local writable snapshot/staging/identity/ignore workflow](https://github.com/suttonwilliamd/pebble/issues/38)
- [PB-BLD-07 — Scoped checkout/restore with durable recovery](https://github.com/suttonwilliamd/pebble/issues/39)
- [PB-BLD-08 — Legacy v1 read, migrate, and fixture compatibility](https://github.com/suttonwilliamd/pebble/issues/40)
- [PB-BLD-09 — Native Git interoperability](https://github.com/suttonwilliamd/pebble/issues/41)
- [PB-BLD-10 — Local loopback browser, issues and restore preview](https://github.com/suttonwilliamd/pebble/issues/42)
- [PB-BLD-11 — Legacy V1 remote and auxiliary modules](https://github.com/suttonwilliamd/pebble/issues/43)
- [PB-BLD-12 — Release parity audit, benchmarks, adoption and improvement proposals](https://github.com/suttonwilliamd/pebble/issues/44)
