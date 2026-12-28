# Pebble Blood: guarded loose-object durability prototype

Experimental native Linux x86-64 implementation of part of PB-BLD-02,
against pinned Go Pebble commit `b27e8fbd38d37e4f79c57dc45133321165f36f6e`
(`internal/storev2/store.go`, `durable_posix.go`, `processlock/lock.go`,
`docs/contracts/v2.md`). It writes one **already-encoded, bounded canonical
loose object** at its expected typed SHA-256 address. Use disposable stores
only; this is not a full Pebble writer or production implementation.

## Build and run

Blood v0.0.26 and Clang >=16; glibc with Linux `renameat2` and a filesystem
supporting `RENAME_NOREPLACE` and directory fsync. The package deliberately
has no fall-back that would silently overwrite a name.

The local dependency `pv2` uses the sibling `../format` package; Blood
requires both packages to be members of a workspace at their common root.
The shared verification workspace has this exact `workspace.blood`:

```blood
Workspace { members: ["format", "format-cli", "durability", "repo-foundation"] }
```

The root project may include `repo-foundation` and other packages as
additional members. From the durability package directory:

```sh
blood check pebble_durability
blood test pebble_durability
blood lint pebble_durability
blood build --release pebble.durability.main -o pebble-durability
python3 test_integration.py --blood ./pebble-durability --init ../repo-foundation/pebble-repo
# Optional pinned Go binary to exercise actual Go fsck and writer lock:
python3 test_integration.py --blood ./pebble-durability --init ../repo-foundation/pebble-repo --go /path/to/pebble
```

Alternatively `--init` may name the pinned Go CLI. The integration suite
always creates its own temporary directories; it never accepts a repository
path from the runner.

Prototype CLI (use only synthetic data):

```sh
pebble-durability put <disposable-repo> <typed-id> <canonical-wire-file>
```

`--fail=<stage>` or `--pause=<stage>` explicitly exercise **test hooks**.
The latter pauses at a seam until one byte arrives on standard input or
the process is killed. Stages: `lock-acquired`, `write`, `file-sync`,
`close`, `before-publish`, `namespace-sync`, `after-publish`, `release`.
They are not application features. The tests never induce real disk or OS
failures; the write fault actually produces an incomplete temp, and the
post-rename namespace fault occurs after real publication but before the
real directory sync. The release hook is an acknowledgment failure after
the lock was closed, not an injected failure in the flock syscall.

## Operation contract

* Canonical validation is delegated to the real `pv2` codec: exact schema,
  complete envelope length, correct native kind, and SHA-256 of all bytes.
  The CLI input and an existing loose file are bounded by format kind (8 MiB
  chunk / 1 MiB metadata plus 13-byte envelope). Symlink tree entries and
  explicit committers require their feature marker; dependencies may be
  missing until a later graph/closure verification, matching Go Put.
* All repository components are opened via descriptor-relative no-follow
  operations; strict explicit path components refuse symlink ancestors.
  Marker and directory guards run before and after the persistent native
  writer lock, and again before new publication. Ordinary files are
  required; nonblocking nofollow opens refuse symlink/FIFO/special objects.
  The lock is Go-compatible nonblocking `flock(LOCK_EX|LOCK_NB)` on
  `.pebble/write.guard`, checked against its inode before and after
  acquisition; a legacy `write.lock` fails closed. Never unlink the guard.
* Packed stores fail closed in this loose-only writer. Raw bounded directory
  cursors recognize the reserved `pack-` **byte prefix**, including names
  ending in invalid UTF-8; Blood's text-only DirFd.list_dir silently dropped
  such entries during testing. Count budget applies before accumulating any
  entries. The read/pack work is independent.
* Fresh address: create a random 0600 same-directory temp with exclusive
  O_CREAT|O_EXCL and O_NOFOLLOW, write all already-validated bytes, fsync the
  file, check its metadata identity/length, close, revalidate the visible
  names/marker/lock, verify stage inode+size+timestamps, and publish with
  anchored Linux `renameat2(..., RENAME_NOREPLACE)`. Then fsync the object
  directory and recheck the named object and directory/lock identities
  before acknowledging. A concurrent existing target (even an empty
  directory) is never replaced.
