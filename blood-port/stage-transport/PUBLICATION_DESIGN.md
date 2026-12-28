# Next milestone: exact guarded stage publication

Not implemented by stage-transport. The pinned original Go contracts are
`internal/repository/index.go:Stage,index`,
`internal/repository/repository.go:operationLock,lock`,
`internal/storev2/index.go:WriteIndex`,
`internal/storev2/capabilities.go:enableCapability`,
`internal/storev2/graph.go:makeDurable`, and
`internal/storev2/store.go:finish,writeFile,reaffirm`.
A staged index is a pinned tree revision, not a ref update and not proof
that the working tree is still that revision.

## Conservative first writable subset

Start with RAW packed-only complete, independently verified namespaces
(no loose/mixed, compressed, corrupt/missing derived data, journal,
legacy locks, unsupported markers). Use the existing robust raw
packappend/packed-ref writer physical validation and durability code,
not independent untracked or unchecked file writes. First writable
prototype should require **staging-v1 already enabled** and normal
canonical neutral or verified index; a separate safe enablement path
is prerequisite for ordinary init/add. Current transport does flag that
enablement is needed. Filesystem-v1 is independently required for literal
link trees; do not silently elevate it.

Go enablement needs both worktree.guard then write.guard (same order
as staged repository operations). While holding both, recheck metadata
identity, no recovery/legacy lock, exact prior marker and missing or
canonical neutral index only. For new staging capability, full inventory
and all refs/graph verification (not just chosen roots) per Go; write
and fsync canonical neutral index first, rename/metadata-dir fsync,
then stage/fsync marker with staging-v1 added preserving filesystem-v1,
rename/metadata-dir fsync. A crash between neutral index and marker
leaves a permitted neutral pre-enable index. A retry validates/reaffirms
instead of overwriting unexpected index bytes. Already-enabled marker
requires fresh reaffirmation barrier on mutation intent. No need to
reopen a missing/non-neutral stage index as empty.

## Transaction and locking

1. Validate input selection and parse strict sidecar, typed canonical
   prospective index, batch count/order/address/hash/length. Sidecar
   content is untrusted. Do not write based on sidecar alone. On a fresh
   transaction derive the plan from actual current repo and user-authorized
   selected leaves; do not accept arbitrary crafted prior Base/Next or HEAD.
   Separate selection layer must implement exact ignore/tracked discovery
   before exposing standard `add`; experimental explicit leaf API may
   require validated selection.
2. Open and anchor nofollow repository/meta/refs/objects directories, all
   explicit path components; acquire persistent Go-compatible nonblocking
   exclusive **worktree.guard** first (not legacy worktree.lock). Verify
   guard name vs held descriptor identity; recheck no recovery journal and
   legacy locks. Never unlink persistent lock inode. Use same lock-file
   identity/mode and locking semantics as pinned Go; release in reverse
   lock order. Ref update uses only writer guard, so holding worktree.guard
   alone does not pin HEAD/current ref.
3. Under worktree guard inspect live HEAD/current ref/index before capture.
   Retain exact raw marker, symbolic HEAD/ref bytes + stat pins, prior index
   bytes or absence + stat pins, graph and state (neutral/staged/prepared/
   consumed). Full existing index closure validated, including prepared
   Next tree and exact optional sole Base parent. Stale/ambiguous/malformed
   state fails closed. Verify chosen input identities, file/dir path aliases
   and stable fstat identities before/after stream, mode, literal links,
   selected deletions, merged prior entries and prospective indexed tree.
   Build fresh sorted canonical transport, compare it against the requested
   or previously saved intent; never re-stage later live content silently.
4. While retaining worktree.guard, either call packappend which acquires
   its own writer guard and releases it (no nested acquisition), **or**
   refactor its implementation to accept a typed already-held writer
   token. If using separate acquisitions, old/new pack state can change
   between them, so all dependency and metadata validations below must
   repeat under final exclusive **write.guard**. Pack data publication
   may leave completed unreferenced objects if later index CAS conflicts,
   as Go permits. Do not roll those immutable data bytes back.
5. Acquire write.guard second. Verify pins and exact old HEAD symbolic bytes,
   branch ref ID+bytes, old index bytes and identity (not only SHA fingerprint)
   and marker bytes. Verify all prospective tree, Base and optional Next
   roots with existing semantic graph verifier and complete **same pinned**
   physical snapshot: typed links, lengths, pages, whole-file SHA, capability,
   every stored address/representation, all expected old refs/index
   dependencies. For a normal stage plan, Next is zero; classify old
   prepared as pending/consumed exactly as Go. A previously consumed Next
   becomes the new Base. Reject mismatch, do not clear prepared state.
6. While both guards held, reaffirm all physical packs/indexes/catalog
   that underpin verified closures using saved file stat stamps, file fsync,
   close and metadata directory fsync. Full raw writer proof validates
   pack/data/index/catalog and physical snapshot map. Do not infer durability
   from a readable valid object or successful previous process. For future
   mixed store support, reaffirm all actual physical representations and
   loose object directory barriers. Exact Go requires makeDurable before
   publishing any index pin.
7. Immediately before index publication rerun working-file ownership proof
   (anchored exact paths, mode, identity, size/time and raw hash/manifest)
   and deletions under the worktree guard; require same prospective staged
   tree as planned. Also check marker, guard inode, root/meta/refs/objects
   pins, exact old index bytes+stat, HEAD/current ref bytes+stat, and
   pinned physical namespace/stamps. Cooperating guards protect against
   compatible races; cannot claim atomic protection against hostile
   noncooperating processes or device faults. Recheck both before/after
   metadata visibility. Do not pass an unverified path or fingerprint
   from an external command to a low-level writer.
8. Stage exact validated prospective index bytes in exclusive random
   owner-only same-directory temp; fully write, fsync and close, verify
   stable stage inode+length and bytes, atomically rename to existing
   index using old-byte/identity CAS under both guards. Existing index
   required when staging enabled. Sync meta directory; recheck visible
   exact bytes and stat, marker, HEAD current ref, closure/pins. Only now
   return success after releasing both guards. No ref/HEAD updates here.
   Temp cleanup removes only the owned temporary file, no other objects.

## Retry / failures

- Before own index rename, preserve old index and refs. Complete immutable
  packs may already have been published; safe to retain as unreachable.
  On pack publication uncertainty, retry exact pack intent, reverify and
  reaffirm physical namespace; no index publication until closure durable.
- Index rename visible but fsync/ack/release failure is **uncertain**; never
  roll back a visible valid index. Caller rereads exact HEAD/marker/index.
  If current exact prospective index and same expected HEAD, verify that
  stored graph and reaffirm barriers and exact index, acknowledge same
  staged intent. Do not silently restage newly edited working files after
  a prior successful stage: the stage is a snapshot and new edits are
  unstaged. If exact prior index still present, recapture expected selected
  leaves and compare to original intent before retry; if changed, conflict.
  If neither exact old nor proposed index, or HEAD changed, conflict and
  preserve all states. Metadata CAS is cooperative lock-based, not true
  byte-CAS against an uncooperative process.
- Explicitly test all failures before/after pack/index/capability visibility
  and barriers, SIGKILL, fresh-process retry/reaffirm, no-clobber, concurrent
  Go worktree.guard and write.guard contention (opposite-order forbidden),
  stale prior index/HEAD, file/deletion/alias races, malformed sidecar,
  altered dependency pack/index/catalog during validation, symlink and
  FIFO metadata, prepared pending/consumed state, Go old-reader fsck and
  staged tree/index byte parity. Add multi-process stress and real
  power-loss/device fault qualification before production claims.
