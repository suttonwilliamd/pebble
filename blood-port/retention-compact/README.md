# Explicit compact completed add continuation (Linux experimental)

Prototype derived from the frozen native `retention-receipt` seal and
strict guarded stage/physical raw-store proof at reported branch
`5a1ecb5797f3b996aab6f6788a6b4bb9f5e7bb74`, original pinned Go
`b27e8fbd38d37e4f79c57dc45133321165f36f6e`. New isolated module;
not wired to default add, commit or public CLI. Use **only disposable
synthetic repositories**. Explicit opt-in acknowledges advisory retention
pins and no GC. No production, arbitrary hostile writer, or power-loss
guarantee. Old Go repository format remains v2; no marker/schema change.

```sh
# Caller explicitly owns a private 0700 external intent directory;
# native add stages and retains full PBADD as usual.
pebble-retentionreceipt seal <repo> <external-intent-dir>
pebble-retentioncompact compact <repo> <external-intent-dir> --retain-pins-no-gc
# Exact already compact and still-installed stage, reaffirms only:
pebble-retentioncompact resume <repo> <external-intent-dir> --retain-pins-no-gc
```

Do not invoke compaction on unsealed pending intents, user real repositories,
copied/migrated compact directories, repositories with GC/pruning/pack
deletion, or arbitrary noncooperating processes. No repo object deletion,
GC, pin release, ref/index/worktree write, or retired/active worktree
journal cleanup. The only deliberate payload unlink is the explicitly
authorized exact original external add-intent file, *after* compact
exchange, proof and barriers. Owned temporary stage cleanup is
identity-checked; no recursive removal or sweep. Retired dirty preimages
can be unique user data and are outside this workflow.

Old original native add resume rejects PBCMADD magic rather than misread,
reapply or capture new content. Old Go v2 readers continue ignoring the
advisory pin metadata; they do NOT understand any retention contract.
Original Go currently has no production GC command, which is not a future
safety guarantee. The compact representation is **not** an independently
portable archive: requires matching physically bound repo/meta and
external directory, exact immutable pin and receipt and all recipe objects.
Any missing/corrupt object fails closed. Before real use, strict
retention-aware GC/version negotiation must make pins authoritative to every
mutating client and backup/migration must preserve dependencies. Keep
ordinary independent backups where needed. The explicit opt-in is narrow
synthetic protocol acknowledgement, not production authorization.

## Exact compact wire v1 (big-endian)

244-byte external replacement `intent.bin`:
- 8 magic bytes PBCMADD + NUL, version u32=1;
- original bound root dev/ino, meta dev/ino (4 u64);
- original full payload dev/ino (2 u64), held external directory dev/ino
  (2 u64); the original identity protects exact swap retirement across
  process restart, even against same-content new inode substitution;
- original full PBADD byte length u64, SHA256(full original) 32;
- SHA256(full immutable pin) 32, SHA256(full completion receipt) 32,
  SHA256(exact original sidecar) 32;
- SHA256(all previous compact bytes) 32.

The sealed pin retains original sorted type/size recipe and exact hashes;
the receipt retains original sidecar. Reconstruct the full PBBATCH from
all exact physically validated raw stored object envelopes, verify typed
IDs, strict sorted unique order, sizes, SHA and original sidecar/marker/
selection/index. Rebuild canonical full original PBADD 1 and verify exact
length/full digest/trailer; regenerate existing seal evidence and compact
bytes and require exact byte equality to original pin, receipt and observed
compact representation. No new format for stored objects. No checksum
authentication claim; malicious same-uid rewriting and recomputing all
evidence is outside the cooperative model.

## Guarded compact / resume safety sequence