* Existing address: independently validate the existing wire with the same
  codec and digest, require exact byte equality, and issue fresh fsync on
  that exact read descriptor and then on the object directory. Preserve the
  inode and reject any detected substitution or corrupt data. This differs
  from Go's republish-identical-bytes implementation: it reaffirms the same
  immutable inode and directory mapping rather than rewriting a valid
  object. A fresh barrier is still mandatory. This design is Linux-tested,
  not power-loss qualified.
* An intermediate temp is only removed if it still identifies our own inode;
  an interruption can leave a regular `.pebble-tmp-*` ignored by Go, never
  automatically cleaned by the next writer. Cleanup is not recursive.
* Typed failure `PublishError` includes stage, reason, native errno and
  `uncertain`. CLI exit 1 means the attempted new object was not published
  (existing conflicting values may already exist); exit 3 means a complete
  value may be visible but durability/acknowledgment is uncertain. Reopen,
  verify the expected object, and retry the same intent; never assume old
  state won, never roll back a visible object. Identical retries repeat
  object and namespace barriers. A fault during existing valid-object
  reaffirmation is conservatively uncertain as well.
* On successful fresh/duplicate put, the reported counters explicitly count
  **one object file sync and one object-directory sync**, not external
  state/cache/lock operations. No data sync or namespace sync is skipped.

## Verified on Linux

Check, 1/1 native test, lint with zero findings, optimized executable build.
42 black-box disposable scenarios passed with the pinned Go CLI:

- Go independently accepts all six synthetic native object kinds, written
  in dependency-reverse order, once the full graph is present (`fsck`).
  Expected typed IDs come from Python's independent SHA-256 implementation.
  The synthetic staging-enabled store includes the exact canonical empty
  index; capability enablement itself is not implemented here.
- Correct fresh and repeated writes, same inode on duplicate. Rejected wrong
  address/kind, truncated/trailing/malformed wire, incompatible feature
  marker; existing corrupt file/directory/FIFO/link conflict preserved.
- Guard symlink/dir/FIFO and legacy lock fail; packed namespaces and raw
  malformed UTF-8 pack names fail. Repository/path/component symlinks fail.
- Prepublication hooks leave no final object; postpublication hooks report
  uncertainty and leave a retryable object. Separate Python flock and pinned
  Go add are blocked by a held Blood writer lock; competing Blood writer
  cannot publish. An independently created target during the pause is
  preserved by native no-replacement publication; detectable staged-file,
  metadata-directory or visible-object mutation is refused.
- Killing a writer before rename leaves a regular, ignored orphan temp;
  the next writer can acquire the kernel lock and safely publish, without
  deleting the orphan. Killing after rename and before namespace barrier
  leaves a visible complete object on the running host; retry verifies and
  fsyncs it. Go fsck verifies the resulting disposable store.

## Performance design notes; not a benchmark

This prototype has no speed claim. It preserves per-object barriers even
if the file already existed. Its API takes a bounded in-memory canonical
envelope (and decoded records may allocate bounded copies); a future
streaming writer must retain exact length/hash/error semantics.

An eventual **transaction-scoped** batch could stage and validate multiple
objects, sync/close each file, publish no-clobber, then sync the shared object
directory once after all publications. It must withhold every durability
acknowledgment, and any dependent ref/index/manifest publication, until the
combined namespace barrier succeeds. On failure, mark affected publication
outcomes uncertain and reopen/verify/retry by typed ID. Existing immutable
object duplicates still require verification and a fresh appropriate
barrier; a durable memo is valid only for successful barriers observed
under cooperating writer/namespace invariants, never simply for valid
visible bytes or across reopen. Packed copies require their own verified
and durable publication. Before optimizing, add fault injection at each new
batch boundary, process interruption, semantic parity, OS-specific
durability tests and explicit end-to-end measurement.

Limitations: native Linux only; no root metadata creation, no packed writer,
ref CAS, index writer, graph-closure durability, capability marker changes,
automatic recovery, real OS syscall failures, power-loss qualification,
or hostile-concurrent-namespace proof. Cooperating lock users are serialized;
checks narrow but cannot eliminate arbitrary noncooperating races between
syscalls. New-object bytes are validated in memory and written exactly, not
re-read from disk; any storage/after-validation corruption still requires
read-time verification, future fault/power-loss tests and reviewed crypto.
Blood is pre-alpha and its SHA-256 library is unaudited. Do not write a
physical working repository or trust this prototype as your only copy.
