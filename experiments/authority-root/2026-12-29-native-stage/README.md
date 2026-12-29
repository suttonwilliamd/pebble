# ATR01I-A/I-B — native authority stage planning and publication

Continues the isolated authority-root experiments after H. This archive
records **actual read-only stage planning** and **actual native bounded
durable stage publication from generation 0 to generation 1**. The
reference involved disposable internally generated synthetic fixtures,
not production or user repositories. It does not qualify ordinary
automatic/recursive add, generalized ignore semantics, multi-pack stage,
generation 2 commit, repeated stage/commit cycle, migration, production
format activation, or performance improvement against Git/Pebble.

## I-A — read-only explicit selection plan (29 actual cases)

Starts from the actual C committed 1 MiB binary + 64 source files +
tracked ignore history, projected to a private scratch neutral
generation-0 root. Authority and designated sibling working directory
are inode-bound synthetic namespaces, separately guarded in fixed order.
Select explicit ordinary file captures/deletions, validate source
regular-file paths and selected worktree bytes including mode/inode,
guard both namespaces, and independently pin/recheck previous physical
authority and graph. Independently derive canonical staged selection,
ignore evidence, effective tree, batch and at most one new raw pack and
index, next root and distinct stage receipt. The plan is stdout only;
never publishes a stage/pending/pack/root. Existing strict semantic
proof and fresh H-bounded cache contract preserved through isolated
adapters. Actual positive scenario includes edits, a new file, deletion
of tracked src/file002.py, tracked file despite an ignore match, unrelated
dirty file unchanged. Full native Go/reference selected ordinary add
and candidate v2 projection exact same canonical staged index/tree,
66 staged paths, all 132 historical file hashes, 467 typed and physical
records. Each actual separate v2 projection returned
`Verified 467 stored objects and all references`. Exact stage root
a0b5eb4c06a68ccc7244045beec417c4bd98e2127a7342bfd0e0c48984be596f;
receipt 5b995f0416ac7fea677ccc88e004c6392c6070b6cfcd0b86c156c71d98de99b1;
proposal 12,566 bytes and SHA
5e59ab38ce6ebc5b145a1b77f4d90bfe7fd5c5247bd0fdc676606ee1fc1e7350.

29/29 final native cases include positive, ignored untracked basename/
literal/directory, explicitly unsupported ignore syntax and nested/root
layer, regular-only and missing deletion refusals, selected content/
same-byte inode/mode change, ignore bytes/rebind, late selected data,
deletion reappearance, foreign pack, old-root/worktree/guard rebind and
both guard contentions. Race mutations remain exactly preserved. Read-only
plan operates on bounded explicit captures/deletions and a deliberately
restricted supported ignore subset (ordinary literal names,
bounded basename wildcard and directory prefixes as tested). Fail closed
unsupported syntax/layers, no complete Git/Go ignore matcher equivalence.
No external proposed stage used as an authority.

## I-B — actual native durable stage (88 actual cases)

Reuses qualified I-A planning and exact selection/ignore adapters under
the same private worktree then authority locks, but actual I-B stage
command constructs and publishes generation 1 itself. Canonical stage
receipt distinct from commit receipt, root catalog and prior committed
HEAD/refs unchanged as applicable; immutable stage-pending owns exact
old and next roots, selected/deletion evidence and deterministic batch/
pack/index/receipt. Full independent actual old/prospective/new graph and
physical proof, retained old bytes, anchored descriptor/name/identity
checks and exact selected worktree/ignore/deletion recaptures before
visibility. Pending persisted/synced before data, then pack/index/catalog
and one atomic authority root replacement plus directory fsync; independent
post-visible proof, checked release and ack. On old-authority pending
retry selected data must be same, refuses wrong selection or dirty change
rather than re-stage; on valid new-visible root retry reaffirms original
staged evidence even if working files later changed, without updating
staged contents. Failed/inert partial drafts are preserved, not cleaned.
Post-visible failure uncertain, not rollback/rewrite.

Actual reference stage root and receipt exactly match I-A above, same
Go/native candidate index/tree, all 132 historical files and full actual
fsck 467. Retained stage-pending **13,485 bytes**, not compacted or hidden.
Actual native physical pack bytes 1,198,105; exact preserved verified
reference and dirty-reaffirm behavior. 88/88 final case groups:
30 injected native fault seams, 30 **actual SIGKILL/reopen** at those
seams, five partial writes, 18 actual mutations, wrong selection/dirty
old retry, missing/corrupt post-ack pending and positive stage/dirty
reaffirm. Exact old or new root visibility, recover/reaffirm original
result, no false acknowledgement, no foreign mutation or silent deletion.
Physical power-loss testing and hostile arbitrary same-UID transient ABA/
manual rollback are not established. I-B initial ignore/guard qualification
uses the reused exact I-A API and prior test coverage, not a direct retest
of every initial ignore/guard gate at the I-B wrapper. I-B's own actual
mutation/guard-/worktree-rebind and fault paths are explicitly tested.
**Supplemental direct I-B wrapper qualification: 14/14 additional
actual refusals on the same exact publisher binary**, covering both held
guards, ignored untracked selection, unsupported ignore syntax and layered
rules, and corrupt old pending. Separate report/source under
I-B/supplement (originally run during I-C campaign), not retroactively
counted in the frozen 88. No I-C commit test included or claimed.