- Explicit opt-in command only. Existing owner-euid private 0700 external
  directory and ordinary private single-link same-owner files; descriptor
  nofollow all path components, reject parent path/symlink, wrong repo,
  internal intent, copied compact external directory. Existing persistent
  nonblocking worktree then write guards, no new locks created. Active
  worktree journal, legacy locks, mixed loose/compressed or invalid raw
  store refused. Cooperative same-repository native/Go operations serialized;
  arbitrary hostile same-uid race precisely between final check and unlink
  cannot be prevented by Linux path unlink; private directory plus both
  cooperating guards define prototype safety boundary.
- Require exact full original or exact canonical compact, existing original
  sealed pin and receipt. Verify/reconstruct full original before any
  operation, strict current symbolic HEAD/base/caps/exact installed index
  bytes, exact selection set and complete semantic graph proof, all
  dependency objects physically verified in same raw pack snapshot. Do
  not recapture live later edits. Subsequent changed stage/commit is stale;
  refuse rather than use completed intent to roll stage backwards. This is
  completion continuation, not a command to reapply an old completed
  selection after reset. Pending original full intent remains ordinary
  pre-compaction workflow.
- Reaffirm actual pack/index/catalog fds, marker/HEAD/current ref/index,
  original source, pin and receipt, actual directory barriers. Pin actual
  repo/head/ref/index, physical namespace/identity, all other retention
  names, both guards, exact original or compact source, directory owner/
  identity, existing pin/receipt and deterministic swap name. No trusting
  self-checksum without exact store and original full reconstruction.
- For full source, stage exact compact at `intent-swap-<original full SHA>`
  using unique own temp + file fsync+close + RENAME_NOREPLACE + directory
  fsync. Existing exact swap compact is reaffirmed, foreign path refuses.
  Full source is still untouched. Recheck all pins and both file identities,
  atomic RENAME_EXCHANGE between original intent.bin and prepared compact.
  **The old full payload remains at swap name**. Verify both visible names
  and exact exchanged inodes/bytes, including original full dev/ino bound
  into compact header. Directory fsync establishes recoverable compact plus
  original before any payload unlink.
- While compact visible, re-reconstruct exactly from durable physical store
  and exact pinned receipt, compare full original bytes/hash and stored
  original dev/ino. Revalidate all pins, source, receipts and original swap
  identity before explicit exact unlink. Directory fsync after unlink and
  final recheck. Foreign same-content but changed original inode refuses,
  including fresh retry. Existing new or foreign files never overwritten
  or removed in observed failure tests. No unsafe heuristic cleanup.
- Crash/fault states: full + no swap, full + exact staged compact, compact
  + exact original full swap, compact only. Exact explicit `compact` retry
  continues allowed state; every foreign/ambiguous conflict retains both.
  `resume` on already compact same installed stage validates/reaffirms
  without deleting pending full swap, reports pending_swap=true; explicit
  compact required for retirement. If newer stage wins before completing
  pending compact, refuse old operation and retain its full swap. A stale
  compact-only intent stays stale and its pin/receipt stay retained. Errors
  after potential swap/exchange/unlink visibility typed uncertain; retry
  verifies actual state, not a speculative rollback.

The native `retired_bytes` acknowledgement is the full original file
length actually unlinked during that successful invocation, not a claim
that an earlier fault-after-unlink reclaimed no bytes. Actual net file
retention is measured by final sizes and independent object closure, not
acknowledgement totals. Pins are never released. Distinct external copies
may share an immutable pin; future release requires explicit validated
lease/ref semantics, not receipt disappearance.

## Build and reproduce

Add isolated workspace member retention-compact beside matching format,
ingest, staging sources. Activate Blood toolchain. Existing native receipt
prototype is a prerequisite but this package independently validates its
exact wire and guards; no shared module source changed.

```sh
blood check pebble_retentioncompact
blood lint pebble_retentioncompact
blood test pebble_retentioncompact --engine native
blood build --release pebble.retentioncompactcli.main -o retention-compact/pebble-retentioncompact
python retention-compact/test_integration.py --go /path/to/pinned-go-pebble \
  --add /path/to/qualified-multi-batch-pebble-native-add
python retention-compact/test_five.py \
  --add /path/to/qualified-multi-batch-pebble-native-add \
  --report retention-compact/compact-five-results.json
```

