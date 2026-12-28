# Read-only staging index planner (Linux pre-alpha)

Pinned Go behavior: `b27e8fbd38d37e4f79c57dc45133321165f36f6e`,
`internal/storev2/index.go` and `internal/repository/index.go`.
**This is not a write transaction.** It does not modify HEAD, refs, index,
markers, files, objects, pack/catalog, or guards. It is the provisional
index-state/merge/encoding part of a future guarded staging transaction.

After adding `staging` to the root Blood workspace (depends on `pv2` and
`pebble_ingest`), from the workspace root:
```sh
blood check pebble_stageplan
blood lint pebble_stageplan
blood test pebble_stageplan --engine native
(cd staging && blood build --release -o pebble-stageplan)
python staging/check_staging.py --go-pebble /path/to/pinned/unmodified/pebble
```

CLI:
```sh
pebble-stageplan inspect <repo>
pebble-stageplan plan <repo> --file existing/leaf --delete vanished/tracked/leaf
```

The canonical index is exact `pebble-index 1\nempty\n` or magic,
big-endian uint32 HEAD text length, symbolic `heads/...` name, base
optional commit typed ID, staged tree typed ID, next optional commit typed
ID, trailing SHA256 checksum. A zero optional ID must be completely zero.
Reject malformed nonneutral index, unsupported/missing marker, advertised
staging with missing index, unadvertised nonneutral index, unsafe metadata
leaf paths, legacy lock or active worktree recovery journal. Ordinary
metadata reads are bounded (8KiB index) and descriptor anchored with
nofollow, fstat identity/stability checks. Packed and loose validation is
through the existing pv2 reader; every stored state root is verified,
including Next commit's exact tree and zero/one ordered Base parent.

- **Neutral:** missing index allowed only without staging capability, or
  canonical neutral bytes; effective tree is the verified current commit
  tree (empty if unborn).
- **Staged:** index head/base must match current symbolic HEAD/commit.
- **Prepared:** valid Next exists and HEAD still equals Base.
- **Consumed:** HEAD equals verified Next exactly; effective staged tree
  remains Next's tree, but planning rebinds Base to current Next, clearing
  prepared Next. Pending prepared state similarly resets Next to zero on
  successful new stage planning, matching Go.
- **Stale:** fail, preserve metadata/history; no repair or neutral fallback.

`plan` accepts **explicit exact selected leaves** rather than arbitrary
Go pathspec/directory traversal; `--file` invokes the measured ROCK ingestion
planner. `--delete` must exist in the prior effective tree and be absent
as a leaf (including a now-existing directory, or file/link ancestor
blocking a descendant, without following symlinks). Unselected original
entries persist. Captured files replace old same path, ancestors or
descendants as appropriate; flat tree is sorted and canonical; portable
path and case/prefix collision checks apply. The planner requires
filesystem-v1 for new symlink entries, and reports if future staging
capability enable is required. Ignore rules and recursive selection remain
the caller's responsibility. Explicitly selecting new ignored files
is not a Go-add-equivalent action until the selection layer exists.

Output is TSV, with state/current HEAD/effective tree and prior index
fingerprint; plan prints canonical prospective index `wire` in hex,
selected object IDs/sizes, merged tree ID, prior fingerprint, effective
entries, and whether staging enable would be needed. No success stdout
on validation failure. New object wires are not retained in this plan;
a later publisher must feed the ingestion/merged-tree object stream to
durable batching, verify all old/new closures, revalidate filesystem/file
ownership and selected deletions under the correct worktree guard, handle
marker enable and exact metadata CAS, fsync/atomic publish index, and
follow recovery/uncertain-publication semantics. The returned index bytes
are **not ready to install** from a command line. Plan merely repeats
HEAD/current/index fingerprint/capability validation after capture; this
is not a transactional snapshot or a lease. Never install those bytes
directly. Unicode alias checks and POSIX mode handling share earlier
ingestion limitations; no Windows/hostile concurrent-writer qualification.

## Evidence

`check_staging.py` creates disposable fresh repositories with the actual
pinned Go CLI, runs Blood before Go for selected operations, compares
prospective index wire **byte-for-byte** to actual Go output and compares
the independently decoded effective tree entries (typed IDs and modes).
Fixture derives a prepared index from actual Go commits, simulates both
before/after exact ref publication on disposable repos, and compares the
next stage to actual Go bytes, never writes through Blood. File contents,
directory modes and symlink targets are compared before/after each Blood
operation; no real user data touched. Go fsck passes after restoring valid
fixture metadata. 37/37 integration checks passed, including 8 initial/
subsequent staged selection variants and pending/consumed Next transitions;
invalid/truncated/oversized index, checksum, kind, missing tree,
stale/base/head, capability, special metadata, recovery and lock rejection.
Three native definitions passed, including 64 deterministic native seeds
and 1000 VM property cases; final lint zero. No performance/safety claim
beyond tested scope.
