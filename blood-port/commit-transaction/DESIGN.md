# Prepared-index commit transaction: design and qualification gates

Design only; no implementation, repository mutation, or publication. Source:
Go b27e8fbd38d37e4f79c57dc45133321165f36f6e, internal/repository/{index.go,
index_test.go,repository.go,transaction.go} and internal/storev2/{index.go,
metadata.go,refs.go,graph.go}. Existing Blood staging planner/codec, guarded
loose ref writer and packed-ref candidates remain frozen.

## Minimal scope / dependency gate

First implement staged-only commit of an already durably stored staged tree
in a synthetic loose-only format-2 repo with staging-v1 enabled. No working
tree capture, commit --all, capability transition, checkout, conversion,
deletion, or production repo access. Raw packed support follows using a
unified durable writer session, never by bypassing physical representation
restrictions or staged-index recovery.

Wait for actual staged-index **publication** API. The existing staging
module has decode_index/encode_index, read_index, inspect and StagePlan.
These validate staged graph, prepared parent/tree and state, but cannot
publish durable metadata. Require native transaction-safe interfaces:
- acquire/revalidate worktree.guard, reject legacy worktree.lock and
  worktree-journal, release on every exit;
- acquire persistent write.guard second, retain root/meta/objects/refs
  pins and both lock inodes. Avoid nested public wrappers which acquire
  the same nonreentrant flock. Expose lock-owned primitives from proven
  package or coordinated transaction module.
- immutable canonical object publication and complete graph durability
  evidence (loose actual fd syncs + object directory barrier; packed
  later all physical copies/catalog/index/packs and actual barriers);
- exact index bytes+stat CAS (metadata fingerprint, expected Head/Base/Next
  pins, no malformed/missing neutral fallback), atomic prepared/neutral
  replacement after durable closure and destination dir sync;
- exact typed branch CAS under held guard and current symbolic HEAD pin.
  A ref-only operation is not a logical commit transaction.
- typed outcomes: not published, prepared/pending, branch publication
  uncertain, committed with cleanup pending, success. Generic uncertainty
  alone is insufficient for caller recovery.

## Exact staged state model

Go index wire: canonical neutral "pebble-index 1\nempty\n"; prepared/nonempty
"pebble-index 1\n" + u32 ASCII full symbolic HEAD name length/name, three
33-byte typed IDs (Base optional commit, Tree required tree, Next optional
commit), SHA-256 checksum. Optional absence = 33 zero bytes. Existing Blood
staging.encode_index encodes these bytes; do not invent separate journal.

| State | Verified conditions | Action |
|---|---|---|
| neutral | no explicit staged index | Refuse normal commit: nothing staged; no implicit capture. |
| staged | Next=0, current=Base, index.Head=current HEAD | Freeze exact tree/intent, create commit. |
| prepared | Next≠0, current=Base, index.Head=current HEAD | Verify prepared tree/parents; resume existing Next. |
| consumed | Next≠0, current=Next, index.Head=current HEAD | Already committed; never create another commit. Exact cleanup may re-neutralize. |
| stale | HEAD or current differs from Base and Next | Refuse and preserve every byte. |

Tree change criterion: parent present and canonical tree equals parent's
canonical tree => nothing staged. Unborn branch with explicit stage permits
even empty canonical tree. Canonical tree ID equality only after portable
entry validation. No reading working file bytes for staged-only commit.

## Canonical deterministic intent

Commit kind 5. Use verified staging tree as edge 0, zero or exactly one
parent edge (Base) for ordinary commit. Use pv2.empty_record, pv2.Identity,
pv2.encode and pv2.object_id for exact canonical bytes. Require explicit
author/email/committer/committer email, nonblank message, timestamp seconds
bits, nanos in range, frozen timezone spelling; preserve metadata exactly
including -0000/fractional seconds. Freeze current time once for a new
intent. Fixed explicit identity/time tests must yield byte-identical Go/Blood
wire and typed ID for same complete intent, not two different intents.

Pinned Go retry while still Base may write a new prepared commit for new
message/time retaining staged tree; once Next consumed Go refuses duplicate
commit. Safer minimal first candidate: explicit resume-prepared uses verified
existing Next exactly, never recreates metadata. Same complete intent can
resume exact Next; different intent must fail closed or require explicit
supported replace-prepared action with Base/index CAS, preserving old
immutable object. No automatic replacement of unknown prepared intent.
Preserve Go wire and cross-reader state semantics, distinguish this
deliberately narrower retry behavior from Go's ability to replace prep.