No timing claim; actual synthetic retained storage only. Default helper
binary paths can be overridden explicitly. Exclude binaries, test repos,
toolchains and caches from source publication.

## Actual qualification

- Native package check, release build, zero lint; one native deterministic
  compact framing and original-source identity test.
- **50/50** disposable actual native cases after ownership strengthening.
  Independent exact PBADD reconstruction, old native reader fail-closed
  compact magic, actual subsequent native commit and pinned original Go
  fsck/history, exact repeat and stale refusal. Unsealed/missing/corrupt
  receipt/pin/store, wrong repo/copy/private-dir/symlink/hardlink refusal.
  13 fault phases and four process-kill points continued exactly, pending
  compact resume retained original swap, explicit compact resumed
  retirement. Same-byte original/pin/receipt inode substitutions,
  external directory and symbolic HEAD replacement, physical pack
  changed after exchange, foreign swap collision, hardlink, chmod and
  original full same-byte foreign inode replacement refused without
  retiring foreign bytes. The original full inode is bound into compact
  header and foreign swap still refuses on a fresh retry. Competing native
  add refused under existing guards; older pending compact after a newer
  stage remained stale and retained its full swap.
- **Actual large five-revision** synthetic fixture: seed 20261228, exact
  16,777,216-byte asset, 64 source-like files + explicit ignore, initial
  stage plus four 4096-byte localized edits/source-line append. Every
  add sealed then compacted before native commit. Immediate independent
  full original reconstruction byte-for-byte, exact current stage and
  all live worktree files/repos unchanged except target external
  compaction; all older compact recipes independently reconstructed from
  final actual store after five commits. Verified 4,295 distinct raw
  canonical objects, exact all physical pack checksums and derived
  index/catalog bytes, complete five-commit topology, all 330 historical
  complete file hashes. Existing native commit succeeds on compacted
  add history. No old legacy full large-reader speed or universal
  production-readiness claim.

Actual retained apparent file bytes (not timing; no worktree restore
journal or worktree bytes included):

| Quantity | Actual bytes |
|---|---:|
| Original five add intent sizes observed before compacting | 85,901,046 |
| Five compact external intents | 1,220 |
| All five pin + receipt evidence | 855,074 |
| Repository metadata incl. five pins | 18,596,605 |
| All external compact, receipt and commit-intent files | 16,409 |
| Total retained repository + explicit external intents | **18,613,014** |
| Total allocated file bytes | 18,767,872 |

Same-history *counterfactual* with observed original full intent sizes
retained and no new pin/receipt protocol: 103,657,766 apparent file
bytes; actual net retained apparent reduction 85,044,752 bytes
(~82.0%). This arithmetic uses exact per-add original full sizes before
each actual compact operation, not a separate simultaneous uncompact
timed run. These 18.61 MB retained bytes deliberately exclude restore
retired archives; prior measured archive overhead remains a distinct
unsolved problem. Dirty/untracked original worktree preimages must not
be blindly deleted. Full raw measurements in compact-five-results.json.

Recommended integration as separate experimental workspace member and
explicit command only, independently review before any merge. Do not
wire default automatic compaction, production data, GC or public
retention promises. Native pins remain advisory; required capability,
strict pin reader/inventory and GC cooperation, backup/migration policy,
and fault-qualification for production on independent environments are
outstanding.

## Explicit native ADD retirement policy

The optional native public ADD mode --retire-completed-no-gc orchestrates these
standalone checks with the same staged intent identity. Only use disposable,
explicitly authorized private 0700 external directories; no GC/pruning/pack
deletion and no portability claim. Normal ADD retains full PBADD. The CLI root
now resides in the sibling -cli package; output binary path and command options
remain the same. The historical qualification above described the standalone
operation prior to this integration; do not infer ordinary default retirement.
