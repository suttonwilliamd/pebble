# Explicit native retention helper integration qualification

Scope: integrate previously frozen exact retention-compact experimental
helper and RR-01A retirement-inspect read-only helper, without default CLI
routing, auto-compaction, GC, capability negotiation, or real repository
mutation. No upstream commit or push. All native CI and fixture runs are
actual untimed Linux Blood execution in an isolated source checkout.

## Exact source-equivalent provenance

Latest remote archive-only base observed during integration:
8a39612ca61cd9795a466b1cf11369bd2fbe5993, tree
a407ede60f2793f71548cb19a97784ab085c298f (preceding archive base
42cfc4d1f99fe568f9c7d38baa94401d858b810a/tree
620b1865ad203e4a5dd10736250abd93177718ed).
Prior verified exact source base f0560f189c93876256f3fd608f11a82c601b1056
and full native fsck staged source tree 1c0b272d07d89941d212b77f6379d29def0a701c.
Authorized remote compare f0560f18 -> 8a39612c returned 126 changed paths
with exactly three native or workflow source changes: format/fsck.blood,
format/main.blood, public-cli/main.blood. All remaining changes are
archive-only. Those three remote blobs and remote workspace/builds,
qualification script, docs and workflow blob SHAs match the local exact
source-equivalent baseline (REMOTE_SOURCE_SHA1SUMS). Rather than rebuild
unrelated archive files, source-equivalent baseline materialized from
previously verified staged Git objects and confirmed full local Git tree
1c0b272d07d89941d212b77f6379d29def0a701c. Local isolated baseline commit
exists solely for exact source delta generation. Do not treat its local
tree as the current archive-containing remote tree.

Applied exactly previously frozen retention-compact files (all original
SHA256SUMS pass) and RR01A retirement-inspect files (all frozen original
SHA256SUMS pass, every file byte equal). RR01A original source retains its
one final blank line in record.blood; Git diff --check advisory recorded,
not rewritten to keep exact tested source. Combined workspace/CI roots
appended, README/WORKSPACE/CI README scope and qualification notes only.
Allowed delta exactly 27 paths in allowed-files.txt. No changes to any
prior .blood implementation, public dispatcher/installer, Go code, CI
qualification script or workflow. Native compaction not wired anywhere;
retired archive inspector never performs writes. New exact local
source-equivalent delta tree 3f55eea745877f8f7ab742e3eea99555857ee57c
(INTEGRATED_TREE). These allowed changes can be layered on the actual
current archive-only remote tree after checking source preimages.

## Actual full native CI

Executed original unmodified blood-port/ci/qualify-native.sh with Blood
0.0.26 (#9278c48e, store vintage #33f2e756), pinned local Clang19, fresh
private compiler cache, BLOOD_NO_VERDICT_CACHE=1, offline mode.
Exit 0. Manifest inventory 32 workspace members, 28 executable roots,
27 test packages, 70 definitions; **70/70 actual native test definitions
passed**, zero failures/skips/refusals. Check passes. Lint exits zero with
two advice-only findings: preexisting reconciliation large Copy struct,
and frozen RR01A local ID unmarked Copy. All 28 exact release roots built,
including existing closure-reduced roots. 164/164 original codec fixture
checks, 37/37 repository initializer and 42/42 immutable durability
disposable cases passed. Existing installed public bundle help unchanged
and still contains native fsck/fsck-inventory; no new retention routing.
No hosted CI result claimed.

CI's external Go variants remain intentionally separate. Actual focused
integration against freshly built current default-policy native binaries:
- **50/50 compact cases**, exact compact recipe reconstruction and
  original full-intent retirement, explicit private-owner/no-GC gate,
  native commit and pinned original Go fsck/show, old full-reader magic
  refusal, faults, process kills, exact retries and pending swap
  retention, foreign inode/namespace/data conflicts, stale completion,
  corruption/missing roots refusal, existing guards, no unique dirty
  preimage or repository object deletion.
- **34/34 RR01A inspector cases** on actual current default writer bundle,
  including generated 16 MiB regular nested archive, exact retained dirty
  image, repeated proof, reference sidecar compaction observation,
  interrupted reference receipt/quarantine states, malformed archive,
  xattrs/link/permissions/lock/refusals and observed races. Native
  inspector itself performs no mutations.
- **44/44 existing public CLI** and **46/46 public checkout/recovery**
  checks with pinned original Go and original process helper; installer
  exact existing eleven-executable bundle stays unchanged.

All eleven installed existing public helper executable hashes are
byte-identical to previous verified full-fsck integration
BUNDLE_SHA256SUMS. Integrated compact helper is identical to frozen
isolated SHA256 18a58b36de01dd44670e903739c3c9cbf07a0022e0a2f41cdcfee4843463069c,
RR01A helper identical to frozen
7904b54e355ef44bd27d9cbf61b11237d8d8d12e9114728da74b3b6ad8975d7e,
and existing seal helper SHA256
4079582f08bb69d034e303ac4a321eafb287040fa6e95b5ee63176ffb41cd916.
Prior large/combined independent storage evidence remains applicable
to these exact helpers with their corresponding proven fixture producer
binaries; no new performance experiment or hosted CI claim here.

## Safety and integration scope

Explicit standalone helper roots only; no default launcher routing, no
automatic compaction in add/commit/restore. Compact output is a synthetic
opt-in no-GC continuation, not a production retention protocol; existing
old Go ignores advisory pins, required retention-aware GC/capability,
portable archive/migration protocol, and broader failure qualification
not implemented. The read-only archive inspector does not issue deletion
authorization or imply dirty image exists in history. Future explicit
archive retirement must acquire fresh guards and revalidate full proof.

Source delta and logs/reports frozen; no upstream mutation. Normalized CI
log replaces local isolated checkout/cache path prefixes only, original
raw CI SHA recorded separately. Disposable fixture directories, full raw
log with internal paths, binaries, generated caches, and local Git
checkout are **not** public archive artifacts. No actual user repository
data touched; retained dirty images in tests were synthetic only.