## Minimal transaction with correct lock order

1. Acquire worktree.guard; recheck absent legacy worktree.lock and
   worktree-journal. Acquire write.guard second. Pin locks, metadata
   directories, object namespace. Verify staging-v1 marker, symbolic HEAD,
   branch or entirely unborn heads/main, full current graph, exact index
   bytes/stamp. Validate index Head/Base/Tree/Next and current relation.
   Reject stale/malformed/wrong parent/tree/unsupported physical mixtures.
2. Ordinary staged: construct canonical commit with frozen identity/time,
   durably publish immutable envelope by typed address, validate target graph,
   tree and parent relation. Prepared resume: verify existing Next and reaffirm
   closure durability, do not construct different metadata. Unreachable
   complete immutable object on interruption is harmless; never delete.
3. Prepared index exactly Head=observed symbolic branch, Base=observed base,
   Tree=frozen staged tree, Next=commit typed ID. Before publication verify
   all graph dependencies, actual file/namespace barrier evidence,
   index fingerprint/stamp, HEAD/ref pins. Atomically publish prepared index,
   sync metadata dir, acknowledge internal prepared boundary. No branch
   operation before this positively completed barrier.
4. Verify exact prepared bytes/stamp, same locks/paths, current HEAD/ref Base,
   durable target graph. CAS exact branch expected Base or absent to Next;
   sync ref file and refs dir. Postrename failure is uncertain; do not clear
   index. Reread/recover.
5. Only when branch positively acknowledged, verify HEAD/ref Next and index
   exact consumed state, atomically write canonical neutral and sync meta
   dir. Never erase stale conflicting metadata. Success only after neutral
   acknowledgment and both locks released. Interruption/cleanup failure:
   report committed cleanup pending or uncertain if verification impossible.
   Recovery checks exact Next==current, not message/time heuristics.

No working-tree writes. Staged tree persists when working files changed
after stage. Go commit --all scans selected working files and ownership;
out of scope first candidate.

## Qualification gates / fault matrix

Only disposable fixtures; exact SHA-256 and inode/byte snapshots, pinned Go
CLI plus Blood graph/ref/staging readers. No existing repositories touched.

- Independent Go-generated commit goldens: unborn/root, one parent,
  committer extension, signed/fractional time, -0000, timezone, non-ASCII
  message. Compare exact wire/typed ID, tree contents and parent order.
  Invalid identity/time/type/tree fails before index/ref publication.
- Stage A, change working file to B, add untracked C: commit includes A
  only; working B and untracked C unchanged, pinned Go status reports
  working changes. Explicit staged empty initial tree accepted;
  neutral/nothing staged refused; staged deletions preserved.
- Stale/missing/malformed index, changed HEAD/ref, wrong prepared Next
  parent/tree, conflicting staged plan, pending worktree-journal, legacy/
  special locks and foreign flock fail closed; original metadata
  snapshots unchanged. Only harmless unreferenced immutable object may
  remain where intentionally published before late failure.
- Fail before object pub: staged/current unchanged. After object pub but
  before prepare: old staged state unchanged; complete unreachable object
  allowed, retry same intent bytes valid. Prepared file write/sync/close,
  rename, dir-sync faults: no branch advance before positive prepared
  barrier; old staged or complete prepared state, typed uncertainty.
- Process kill/error at exact Go commit-publish, commit-prepared,
  commit-published, plus ref rename before dir sync, neutral cleanup
  rename before dir sync, lock release. Retry/resume exact preserves A
  while Base; consumed Next cannot produce duplicate or sweep B/C.
  Stale conflict refuses cleanup.
- Cross-process Go/Blood stage/commit and low-level ref writers excluded
  under correct guards. Noncooperating changes at explicit seams detected
  by exact pins/old bytes. No hostile-race/power-loss claim.
- Cross-reader differential: Blood prepared-unpublished state recognized
  by Go status/commit; Blood exact resume of Go-produced prepared state;
  Go detects Blood consumed-but-uncleared state; Blood detects same from
  Go kill fixture. Go fsck/log/show and Blood verify-graph/history/staging
  inspect agree. One-commit initial and multiple sequences demonstrate no
  duplicate history. Go reference behavior (different retry metadata)
  separately tested.
- Report actual object/index/ref file and dir barrier counts. Performance
  only after correctness qualification, paired workloads. Neither timing
  nor process kill implies power-loss qualification.

No implementation until staged-index publication and common guarded
transaction shape exist. Keep this design isolated until parent integrates
after independent review.
