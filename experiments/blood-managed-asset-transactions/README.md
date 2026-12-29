# IV09b: managed binary asset transactions (experimental, Linux)

An isolated native Blood implementation of persistent authenticated extent
trees and atomic, equal-length overwrites. No existing Pebble format,
repository, default chunking, garbage collection, or Git compatibility
behavior is changed. This is a prototype, not production durability.

## Store and authority boundary

Use a fresh private mode-0700 disposable fixture directory with an
EXPERIMENT marker ("PBEX-FIXTURE-v1" plus NUL and separately generated
32-byte asset identity) and a precreated exclusive cooperative guard file.
Every operation takes a nonblocking flock. The caller must independently
retain its exact trusted expected generation; the same UID owns both the
fixture and caller. No external protected authority, malicious same-UID
writer/rebound-parent protection, network filesystem guarantee, or Windows
implementation is established. The marker, no-follow directory/file opens,
single-link regular file checks, ordinary named inode/size checks and lock
are scoped defenses, not a hostile-OS security claim.

Nodes are immutable content-addressed records with exactly the IV09
canonical wire/hash. A generation is a 144-byte record:
8-byte PBEXG1 plus two NULs, asset identity (32), predecessor generation
(32), total length (u64 BE), tree digest (32), request digest (32).
The generation filename is the SHA256 of the entire record. Initial
generation predecessor is zero, request digest is raw asset SHA256.
Subsequent request is exact PBEXUP1 plus one NUL, offset and nonzero length
(two BE u64), and replacement bytes, capped at 512 KiB. No append,
truncation, insertion, or arbitrary unmanaged dirty ranges.

For a mutation, open the pinned prior generation, read and hash only
affected nodes/leaf records, verify shape and byte lengths, derive new
immutable leaf/tree nodes while retaining cold child addresses. One
contiguous request can span many leaves and updates the shared path once;
there is no intermediate visible head. Persist exact request bytes
under its digest and exact new generation under its digest. Each newly
installed node/request/generation is staged as a random exclusive file,
fully written, fsynced and checked closed, then atomically renamed
without replacement. An existing identical record is verified and
fsynced rather than overwritten. Sync the store directory before staging
a new HEAD, verify the expected old HEAD under the lock, atomically
replace HEAD, sync directory, check the final head and only then report.
Initial enrollment uses no-replacement HEAD publication.

If process death/failure happens before head rename, old head remains;
after rename, new generation can be visible even if acknowledgement
was lost. Exact same request with the independently retained previous
token may reaffirm the immediate successor only; retained exact request
must match and recomputed token must equal current generation. A conflicting
or older token is rejected. Failed/orphan objects and drafts are not deleted.
No power-loss test is performed: Linux process SIGKILL is not a substitute
for testing cache/device power-loss and filesystem ordering.

Strict export verifies all tree/leaf hashes and shapes and writes full
raw bytes only after complete verification. Historical export accepts an
independently retained generation token (not an arbitrary trusted
source). A selective write will not detect unrelated cold physical
corruption; explicit strict export/scrub does. Exact requester intent and
trusted generation are essential. A watcher alone cannot authorize edits.

## Verification performed

Blood 0.0.26, Clang 19, native release SHA256
1d19fd3d6fd848f15f74c631153e061fab3e67b7068603c6508101d8d05c9fc4.
Python independently builds every canonical node and generation and checks
exact bytes on disk, full raw exports, and historical raw hashes.
51 named groups/checks passed twice, pinned CPU 1 then 2, including:

- Empty, short, exact leaf and non-power-of-two tree bounds; last-byte edits;
  pinned historical export.
- Seven actual SIGKILL process seams (including while a cross-root patch
  has installed only one subtree) and seven normal injected-failure seams:
  partial-tree, nodes, manifest, objects-sync, head-stage, head-rename,
  head-sync. All reopened as exact old or new data; exact retries achieved
  one new generation, repeated lost-ack retry reaffirmed it and stale
  conflicting writes were rejected.
- Exclusive guard contention, malformed patch bounds/framing/unknown fault,
  demanded corruption refusal, cold corruption caught by strict export,
  retained request corruption refusal, asset identity binding.
- Actual existing benchmark 16 MiB seed, same five 4,096-byte edits plus
  one atomic cross-leaf edit; entire seven-generation history exported
  and SHA256 checked. Both batches match IV09 raw SHA and extent roots.

Initial logical store size 16,808,578 bytes; after the five localized
revisions 17,161,478; after a sixth cross-leaf edit 17,297,716 bytes,
including all seven generations, request bytes, guard and marker.
Growth is 489,138 bytes total, roughly 2.9% over enrollment. The five
same-leaf edits each added exactly 70,580 bytes; the cross-leaf edit added
136,238. These are logical file lengths, not allocated blocks, and no
garbage collection is enabled. Each 4 KiB single-leaf edit consumed
66,316 authenticated old node/leaf bytes; cross-leaf consumed 131,974.
This internal counter is old tree reads only, not total disk I/O.

Per-operation wall times (including native launch and real fsync on
the workspace filesystem) are recorded but quite variable, and there
is no like-for-like full-workflow comparator. Do not claim a speedup
against Git, current Pebble or the preceding pure proof-only prototype.

## Reproduce

Build with native Blood and Clang:

    blood build --release -o managed
    taskset -c 1 python check.py

Use PEBBLE_SEED=/path/to/seed.bin if available; otherwise check.py
generates the same deterministic seed in memory and checks its known
SHA256. Testing uses temporary private fixtures and removes only those.

## Gates before any core integration

Protect asset authority separately from mutable worktree data; bind roots
to repository generation and verified policy; full read/verify for
unmanaged changes. Integrate stable-generation lifecycle, actual v2
import/export bridge, recovery semantics including disk/power loss,
append/truncate/insert and batch noncontiguous edits, transaction APIs,
native cross-platform semantics, and tests against the real CLI. For
performance, pack immutable records and batch directory/fsync work without
weakening publication ordering; qualify against equivalent full workflows.
