# ATR01A/B/C — atomic authority root research

This is the isolated research track for replacing the current multi-file
transaction authority with an explicit, immutable successor receipt and a
single durable root publication. A root promise must never replace fresh
physical and semantic proof unless protected writer authority has independently
been established. These experiments have **not** activated a repository format,
changed the public CLI, installed a protected writer, migrated a real repository,
or benchmarked performance against Git or Pebble.

The frozen base is `acde3b8c`, Blood source tree
`9c59242c1057a5d2325177f4eb9ac9e34c0f11ac`. The source experiments
are independent standalone helpers in reduced closures, not changes to the
production branch. Reproducible exact native source closures (including unchanged
dependencies and minimal workspace) and original add-only patches are bundled
as source, not binaries. See `result.json` for SHA-256 of every original and
packaged member, including the original qualification archives, scope, and
original-to-sanitized mappings.

## What actually ran

**A — canonical root and transition receipt codec.** Actual native Blood
check/release and independent wire oracle: 4 accepted/29 refused, three receipt
flips; additional 25 boundary/receipt cases (7 accepted, 18 refused).
Actual frozen old Go accepted its positive v2 fixture and then refused all
17 commands after only the disposable marker changed, leaving the checked
namespace and bytes unchanged. A separate Python fsync/rename scratch study
ran 14 injected exception seams, seven mutation refusals and 15 actual child
SIGKILL recovery seams (11 old retry, four new reaffirm). The latter is not a
native publisher. The pure codec validates structural commitments, not proof
that arbitrary graph/physical objects exist. Legacy refusal applies only to
the tested frozen Go executable, not every implementation.

**B — native bounded scratch publisher.** Actual standalone native release
76/76 final cases. It independently verifies canonical raw PBPACK/PBINDX,
typed addresses, tree/commit closure, exact old/new root and receipt and
canonical catalog. A single fixed synthetic ordinary unborn commit (empty
tree, two typed objects/two packs, 585 actual pack+index bytes) is published
through a private guard, durable pending receipt, exact pack and index,
atomic catalog and root replacement, checked release and acknowledgement.
Native test process interruption (25 injected hook faults, 26 SIGKILL/reopen)
and 14 mutation refusals, five inert partial drafts, contention, wrong receipt,
post-ack old-pack corruption and conflicting successor prove the bounded
retry behavior. Before-visible failure can leave exact non-authoritative
evidence; after-visible errors return uncertain, not definite failure.
Exact new replay reaffirms bytes/identity and syncs before acknowledging.
No generic graph authority, real v2/V3 migration, arbitrary hostile same-UID
rollback or physical power-loss guarantee.

**C — actual read-only nontrivial packed history bridge.** Two independent
actual native add/commit fixture campaigns, with seed 20261228 (CPython
`random.Random(SEED).randbytes(1 << 20)`), 1 MiB binary + 64 source files +
tracked ignore. Capture pays two complete bounded raw snapshots, full
strict native semantic/physical fsck under the existing guards, exact
pack/index/catalog/ref/index metadata byte/identity/namespace pins, and
root/receipt validation. Staged 456 records/3 packs (1,165,260 raw pack
bytes), committed 457 records/4 packs (1,165,549 bytes); independent staged
66 historical + 66 staged hashes, final 132 historical + 66 worktree
hashes, source and separate v2 projection native/frozen Go fsck. Exact
original physical promises retained; one new canonical typed commit.
12 negative/nonmutation and eight noncooperating seam race groups per
campaign, including valid but unsupported mixed/compressed stores and
active recovery state. Explicit disposable marker, packed-only,
32 MiB aggregate, no loose/unknown metadata, no consumed index or active
journal. It captures selected version-control state, not arbitrary user
worktree, config/archives or a live future authority. `capture-next`
validates a proposed transition on actual captured bytes. **No native v3
root publication in C.** Separate generated snapshots and v2 projections
are evidence only, never authority. It does not bypass strict fsck or
prove speed.

A/B/C tests are synthetic or isolated disposable file histories, not a
security audit, physical power-failure test, production adoption decision,
or throughput claim. They are evidence for the *next* actual publisher
step: bind an independent full old and prospective nontrivial graph, all
actual raw ranges and metadata to exact old/new PBROOT values and a pending
receipt under a private writer guard, then qualify atomic root publishing
and retry without legacy projections. Protected writer epochs, historical
retention/reclaim, incompatible reader exclusion beyond tested executables,
and constant-time/incremental verification are separate work not shown here.

