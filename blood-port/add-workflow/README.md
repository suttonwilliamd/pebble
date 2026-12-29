# Native explicit add orchestration (Linux pre-alpha; disposable only)

This is the actual end-to-end Blood native `init → add` workflow using
the existing native repo-foundation initializer and the safe staging
capability transition, selected leaf object transport, raw pack append,
and guarded staged-index writer. No Go execution or subprocess
orchestration is required for native add. The original Go CLI is only
an independent oracle/legacy reader/commit consumer in the integration
test. **Use disposable synthetic repositories only.** No actual user repo
was accessed. This remains narrower than the full Go `pebble add`.

Pinned Go source: `b27e8fbd38d37e4f79c57dc45133321165f36f6e`,
especially `internal/storev2/capabilities.go,index.go,pack.go,graph.go`,
`internal/repository/index.go,worktree.go,repository.go` and Go
processlock. Namespace helpers in physical.blood copy the verified raw
pack writer's bounded pinned physical validation and durability code
without changing earlier frozen modules; consolidate such helpers later.

## Build and reproduce

After adding `add-workflow` to the root Blood workspace:
```sh
blood check pebble_addworkflow
blood lint pebble_addworkflow
blood test pebble_addworkflow --engine native
(cd add-workflow && blood build --release -o pebble-native-add)
python add-workflow/test_integration.py --go-pebble /path/to/pinned/pebble
```
The harness also requires existing `repo-foundation/pebble-repo` and
`pack-writer/pebble-packwriter` binaries to construct independent fixture
inventory cases. The add binary itself directly invokes existing Blood
package APIs (qualified native FFI providers) and captures the
stage-transport binary/sidecar via the native StdIo Capture layer.
No subprocesses or shell are involved inside native add.

Example **disposable only**:
```sh
mkdir /tmp/test-repo /tmp/test-intent
(cd /tmp/test-repo && /path/to/pebble-repo init)
printf 'version A\n' >/tmp/test-repo/a
pebble-native-add add /tmp/test-repo /tmp/test-intent --file a
# Retry this exact prepared stage, NOT a new stage of current working bytes:
pebble-native-add resume /tmp/test-repo /tmp/test-intent
```
A new stage uses a **new external intent directory**. The CLI accepts
explicit selected leaves (`--file relative/leaf`) and explicit missing
tracked leaf deletions (`--delete relative/leaf`); no directory recursion,
automatic ignore/tracked discovery, empty-root selection, or full pathspec
semantics are claimed. The caller supplies already-vetted selection.
This prototype supports empty or complete bounded raw packed-only native
format-2 stores, including the staging-enabled state. No mixed/loose-only
writable repo, compressed existing pack, unsupported marker, invalid
derived data, legacy lock or active recovery journal accepted. One batch
per invocation: up to 4,096 canonical raw object envelopes, 64MiB
transport, 128 existing raw packs / 64MiB aggregate existing+new physical
pack limit, bounded metadata. It may scan selected payload larger than
the distinct-object limits before refusing; it does not silently change
ROCK policy to meet a limit (e.g. a larger stock Go benchmark may exceed
the count cap). This orchestration uses an in-memory bounded binary/sidecar
capture on top of the existing anonymous streaming spool and the bounded
raw pack writer; not a claim of fully streaming/native speed.

## 1. Safe staging enablement

Native init creates the filesystem-v1 marker and no index. Native add
checks its external intent namespace before enablement. Acquire
persistent nonblocking **worktree.guard then write.guard** (same pinned
Go order), plus descriptor nofollow root/meta/refs/objects and guard
inode pins. Reject unsupported metadata, legacy locks or worktree recovery.
Plain old marker (no staging) may have missing index or exact canonical
neutral index, never non-neutral. For empty object store, require empty
ref catalog and valid unborn HEAD. For existing complete raw-only packs,
independently validate every physical representation and exact derived
index/catalog; before enabling staging, verify the full inventory of
logical roots, all references and existing closure, as pinned Go requires.
Invalid unreachable object graphs are not ignored.

Fresh fsync of complete pack/index/catalog, existing marker/HEAD/index
and exact ref files and directory barriers. If absent, stage exclusive
neutral index bytes, file fsync, close, compare old absence and exact
marker/HEAD/capability/ref/raw pack namespace, atomic no-clobber rename
and meta directory fsync; **only then** stage the new canonical marker
with staging-v1, retaining filesystem-v1 exactly when previously present.
Recheck exact old marker/index and other pinned state, file sync and
atomic marker replacement, directory fsync, verify visible bytes and
all pins. After neutral-only interruption, the existing neutral index
is validated and reaffirmed, not replaced with a new inode. Already
enabled marker/index remain exact same bytes and inodes, with fresh
validation/barriers. Staging enabled without index is an error, not
permission to create neutral. Do not enable filesystem capability
implicitly. Unlock in reverse order. Failure after neutral or marker
visibility may be uncertain; retry reaffirms exact observed state.
This mirrors Go's neutral-before-marker durability ordering, rather
than merely setting feature flags.

## 2. Durable external exact operation intent

