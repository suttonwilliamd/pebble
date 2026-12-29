# Native immutable completion receipt and pin (Linux prototype)

Independent next stage of the intent-retention design. Source based on the
latest native staging implementation at reported branch
`5a1ecb5797f3b996aab6f6788a6b4bb9f5e7bb74` and original Go contract
`b27e8fbd38d37e4f79c57dc45133321165f36f6e`. The shared source snapshot
is not a git checkout; root coordinates provenance and integration.
No mutations to earlier shared packages. Until integrated and reviewed,
use only disposable synthetic repositories. No production or power-loss
claim.

## Explicit command, no compaction

```sh
pebble-retentionreceipt seal <disposable-repo> <external-existing-add-intent-dir>
```

No default invocation by add/commit, no stage/ref/HEAD/working-file write,
no deletion or replacement of full intent, pack, pin, receipt, or archive.
Exclusive same-directory temporary files may be removed only by their own
identity-checked stage cleanup on ordinary completion/failure, never
recursive deletion or sweep. Process kills may leave own hidden temps.
Receipt and pin are immutable by protocol: mode0600 no-clobber publish,
only exact bytes of existing ordinary single-link private files reaffirmed.
No OS immutable bit or authentication claim. SHA checksums are corruption
detection, not protection against hostile recomputation.

The pin is experimental metadata ignored by existing old Go v2 readers.
It does **not** activate a required capability or magically modify an old
GC; no implementation of GC, pin release, pruning, compact replacement,
or receipt-only resume is supplied. No user data is reclaimed. A future
retention-aware GC must honor all pins under the writer guard and must
reject unrecognized required capability/protocol before any payload
retirement. Backups must preserve the full original bundle until then.

## Guarded proof and publication order

Open nofollow root/meta/refs/objects and explicit external intent path
component-wise; refuse parent traversal, symlink path, repo-inside intent,
wrong binding. Existing Go-compatible worktree.guard then write.guard
exclusive nonblocking locks (no creation), legacy locks/recovery absent.
Open pristine private single-link intent.bin, validate original PBADD
checksum/length/root-meta physical binding/exact sidecar/batch framing.
Use existing stage-writer's strict parse, exact sorted batch typed IDs and
physical wire equality, captured/deleted tree selection and complete selected
set, actual current symbolic HEAD/current base/marker and exact prospective
canonical index equality, complete bounded raw pack/index/catalog physical
validation, shared graph semantic verification and pinned closure. No
recapture of later working edits. Pending, stale, divergent or forged
intent cannot install anything or create completion evidence.

The seal establishes that this exact intended stage is *currently
installed and durably reaffirmed*, not that a particular earlier process
successfully acknowledged it. Exact byte equivalence is the same resume
admission used by existing stage writer. Do not retroactively infer
completion of old superseded intent from its object presence.

Reaffirm actual physical pack/index/catalog, marker, HEAD/index, current
ref, original bundle file and corresponding directory barriers. Pin actual
source name/identity/bytes, external path and directory, both locks,
repo/refs/objects namespace and exact physical state plus full old ref
catalog. Check both evidence paths before any publication. If receipt
already exists but matching pin absent, refuse; no repair by inference.

1. Stage private exact pin bytes exclusive same-directory temp, fsync
   file, close. Recheck all pins, original bundle, both evidence old
   absence or exact observed identity. Atomic RENAME_NOREPLACE,
   directory fsync and exact visible identity. Pin becomes durable
   before any receipt is published. Existing exact pin fsync+directory
   reaffirmed without rewrite.
2. Recheck full repository proof, exact pin, original bundle and external
   dir identity. Stage private receipt, file fsync, close, same all
   checks, atomic no-clobber rename, directory fsync, exact visible
   identity. Existing exact receipt reaffirmed without rewrite.
3. Postpublication revalidate exact same pin and receipt inodes/bytes,
   source original, all metadata/physical namespace/graph pins and
   guard ownership, then acknowledgement. Real process errors before
   visibility refuse; possible visibility or later failure returns
   typed uncertain. Exact retry on same installed stage checks/refirms
   original full intent and known evidence. If later stage won, a
   pin-only interrupted operation remains a conservative orphan pin:
   no retroactive receipt, no removal. Both intact later-stale files are
   retained; this command refuses re-sealing stale intent.

Independent advisory guards protect cooperating processes; cannot make
arbitrary hostile rename/fsync/mount changes atomic. Observed same-byte
foreign inode replacement, corrupt pack, conflicting evidence, directory
replacement and races fail closed. No arbitrary post-check attacker
protection or real device power failure test claim.

## Proposed exact binary envelope v1 (all integers big-endian)

Pin filename `retention-pin-<sha256(full original PBADD bytes)>` under
metadata. Contents:
- ASCII 8 bytes PBRETPIN, version u32=1
- root dev/ino, meta dev/ino (4 u64)
- full original PBADD length u64, SHA256(full) 32, original PBADD trailer 32
- SHA256(exact sidecar) 32, SHA256(prospective index wire) 32,
  SHA256(full PBBATCH) 32