## Reproduce (Linux, isolated source only)

Use Blood 0.0.26 and Clang 19, Python 3; do not run on a real worktree or
overlay these sources onto a public Pebble repository. Extract archive to
a new private experiment directory and verify its contents. Outer
`SHA256SUMS` covers the package files; `CONTENTS.sha256` covers all
archive payload files. Every source closure has an original
`FINAL-SOURCE_SHA256SUMS` and can be built offline independently.

```sh
sha256sum -c SHA256SUMS
mkdir evidence && tar -xf evidence.tar.xz -C evidence
cd evidence && sha256sum -c CONTENTS.sha256
export E="$PWD"
mkdir "$E/bin"
(cd "$E/A/closure" && sha256sum -c ../actual/FINAL-SOURCE_SHA256SUMS &&
 blood check && blood build --release --offline pebble.authorityroot.main -o "$E/bin/pebble-authorityroot")
(cd "$E/B/closure" && sha256sum -c ../FINAL-SOURCE_SHA256SUMS &&
 blood check && blood build --release --offline pebble.atrscratch.main -o "$E/bin/pebble-atrscratch")
(cd "$E/C/closure" && sha256sum -c ../actual/FINAL-SOURCE_SHA256SUMS &&
 blood check && blood build --release --offline pebble.atrcapture.main -o "$E/bin/pebble-atrcapture")
python3 "$E/A/oracle.py" --native "$E/bin/pebble-authorityroot"
PYTHONPATH="$E/A" python3 "$E/A/actual/native_extra.py" --native "$E/bin/pebble-authorityroot"
python3 "$E/A/scratch_publish.py"
PYTHONPATH="$E/A" python3 "$E/A/actual/scratch_sigkill.py"
PYTHONPATH="$E/A" python3 "$E/B/check_native.py" --native "$E/bin/pebble-atrscratch"
```

Set `GO` to the exact frozen Go executable SHA
`8dad2c503dbc031c2a559fccf2ece840b376b8f8dba0570d23febf4b5c6ad899`
and `BLOOD` to the exact public native launcher
`6d6653ffcdd6e10c04714798b9ea74071f627e4c7c456d6a747e039d8d5f200b`,
with sibling add
`004616cc93b8ae2645a2d06145bf21b869f17894429666824850b3a37a0b610e`
and commit
`6f5b62858dec18c8121216bc7dd15f088f47e8b9dcdc2c1a1f2533c8372aad68`.
These existing exact historical executables are external prerequisites, not
included; the pinned hashes are deliberate refusals, not optional overrides.
Set variables to absolute paths of independently obtained versions. The
standalone A/B/C build binary hashes are in their qualification documents;
reproduction requires matching source/toolchain, and platform/linking may
change binary bytes.

```sh
python3 "$E/A/actual/legacy_gate.py" --go "$GO" --approved-native-gate
PYTHONPATH="$E/C/actual/oracles" python3 "$E/C/bridge.py" --blood "$BLOOD" --go "$GO" \
 --capture "$E/bin/pebble-atrcapture" --approved-native-bridge
```

The bridge generates every fixture internally and performs strict refusal
and mutation tests; it accepts executable paths only. Normally it does not
retain bulky streams. To regenerate exact stream artifacts, run again with
`--persist-exact-bridge` after checking the frozen first result
`C/actual/bridge-first.json`; the harness demands exact earlier capture,
transition and seed identities before creating a new private
`C/actual/artifacts`. The original generated artifact bytes totaled
3,499,840 and all seven SHA-256 preimages were verified before packaging;
the exact original artifact manifest is included, not the streams or repos.

## Evidence integrity

Both source and harnesses remain byte-exact. All 96 original archive
members have individually checked source SHA-256, plus the three complete
native source closures. A handful of *diagnostic text* logs and old Go
negative-case JSON contain executor-local path strings; these alone have
placeholders substituted. `result.json` records original and published
SHA-256 and redaction indicators per entry; original
`EVIDENCE_SHA256SUMS` inside each frozen archive is retained verbatim
as historical evidence, not a checksum list for redacted copies.
The authoritative published-member digest list is `CONTENTS.sha256`.
No native executable, actual repository, raw seed or large capture stream
is included. Prior failed harness setup logs and initial B source/receipts
remain for audit; the final tests and exact final source manifests resolve
them, rather than silently omitting those attempts.
