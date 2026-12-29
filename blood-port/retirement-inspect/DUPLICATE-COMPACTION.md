# RR01C — explicit duplicate-only completed archive retirement

Native explicit helper, not public dispatcher or default/automatic cleanup.
Only the previously durable, independently byte-proven duplicated backup of
an explicitly named **completed** nested regular restore archive is eligible.
The displaced original OLD (potentially unique uncommitted data) is retained
byte-for-byte in its original inode. No graph/repository objects are removed,
no active journal recovery code changed, no refs/index/worktree accessed by
compaction, no user files deleted.

```sh
pebble-retirement-inspect inspect /absolute/repo worktree-completed-<32-lowercase-hex>
pebble-retirement-inspect publish-recipe /absolute/repo worktree-completed-<32-lowercase-hex> --expect <preview-sha256>
pebble-retirement-inspect compact-duplicate /absolute/repo worktree-completed-<32-lowercase-hex> --expect <recipe-published-preview-sha256>
```

The last command requires distinct explicit authorization and an already
durable validated canonical v1 receipt. Neither earlier command deletes
anything. A retry of the exact receipt-published expected digest may resume
matching quarantined or completed state; outcome on completed retry is zero
new reclaim. Current state digest may also be used after a fresh read-only
preview. A changed anchored root/meta/guard/archive ID, intent/ticket/recipe
hash, supported image metadata or duplicate identity invalidates the expected
proof. Current HEAD/ref/index is intentionally not read: proof is immutable
archive-local, and canonical old bytes remain even if current refs move.
There is no claim that old content is equal to committed history.

## Durability and threat model

Use the existing guarded exact RR01A/B private archive validation and native
lock ordering. Re-read and re-prove original and backup as separate literal
equal ordinary single-link files, intent/ticket and receipt wire/identity,
mode/owner/mtime, path and directory stamps. Verify same guard/root/archive
and closed namespace from anchored no-follow descriptors. Sync retained OLD
and immutable receipt, duplicate and directory before moving any slot.

1. Atomic renameat2(RENAME_NOREPLACE) of ONLY BEFORE to reserved
   `duplicate-backup-pending-v1`. No replace on collision. Sync archive.
2. Verify quarantined duplicate is the same inode and supported metadata
   as the original checked BEFORE (rename ctime may change); exact bytes.
   Reaffirm OLD, receipt, and duplicate; sync archive.
3. Repeat all proofs and namespace checks at final point. The only unlink
   operand is the literal reserved quarantine name, exact validated current
   duplicate, never OLD or arbitrary path. Sync directory.
4. Recheck retained data, receipt, intent/ticket and absence of both duplicate
   names before success. No mutation of OLD, no rewriting receipt.
   Reaffirmation after completed retry never removes anything.

If interruption before or after quarantine rename/dir sync, explicit retry
validates surviving exact state and resumes. If after unlink/dir sync,
reaffirm the retained canonical preimage and durable recipe. Unknown entries,
corrupt or missing images/receipt, foreign name, held/legacy/active guards,
stale token or ambiguous state refuse; no recursive cleanup. Error after a
checkpoint is not success; original remains independently retained. Process
SIGKILL coverage is not simulated kernel power loss.

The explicit policy reduces two independent physical copies after successful
restore to **one durable original**. This is not a backup system. The
Linux cooperative-lock/private namespace contract does not defend against
arbitrary malicious same-UID process writes: Linux has no general conditional
inode-checked pathname unlink syscall. No claim of atomic hostile-filesystem
snapshot. Future public integration should describe this scope, preserve
explicit consent, and keep unique archived preimages out of GC. No default
command routing or policy adoption.

## Actual qualification

Base: frozen RR01B native files, source-equivalent e0b8adc4adb04fa536dfa7f8494fd296e662d343,
tree 313c172083f658aa18f814de6a1995d41c8281c5 plus frozen RR01B delta.
Native Blood 0.0.26 Linux. Uncached native check, 3/3 unit definitions,
release build passed. Three lint advice (existing plain local ID Copy,
adjacent token-role strings in prior helper and new factored token helper);
no errors. Exact previous inspect JSON byte equality and prior suites:
34/34 RR01A and 38/38 RR01B actual regression cases.

