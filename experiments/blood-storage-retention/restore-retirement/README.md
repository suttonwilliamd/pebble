# Completed restore duplicate-retirement (disposable research prototype)

A successful nested restore currently moves its active journal to a random
`worktree-completed-<32 hex>` directory and syncs the metadata directory.
The directory retains both `before-000000` (a durable independent backup)
and `old-000000` (the actual displaced inode), plus the canonical version-4
intent and move ticket. The two full files are needed by the active
transaction's strict recovery guards. They are no longer needed in duplicate
to retain the image after a successful retirement. **Never touch an active
journal. Never remove a dirty preimage itself.**

This prototype is explicitly invoked only against disposable test repositories
and is not integrated into the native CLI. It does not read or modify the
worktree, refs, index, or object store. It takes the same writer/worktree
cooperating locks, verifies ordinary anchored private directories, validates
the checksummed completed intent and move ticket, opens both slots nofollow,
checks size/mode/executable/mtime/identity and exact bytes against the intent
and each other, and requires separate regular single-link inodes with no
xattrs. It syncs the retained old inode first, records a durable checksummed
recipe with the old and backup metadata and image SHA256, then makes an atomic
no-replace rename of the redundant backup into a private quarantine name.
It revalidates the receipt, intent, old and quarantined bytes/identities in the
same locked operation before unlinking only the duplicate quarantine and syncing
the directory. Reentry recognizes recipe-published, quarantined and completed
states; a partial/corrupt recipe refuses rather than reclaiming anything.
Dirty content stays in the original displaced inode, including its original
mode and timestamps. The recipe preserves the backup mode/uid/gid/mtime and
bytes reconstruction but makes no promise to recreate the former backup inode,
ctime or atime. No graph pin or object is removed or needed for reconstruction;
this is lossless single-copy archival, not graph-based garbage collection.

## Verified data and scope

Source base: 5a1ecb5797f3b996aab6f6788a6b4bb9f5e7bb74, tree
aa6bf77ec5e880b368a6968db3a14380b70cacd4. Native fixture producer uses the
separately qualified large-policy patch (recorded by checksum), same other
native source, Blood 0.0.26; exact binary checksums included. The Python
prototype has no source or binary modifications to the native restore path.

Exact deterministic 16MiB asset seed 20261228, 64 generated source files,
one ignored config and four sparse 4096-byte edits; five commits. Dirty
preimage created by flipping the first byte; actual native restore returns
the committed bytes. Compare only metadata **file** bytes (not parent/external
intent directories and not directory inode allocations).

| Measure | Before | After |
|---|---:|---:|
| Retired archive logical file bytes | 33,556,337 | 16,779,790 |
| Retired archive allocated file bytes (`st_blocks * 512`) | 33,562,624 | 16,789,504 |
| All repository metadata logical file bytes | 51,051,491 | 34,274,944 |
| All repository metadata allocated file bytes | 51,138,560 | 34,365,440 |

The duplicate had exactly 16,777,216 logical and allocated bytes, while
recipe overhead consumes a small amount. This is approximately 50% of the
retired archive and 32.9% of this repo's metadata. The 16MiB unique dirty
preimage is still fully retained, with the original inode identity. Rebuilding
the backup from that preimage produced exact bytes, mode and recorded mtime.
Native inspection after compaction returned exact HEAD asset bytes; native
verify-graph and five-entry history also succeeded. Nonarchive repo file/mode
snapshots remained equal. External add/commit intent storage is independent.

The actual-process SIGKILL fixture exercises after recipe durability, after
quarantine rename+dir sync, immediately before unlink, after unlink+dir sync.
All resume safely. Refusals cover corrupted old/backup bytes, link count,
symlink, active journal, corrupted receipt, and injected old/quarantine/archive
replacement. All retain an exact dirty preimage. The post-compaction operation
is idempotent. These are untimed tests, not a speed claim.

## Safety and adoption limits

- Linux only; single-file regular completed nested version-4 restore. Refuses
  symlinks, hardlinked originals/backups, xattrs, unknown slot names, ambiguous
  recovery state, absent guards, stale identity and mismatched ticket.
- Existing private directories and cooperative lock discipline are required.
  This is **not proof against a hostile process with same-user write access**:
  Linux has no conditional inode-checked unlink, so a malicious write can race
  between final validation and unlink. Do not ship or run against a real repo
  without a documented exclusive maintenance/root namespace contract and
  appropriate native race controls. Do not run automatically during restore.
- Loss of redundant physical backup reduces redundant storage after
  completion; user may opt for two copies. Dirty bytes remain one durable
  canonical copy, and the original inode stays. A future explicit recover-
  archived-content command should make dirty retained images discoverable and
  reconstruct backup data with checksum verification. Never let routine
  retention or future GC delete the only dirty canonical copy.
- Production integration should atomically publish the recipe via a temp
  staged file and no-clobber rename, add explicit qualified single/whole-tree
  schemas separately, expose retained unique preimages and reclaimable
  duplicates in storage status, prevent concurrent active transactions, and
  cover faults at syscall-level publication boundaries. It should not interpret
  the new compacted receipt as an active legacy journal. Old snapshot tools
  have no new receipt support; no cross-version recovery compatibility claimed.
- No graph-derived full preimage deletion proposed. Such deletion would need
  independent proof against verified immutable object graph, durable pins,
  recoverability under later ref movement/GC, and distinct scope.

## Reproduce (fresh disposable directories only)

```sh
python3 verify_retirement.py --bundle /path/to/qualified-native-bundle --out /new/disposable/fixture
```

The harness creates native repos itself. No arbitrary paths from a repository
or external test commands are executed. The only source of deletion is the
explicit research function targeting its verified private duplicate slot.