Scope remains bounded explicit regular selected captures/deletions,
limited ignore subset, single generated pack and bounded 32 MiB raw
authority envelope. No arbitrary add, staged-from-old-v2 migration,
generation-2 commit, production protected writer epoch or speed claim.
Stage-pending retained as an independent immutable intent, no compaction
or GC. The next required slice is an actual generation-1 staged root
consuming commit -> generation 2 with the stage receipt retained and
separate commit-pending, independent actual canonical selected staged
bytes and independent history, unaffected dirty later working content,
strict crash/retry behavior. That is not established here.

## Reproduction (Linux, synthetic scratch only)

Use Blood 0.0.26, Clang 19, Python 3. Exact final source closures with all
unchanged dependencies, source preimage/final manifests, proposed and final
patches, original receipts and full test output retained. Exact I-A
standalone native binary SHA
1210bf3debcf63ec351d91e9ae9be02140ce69a34adfe59f7f8792b71b01db78;
I-B f0544ebccbc068952b73616b9d9de9e57862dc53d7623a6c6e8c4f3d3d49089c.
No generated binary supplied. Rebuild using exact source and toolchain.
Do not overlay these experimental closures on a public source tree, or
run the harness against real user worktree. Original code locations in
four harness copies have been relocated only to explicit scratch
environment variables, original and published hashes recorded.
Portable commands below are a reproduction recipe, not a new run.

```sh
sha256sum -c SHA256SUMS
mkdir evidence && tar -xf evidence.tar.xz -C evidence
cd evidence && sha256sum -c CONTENTS.sha256
export E="$PWD"
mkdir "$E/bin"
(cd "$E/I-A/closure" && sha256sum -c ../actual/FINAL-SOURCE_SHA256SUMS &&
 blood check && blood build --release --offline pebble.atrstage.main -o "$E/bin/pebble-atrstage-plan")
(cd "$E/I-B/closure" && sha256sum -c ../actual/FINAL-SOURCE_SHA256SUMS &&
 blood check && blood build --release --offline pebble.atrstage.main -o "$E/bin/pebble-atrstage-publish")
```

Set ABC to extracted earlier A/B/C evidence. Regenerate C's exact synthetic
portable capture artifacts using its documented pinned native bridge,
seed 20261228, with `--persist-exact-bridge` and matching frozen prior
result. Set GO and BLOOD to absolute paths of the independently obtained
original pinned old Go and public native v2 launcher (sibling helpers
pinned by prior reports). The old Go SHA 8dad2c503dbc031c2a559fccf2ece840b376b8f8dba0570d23febf4b5c6ad899,
public launcher 6d6653ffcdd6e10c04714798b9ea74071f627e4c7c456d6a747e039d8d5f200b.
Exact C artifact SHA and deterministic generation instructions in ABC.
No override of guards to qualify against other versions.

```sh
export ATR_C_ARTIFACTS="$ABC/C/actual/artifacts"
export PYTHONPATH="$ABC/C:$ABC/C/actual/oracles"
export ATR_STAGE_RUN_ROOT="$E/stage-run"
mkdir -p "$ATR_STAGE_RUN_ROOT/work"
python3 "$E/I-A/check_plan.py" --native "$E/bin/pebble-atrstage-plan" \
 --go "$GO" --blood "$BLOOD" --out "$ATR_STAGE_RUN_ROOT/plan.json" --work "$ATR_STAGE_RUN_ROOT/work"
python3 "$E/I-B/check_publish.py" --native "$E/bin/pebble-atrstage-plan" \
 --publisher "$E/bin/pebble-atrstage-publish" --go "$GO" --blood "$BLOOD" \
 --out "$ATR_STAGE_RUN_ROOT/publish.json" --work "$ATR_STAGE_RUN_ROOT/work"
python3 "$E/I-B/supplement/check_stage_wrapper.py" --native "$E/bin/pebble-atrstage-plan" \
 --publisher "$E/bin/pebble-atrstage-publish" --go "$GO" --blood "$BLOOD" \
 --out "$ATR_STAGE_RUN_ROOT/wrapper.json" --work "$ATR_STAGE_RUN_ROOT/work"
```

## Archive integrity

Both original frozen archives verified against every exact source/evidence
member, final 37 and 39-source native closures verified against exact
source SHA-256 lists, raw final qualification/smoke JSON byte-exact.
Prior compiler/harness setup attempts preserved as historical evidence.
All original archive and member hashes, published hashes, and explicit path
relocation indicators in result.json. The original preimage/adaptor
manifests and diagnostic logs use harmless path placeholders where needed;
native source and all raw result receipts remain unchanged. Original
manifest digests attested, `CONTENTS.sha256` authoritative for distributed
copies. No binary, actual source fixture repositories, seeds or raw
capture streams, or private executor paths included. No timings or
production/branch change performed for this archive.