Capture stage transport against actual current HEAD/base/index/marker
and selected file bytes; current canonical prospective index and full
raw typed PBBATCH are retained in a bounded in-memory representation.
No packs have been published yet. Save one checksummed binary bundle
`intent.bin` inside caller-provided external intent directory using
exclusive mode-0600 same-directory temp, file fsync+close, atomic
no-clobber rename, directory fsync and identity check. Bundle
`PBADD\0\0\1` holds root/meta dev+inode binding, lengths then exact
sidecar and exact PBBATCH, SHA256 trailer. Intent directory nofollow
anchor; ancestor walk rejects input repo/root or metadata directory
identity, even nested or relative paths. Symlinked directory or file,
preexisting intent (including unrelated bytes), wrong-repo identity,
malformed/tampered bundle fail closed. Do not overwrite or automatically
delete user-provided files. Existing intent requires the explicit
`resume` command. The intent file is experimental, outside the repository
format; retain it until completion is known. A newly created external
parent directory must itself be supplied as durable by caller. Normal
file data can be sensitive: no external transmission and mode-0600
intent; discard or protect it when no longer needed.

## 3. Coherent optimistic add phases (no nested locks)

After durable intent visibility, resume reopens it with nofollow,
validates exact bytes/checksum and repository identity, freshly syncs
file/directory and verifies identity. Strict sidecar parser verifies
marker/HEAD/Base/prior index and exact canonical prospective index and
batch SHA. If current index is already exact prospective state and HEAD
still matches, skip pack append and invoke guarded stage writer's
exact-intent reaffirmation; never accidentally stage live edits made
after the earlier successful stage. If expected old index still current,
recreate the canonical transport from exact requested capture/deletion
proofs and compare complete raw bytes and sidecar to original intent
before pack mutation. Stale worktree/metadata or forged bundle fails.

Call raw pack append directly with exact byte batch; its own writer guard
is acquired/released (no outer guard or deadlock), existing complete raw
namespace/pack identities are validated, duplicate object addresses
reused, new immutable pack fsynced/published durably before derived
index/catalog. Recheck repo and external intent pins. Call actual
guarded stage writer directly; it reacquires worktree then writer guard,
verifies all dependencies from the same physical packed snapshot plus
semantic graph closure, expected prior index exact fingerprint/bytes,
marker and HEAD/current ref, selected content and deletions from live
worktree, all durability barriers, atomic index CAS+directory fsync.
The two phases are deliberately optimistic, not a single held transaction:
if a concurrent compatible operation or live edit wins in the gap,
the old intent cannot overwrite newer staging. Complete unreferenced
immutable objects may remain as the Go store allows; retry exact
saved intent, not a fresh capture, or leave unreferenced data alone.
No refs/HEAD updated by add; a later commit is a separate operation.

Faults before saved intent may leave capability enabled but no batch;
new add can retry. Faults after intent survives: use `resume`. If pack
durability was uncertain, append validates/repairs its permitted derived
metadata and dedups exact existing immutable objects. If index publication
was visible but unacknowledged, successful exact retry reaffirms the
stored revision while keeping later working edits unstaged. Status 1
indicates failure of intended stage/enable; completed orphan immutable
pack or prior capability enablement may remain. Status 3 is uncertain
publication/ack; inspect and resume, not automatic rollback. Do not
discard the intent until the result is resolved. Locks are cooperative,
not protection against arbitrary external noncooperating writers,
filesystem alias attack at arbitrary post-check boundaries, or device
power failure. No production power-loss claim. Future integrated commit,
mixed/compressed writable stores, full ignore/staging scan, multi-batch
transactions, checkout/recovery, Windows and migration still outstanding.

## Verified evidence

**59/59 disposable integration checks**, two native tests, 64 deterministic
native seeds and 1000 VM property cases; release build, zero lint.
First native init→native add enabled marker/index with no Go mutation,
published 13 raw objects, exact marker/index bytes equal independently
initialized Go oracle. Go staged status exact, Go fsck succeeds packed
only. Exact resume leaves staged A and working B independent, second
native selected merge/deletion matches actual Go index, and actual
old Go commit consumes native index; subsequent working C remains
unstaged and Go show returns staged B. Native enable existing marker/
index unchanged inode, interrupted neutral-only recovery, valid raw
inventory preserves packs, invalid unreachable graph rejected. 12
capability fault stages, 3 capability SIGKILL points, pre/post-intent
workflow failures and 3 additional whole-workflow kills; pre/post pack
and index publication faults, exact resume, stale content and competing
native add rejected, intent namespace and binding/no-clobber/symlink/
tamper, dual guard contention/order and marker CAS tested. This is
process-fault evidence, not a simulated or actual device power loss
qualification. No actual user repo mutation or performance claim.

## Explicit experimental completed ADD intent retirement

For an explicitly owner-private 0700 external intent directory, and only when
using a disposable repository with no GC/pruning or unknown maintenance:

    pebble-blood add <repo> <private-0700-intent-dir> --retire-completed-no-gc --file <path>
    pebble-blood resume-add <repo> <private-0700-intent-dir> --retire-completed-no-gc

Normal ADD remains exact full PBADD with no compaction. The opt-in command
stages first, then seals and compacts the exact same source under fresh guarded
identity, graph, and physical-byte checks. A nonzero retirement-after-staged
error means ADD acknowledged its stage but retirement was deferred/uncertain;
explicit resume revalidates actual observed state, never applies a compact
receipt as a new ADD or recaptures changed bytes. Existing compact-only resume
requires the opt-in flag and exact installed stage. Stale, superseded or
ambiguous recovery refuses and retains evidence; no directory sweep.

Compact receipts depend on the repository's advisory retention pins and
exact physically bound object store and external directory. Old Go v2 readers
can inspect committed history, but cannot enforce these pins against future GC.
Old native ADD does not understand PBCMADD. Preserve full independent backups
for migration; this mode does not authorize GC, default retirement, marker
changes, pin release, arbitrary repository deletion, or retired worktree archive
cleanup. Include receipt, pin, compact, pending swap and any restore archive
bytes in retained storage; count full synchronous stage+retirement in latency.
