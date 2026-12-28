# Exact-intent native Blood commit coordinator (experimental)
 
This separate candidate isolates changes from the already-qualified
prepublished-object commit writer. It keeps that writer's guarded
prepare → ref CAS → neutral journal transition intact and adds an external
exact-intent transport and raw immutable pack publication step. All
qualification uses disposable repositories; not production-ready.

`pebble-native-commit commit <repo> <fresh-external-intent-dir> <author> <email> <committer> <committer-email> <seconds> <nanos> <offset> <message>`

`pebble-native-commit resume <repo> <same-external-intent-dir>`

`pebble-native-commit resume-prepared <repo>` explicitly resumes a valid
already-prepared/consumed Go-format index with no external bundle. This is
not automatically selected on failure.

The first command freezes the exact already-staged tree, its original
index SHA-256, symbolic branch, expected base, and canonical commit object
bytes. The intent directory must exist outside the addressed repository,
with no symlink path components. No existing intent file is overwritten.
The private mode-0600, checksummed `commit-intent.bin` contains magic
PBCOMMIT, BE64 root/meta device and inode pairs, BE64 branch length and
branch, 64 ASCII hex fingerprint bytes, BE64 wire length and exact object
wire, ending with SHA-256 on all preceding bytes. The commit ID is derived
from canonical object bytes, not accepted as unchecked user text. This is
a local integrity check, not authenticated remote protocol.

Write + fsync temporary intent, atomic noreplace, directory fsync and exact
identity revalidation precede immutable raw pack append. Retry reopens and
freshly syncs exact intent. No nested locks: append holds its own write
guard, then commit obtains worktree.guard followed by write.guard. Before
publish under those locks, commit re-plans and compares exact branch,
original fingerprint reconstructed from staged state, typed ID and raw
wire against the saved intent. The existing guarded writer pins the current
index/ref, complete raw physical state, graph closure and repository
identity across the prepared/ref/cleanup barriers. A changed stage or
history fails closed, even after successful pack append. Its orphan
immutable object is retained; no GC or unsafe rollback.

Prepared/consumed state resumes exact ID and reconstructs original staged
fingerprint rather than changing identity/date/message. Exact completed
neutral index and current branch target are accepted only after verifying
canonical commit bytes, complete physical/dependency closure, branch/name,
marker, HEAD, neutral index, directory/namespace pins, and reaffirming
actual file and directory durability under both guards. No new commit is
made on repeat. If newer staging or history exists, refuse stale external
intent rather than commit unrelated work. Working tree remains unchanged;
stage A, working B commits A.

All existing limits of raw pack/index/catalog, bounded object graph,
supported staging capability and writer guard apply. No automatic worktree
capture or implicit add-all, merge commit, commit signing, remote,
compressed pack mutation, or own time/identity discovery. Explicit user
choice of metadata/time avoids generating a different retry. Advisory
cooperating guard model, not protection against arbitrary hostile writers
or maliciously replaced mount/ancestor after admission. External intent
must be retained by caller until outcome understood; fresh directory for
each new ordinary commit.

Native qualification: 44/44 public CLI cases (see public-cli harness),
including eight injected faults, two SIGKILL exact resumes, a genuinely
paused competing staging write after immutable pack publication, canonical
precomputed commit ID, old Go exact diff/log/status/show and fsck, binary
stdout, malformed paths/intent, and no shell PATH injection. Both packages
one native test each and zero lint. Existing source remains unmodified;
this copy is a review candidate for consolidation with commit-writer.

Build in workspace containing format, ingest, staging, commit-intent,
pack-append, commit-workflow:
 
```sh
blood check pebble_commitworkflow
blood lint pebble_commitworkflow
blood test pebble_commitworkflow --engine native
(cd commit-workflow && blood build --release -o pebble-native-commit)
```