43/43 new actual tests: matched five commits / 64 source files + config /
16 MiB asset and four sparse 4 KiB edits; 437 exact canonical objects;
independent full raw pack/index/catalog and 330 historical file image hashes
before and after exactly equal. Native typed graph proof before/after on
second fresh matched fixture identical:
`ok 437 1502 101384000` (native tab-separated output), typed commit
pv2:commit:sha256:0d41b241b589c742b7583b31b3597595fba0c4b831242b504d5757316893ae5f.
Native inspection returned exact selected asset; original uncommitted flipped
byte remains in retained 16,777,216-byte OLD. Old inode, mode, modification
time and all non-duplicate file snapshots unchanged. Reconstruction from
durable recipe returns the exact former backup bytes, supported mode and
mtime. Earlier qualified Python compactor recognizes completed native receipt/
archive; actual Python recipe-published and quarantine states interrupted by
SIGKILL were independently resumed by native compaction.

| Actual file bytes (receipt already durable) | Before | After |
|---|---:|---:|
| Retired archive logical | 33,556,991 | 16,779,775 |
| Retired archive allocated (st_blocks × 512) | 33,566,720 | 16,789,504 |
| Repository metadata logical | 51,052,126 | 34,274,910 |
| Repository metadata allocated | 51,142,656 | 34,365,440 |

Reclaimed **16,777,216 logical and allocated bytes**, unchanged unique original.
Metadata accounting covers files under metadata only, not directories or
external add/commit intents; earlier combined add retention experiment is
separate. These are actual storage measures, untimed.

Six fault checkpoints (before-quarantine, duplicate-renamed,
quarantine-synced, before-unlink, duplicate-unlinked, compaction-synced),
each with real SIGKILL and injected refusal, resume exactly. Seventeen
stale/corrupt/foreign/missing or held-lock refusals, eight injected namespace
race cases, no unintended mutation. The explicit native command never
deletes unique original, receipt, intent or ticket.

### Correction of prior graph-evidence command

Earlier archive experiment's native graph command incorrectly supplied
literal HEAD to verify-graph (native returns `id` error), and its archived
native-graph-check.txt had no stdout; that historic empty output is **not**
a verified pass. The earlier independent storage/bytes tests were valid.
Here the native codec is called with the typed commit resolved first:
`pv2-codec verify-graph REPO "$(pv2-codec resolve REPO HEAD)"`.
The exact prior Python compacted fixture was manually rechecked by this
correct typed command and now actually returns `ok 437 1502 101384019`
(see native-graph-check-corrected.txt). The new native RR01C same-fixture
fresh before/after proof is captured in typed-graph-matched-recheck.json;
full independent before/after histories also succeeded there. No
retroactive association with the earlier missing output.

## Reproduce (only fresh disposable fixture directories)

```sh
blood check pebble_retirementinspect
blood test pebble_retirementinspect --engine native
blood lint pebble_retirementinspect
blood build pebble.retirementinspect.main --release -o retirement-inspect/pebble-retirement-inspect
python3 retirement-inspect/test_compact_duplicate.py \
  --helper retirement-inspect/pebble-retirement-inspect \
  --old-helper /path/to/qualified-rr01b-helper \
  --bundle /path/to/qualified-native-fixture-producer-bundle \
  --reference /path/to/qualified-retired-archive-reference-experiment \
  --raw-audit /path/to/blood-native-16m-benchmark \
  --out /new/disposable/qualification
```

Use existing qualified reference/audit source (fixture.py and
verify_raw_history.py); helper has no Python runtime dependency. Optional
`--full-only` repeats the matched fixture and typed before/after evidence.
See exact reports and checksummed provenance. Prior RR01A/B regression
harnesses rerun unchanged against new native binary. No user repository
paths were used.