- typed stage tree 33 (kind + digest), recipe length u64
- recipe exact PBBATCH header 12, then sorted original 41-byte prefixes
  (typed ID 33 + wire length u64) for every envelope, no payload
- SHA256(all preceding pin bytes) 32.

External `completion.receipt`:
- ASCII 8 bytes PBRETRCP, version u32=1
- same four root/meta binding u64
- original PBADD length u64, SHA256(full original) 32
- SHA256(full pin bytes) 32
- sidecar length u64, verbatim original sidecar
- SHA256(all preceding receipt bytes) 32.

Full PBBATCH and exact original PBADD can be reconstructed from original
sidecar and typed immutable wires proven by pin recipe; independent test
parser checks byte identity. Pin contains every selected object even if
later unreachable, not just current stage tree. This is candidate future
lease format; no GC parser/action or compaction activated. Retain original
full bundle, receipt and pin. No retired worktree archive work here.

## Reproduction

Isolated workspace needs members format, ingest, staging, retention-receipt,
with matching current native source for dependencies. Activate the pinned
Blood toolchain. Build/check/test/lint root package:
```sh
blood check pebble_retentionreceipt
blood lint pebble_retentionreceipt
blood test pebble_retentionreceipt --engine native
blood build --release pebble.retentionreceiptcli.main -o retention-receipt/pebble-retentionreceipt
python retention-receipt/test_integration.py --go /path/to/pinned-go-pebble \
  --init repo-foundation/pebble-repo --add add-workflow/pebble-native-add \
  --commit commit-workflow/pebble-native-commit
```
Test harness uses generated disposable fixtures and original Go only as
independent compatibility oracle. No timings.

### Qualified results (untimed)

- Native package check and release build; one native deterministic framing
  unit test; zero lint.
- **47/47** small actual native disposable integration checks. Independent
  wire oracle rebuilds exact original full PBBATCH and PBADD from pin
  recipe and exact raw stored canonical wires. Fresh seal and exact retry
  preserve original full bundle, stage, refs, old pack/index/catalog and
  later live working edit bytes/inodes. Original pinned Go staged fsck
  passes; original native add resume and subsequent native commit still
  work, original Go fsck and historical show pass; existing pin/receipt
  remain exactly unchanged. No old-Go GC protection is claimed.
- 14 injected publication failures, 3 process SIGKILL boundaries with exact
  retry, unresolved pin-only superseding newer stage refuses retroactive
  receipt. Existing receipt without pin refuses, conflicting receipt/pin
  never overwritten, wrong repo, unsafe external symlinks, inside root,
  hardlinks and nonprivate source refuse. Existing guard contention, source
  same-byte new inode, external directory replacement, current index
  same-byte inode replacement, new foreign receipt, same-byte pin/receipt
  substitution, unrelated retention namespace race, and post-verification
  changed pack fail closed. Corrupt pack/index/catalog refuses before pin.
  Other retention names have exact ordinary private single-link identity
  snapshot, but unrelated existing pin contents are not parsed as GC leases.
- **Actual 16 MiB +64 source +ignore** seeded fixture native add with 4,252
  canonical records, two packs (4,096 +156). Native initial seal and
  exact repeat both reported 11 file/6 directory syncs. Full original
  intent **17,228,616 bytes** remains unchanged: pin **174,629 bytes**,
  receipt **8,253 bytes**, total **182,882 additional retained bytes**.
  Independent oracle reconstructed the exact full original bundle from
  actual raw store and pin recipe; metadata, stage, refs, pack/index/
  catalog and all 66 live worktree images unchanged except intentional
  new evidence. No bytes removed, no compaction, no performance claim.
  Report evidence storage as additional overhead until safe compact
  replacement actually exists.

Reproduce the larger qualification separately (requires 8192-record total
native add, not a stale earlier single-batch executable):
```sh
python retention-receipt/test_large.py \
  --init repo-foundation/pebble-repo \
  --add /path/to/qualified-multi-batch-pebble-native-add \
  --seal retention-receipt/pebble-retentionreceipt
```

Recommended integration is as an independent workspace member only.
Do not add it to default add/commit invocation or advertise retention
protection in public CLI. Unified check/native unit and integration suite,
independent review of locks, namespace pins and evidence order, then archive
source/results. Future work: strict pin reader/inventory with required
capability and GC lease protocol, receipt inspection and recomputation,
explicit compaction authorization with crash-safe version negotiation,
fault/process-kill matrices of replacement and lease lifecycle. Multiple
external copies of the same full bundle may share one immutable pin;
no future single receipt deletion can safely release it without explicit
registration/refcount or conservative permanent-root policy. This
prototype has no release mechanism.

## Explicit native ADD retirement policy

The optional native public ADD mode --retire-completed-no-gc orchestrates these
standalone checks with the same staged intent identity. Only use disposable,
explicitly authorized private 0700 external directories; no GC/pruning/pack
deletion and no portability claim. Normal ADD retains full PBADD. The CLI root
now resides in the sibling -cli package; output binary path and command options
remain the same. The historical qualification above described the standalone
operation prior to this integration; do not infer ordinary default retirement.
