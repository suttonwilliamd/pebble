# RR-01A/B/C — completed restore retirement preview, durable recipe and explicit duplicate compaction

This standalone native Blood helper proves whether the two independently
stored files in an explicitly named successfully retired **nested** restore
archive are literal duplicates. The `inspect` command does not write a receipt, rename,
unlink, compact, restore, remove objects or inspect worktree contents. The new
explicit `publish-recipe` command only publishes a durable reconstruction
receipt and leaves both image slots untouched; see RECIPE-PUBLICATION.md.
The separate explicit `compact-duplicate` command reclaims only its
verified completed duplicate, never the canonical displaced original; see
DUPLICATE-COMPACTION.md. The existing
v4 active restore and recovery implementation is unchanged.

```sh
pebble-retirement-inspect inspect /absolute/nonalias/repository worktree-completed-<32-lowercase-hex>
```

Success emits a single canonical JSON report only after all validation:
state of archive (duplicate-present, recipe-published, quarantined,
compacted), expected SHA256 advisory token binding current anchored root,
metadata/guard/archive IDs, exact intent/ticket/recipe checksums and source
and slot metadata, preimage SHA256/identity/bytes, whether it differs from
the selected restore target, retained=true, history-equivalence=false,
and exact duplicate logical bytes plus allocated file bytes. The latter
are gross duplicate payload allocations, not net savings after a future
receipt. A differing preimage is **not proof** of absence from all committed
history. The known test dirty flip is retained; this helper never claims
graph-backed deletion safety. Already compacted state gives zero duplicate
bytes, while validating the reference recipe and retained original against
the prior intent. A receipt is checksummed, not an authenticated signature.

## Scope and refusal

Linux-only; no symlink root components or aliases, explicit private owned
metadata and archive directories, existing single-link ordinary worktree
and writer guards acquired in the native order (exclusive nonblocking,
read-only descriptors, no lock-file creations). Active journal/legacy lock
refuses. Open existing archive nofollow, bound and validate exact namespace,
no unknown entries. Canonical v4 journal/ticket encoding is copied byte-for-byte
from the pinned nested-restore serializer except local ID type. Only one
ASCII portable nested regular path, nonempty original/target/backup,
Keep=false, directory pins, typed commit IDs; refuses unsupported forms.
Bound each slot to 64 MiB, read/stat and compare SHA/identity/mtime/exec
against canonical record, literal equal bytes, separate single-link inodes,
reject any file xattrs (including ACLs), unsupported backup owner/group.
Validate optional qualified Python sidecar v1 receipt, canonical exact bytes
and bindings; final namespace, lock and inode/stat checks before output.
Read access times are not considered data mutations; ordinary file bytes,
modes, inode identity, link counts, ownership and modification times were
snapshotted in tests. Unrelated repository records and mutable current HEAD/
index/worktree are deliberately untouched. No object graph equivalence claim.

The proof is valid under the existing cooperating locks and anchored private
namespace contract at its validation boundary. Same-UID processes can bypass
locks; no claim of atomic snapshot against a malicious arbitrary process.
Future explicit compaction must acquire locks anew and repeat fresh validation,
not trust this digest as a durable deletion authorization. The inspect and publish-recipe commands do not delete any image. RR-01C
adds a separate explicitly authorized duplicate-only compaction command,
with fresh proof and recovery; never trust an inspect token alone. `--pause-before-final-pin` is a documented test seam,
only stderr marker + stdin wait before last pin; no successful output until
validation completes.

## Verification

Source base f0560f189c93876256f3fd608f11a82c601b1056, Git tree
6ac079e262185ee5a6fa77e5ed6ffb3547c4c954. Blood 0.0.26 pinned official
Linux toolchain. Standalone uncached native check, 3/3 native unit
definitions, release build and 34/34 actual integration cases passed.
One native lint advice: local ID holds Copy-compatible fields; retained
its tested plain structure to avoid an unnecessary final source change.
No errors. Actual integration is untimed, no performance claim. Fixtures
use the independently qualified large-policy producer bundle (base
5a1ecb5797f3b996aab6f6788a6b4bb9f5e7bb74 + exact large policy), which emits
the same canonical v4 archive schema. The exact earlier five-history 16MiB
compacted fixture was also independently inspected successfully.

The test harness creates a disposable repo and actual native add/commit/
nested restore; tests repeated initial 16MiB proof, exact dirty-byte digest
and original inode kept by reference compaction, actual SIGKILL sidecar
receipt/quarantine interruptions and resumed reference states, 17 corrupt
or invalid cases, held guard, invalid root/archive aliases, injected old,
archive, guard, root and new-entry races, and actual inspector SIGKILL.
All refusals have nonzero status, no stdout success and no unintended data
change. See qualification.json. Actual native fsck/graph verification of the
qualified reference compaction is separate in the prior retirement experiment;
this helper neither runs nor weakens it.

Reproduce with a freshly created output directory (only disposable fixture
mutation by the harness, never by native inspector):

```sh
blood check pebble_retirementinspect
blood test pebble_retirementinspect --engine native
blood lint pebble_retirementinspect
blood build pebble.retirementinspect.main --release -o retirement-inspect/pebble-retirement-inspect
python3 retirement-inspect/test_integration.py \
  --helper retirement-inspect/pebble-retirement-inspect \
  --bundle /path/to/qualified-native-fixture-producer-bundle \
  --reference /path/to/qualified-retired-archive-reference-experiment \
  --out /new/disposable/fixture
```

The independent Python reference directory must contain the earlier exact
`compact_retired.py` and `verify_retirement.py` evidence; not runtime
dependencies of this native helper. Native CI inventory integration appends
this workspace member and standalone executable build root. This adds three
native unit definitions. No public dispatcher registration or automatic cleanup. See RECIPE-PUBLICATION.md and DUPLICATE-COMPACTION.md for the explicit commands and qualification.
