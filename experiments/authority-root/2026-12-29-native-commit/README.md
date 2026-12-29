# ATR01D/E/F — actual native authority-only commit research

Continuation of ATR01A/B/C. The experiment replaces fragmented transaction
authority with one canonical root publication and immutable successor receipt,
while retaining strict actual physical and semantic proof. This is an
isolated synthetic authority format, **not a production format migration,
a public default, a measured improvement against Git, or an adopted speed
optimization**.

## Qualified native milestones

| Slice | Actual operation | Native final qualification |
| --- | --- | ---: |
| D | Constructed staged and committed capture inputs; actual private native scratch publication/retry | 85/85 |
| E | Actual staged capture plus explicit identity; native constructs successor, wire/pack/index/catalog/receipt | 92/92 |
| F | Authority-only actual staged root and explicit identity; native constructs and publishes successor, owns durable predecessor/retry evidence; no external PBCAP operation input | 95/95 |

D independently verifies actual selected raw pack/index/catalog promises,
typed graph, all stored typed IDs and semantic depth/tag/portability, physical
duplicates/orphans, effective tree and stage/parent. Known pending receipt
is durable before physical data/catalog; actual old/prospective/new full
proofs bracketed with exact descriptor/name/identity/namespace and duplicate
checks; root atomic replacement and parent fsync followed by checked
readback, guard release and acknowledgement. Before-visible refusal may
leave exact resumable evidence; new-visible uncertainty is not a definite
failure or a rollback. D's precomputed successor is an input, so it is
not an ordinary commit timing candidate.

E independently constructs the ordinary v2 commit using actual staged
tree, parent, identity, canonical typed wire, raw one-object pack/index,
derived catalog, updated roots, neutral index, receipt and generation. No
precomputed committed capture is an operation input. Separate actual
C oracle final bytes match exactly; another actual alternate third-revision
localized binary/text edit also matches independently. Staged PBCAP still
an external input, so not full authority-only operation.

F removes that external predecessor input. It reads actual staged root
and physical graph under existing private synthetic guard, and creates its
own immutable pending evidence for exact identity and retry. Actual full
old/prospective/new graph proof remains; committed v2 captures in the
harness are independent test oracles, **not** F operation arguments.
Tests include real hook faults/SIGKILL, partial drafts, guard contention,
identity and stale-root refusal, checksum-valid forged inventory/invalid
orphan dependency, duplicate already-stored typed commit refusal, post-ack
corruption and missing pending, and alternate real edit. No real user repos,
legacy projection authority, new format activation, automatic pruning, GC,
universal reader exclusion, hostile same-UID transient ABA/manual rollback,
or physical power-loss guarantee.

The full D/E/F native source closures (including exact inherited modules),
original add-only patches, final source SHA manifests (F's frozen initial
manifest matches actual final files), toolchain pins, detailed logs and
reports are archived. D's one literal-ownership compiler correction is in
the final patch. D full report includes 28 faults, 29 actual SIGKILL,
16 mutations, and 15,312 historical/staged file-content checks across
independent projection graph audits. E full report includes 29 faults,
30 SIGKILL and 16,368 checks including the alternate native revision.
F qualified exact 95 cases, as enumerated in its immutable qualification
receipt. Separate v2 projections for old Go/native verification are
oracles only, not authorizing data.

## Matched default 16 MiB sixth ordinary commit

First true scoped same-operation comparison using actual public v2 native
ordinary repeat commit vs F native authority-only scratch commit, on
identical staged synthetic default ROCK 16 MiB binary history, 64 source
files, one tracked ignore (66 files). Five prior ordinary revisions prepared
from seed 20261228; sixth stage is an actual native add after a localized
4096-byte and source line edit. Setup, independent reference capture,
scratch fixture creation and verification outside both timers; actual
constructed commit execution, durable intent/pending and full graph proof,
ordinary acknowledgements included. Both contracts keep strict actual
physical/semantic verification and durability. No Git comparison.

| Variant | Median wall seconds | Median user CPU seconds | Median system CPU seconds |
| --- | ---: | ---: | ---: |
| Public v2 | 2.727735 | 1.925148 | 0.670923 |
| Authority F | 2.598026 | 1.490756 | 1.246831 |

Three deterministically shuffled serial pairs (order seed 20261229),
six actual timed calls. F/v2 paired ratios 1.094455, 0.952448, 1.060620:
**median paired ratio 1.06062 (F 6.06% slower), mixed, no material advantage
and no speed adoption**. The separately computed medians are not the
paired result; do not present their apparent improvement as a win.
Every one of the six histories passed all 396 independent historical file
hash checks and matched full frozen Go/native fsck of **4304 stored objects
and all references**. Actual F independently exact same root and receipt as
public v2 reference. Old 4303 objects/12 packs, new 4304/13 packs. Preflight,
all raw trials and verdict are exact frozen JSON in this package; no generated
history/seed/pack streams or executables included. The evidence is a
research result, not production deployment.

## Reproduce, Linux isolated temporary experiment only

Use Blood 0.0.26, Clang 19 and Python 3 on Linux. Extract and verify archives
in fresh private directories; the earlier ATR01A/B/C evidence package
supplies the exact C fixture generator, Python oracle and C source.
No path argument is a user repository. Source/output never overlaid onto
production repository code. Some harness constants that originally referred
to a private executor have been *path-relocated only* to explicit environment
variables, with original and archived SHA-256 in `result.json`.
Reproduction commands below are a portable recipe, not a new executed test.
All original benchmark/result JSON and native source files remain byte-exact.

```sh
sha256sum -c SHA256SUMS
mkdir evidence && tar -xf evidence.tar.xz -C evidence
cd evidence && sha256sum -c CONTENTS.sha256
export E="$PWD"
mkdir "$E/bin"
(cd "$E/D/closure" && sha256sum -c ../actual/FINAL-SOURCE_SHA256SUMS &&
 blood check && blood build --release --offline pebble.atrreal.main -o "$E/bin/pebble-atrreal")
(cd "$E/E/closure" && sha256sum -c ../actual/FINAL-SOURCE_SHA256SUMS &&
 blood check && blood build --release --offline pebble.atrconstruct.main -o "$E/bin/pebble-atrconstruct")
(cd "$E/F/closure" && sha256sum -c ../actual/INITIAL-SOURCE_SHA256SUMS &&
 blood check && blood build --release --offline pebble.atrdirect.main -o "$E/bin/pebble-atrdirect")
```

Set `ABC` to the extracted earlier A/B/C evidence root and regenerate
C's portable artifacts with its documented exact pinned native bridge
(`--persist-exact-bridge`). Set `GO`, `BLOOD`, and `CAPTURE` to absolute
paths of the pinned old Go, public native v2 launcher and standalone C
helper from that qualification. Required public v2 launcher SHA
6d6653ff…, paired add004616cc…, commit6f5b6285…, Go8dad2c50…,
C5c3fbe3a…, F e8175ba7…; full SHA-256 values are in the exact frozen reports
and enforced by the harness as originally implemented. The native and prior
public executable prerequisites are independently acquired/built; none
are included. Do not remove pin guards to run against another build.

```sh
export ATR_C_ARTIFACTS="$ABC/C/actual/artifacts"
export PYTHONPATH="$ABC/C:$ABC/C/actual/oracles"
python3 "$E/D/check_native.py" --native "$E/bin/pebble-atrreal" --go "$GO" --blood "$BLOOD" --approved-native-scratch
python3 "$E/E/check_native.py" --native "$E/bin/pebble-atrconstruct" --go "$GO" --blood "$BLOOD" --capture "$CAPTURE" --approved-native-scratch
python3 "$E/F/check_native.py" --native "$E/bin/pebble-atrdirect" --go "$GO" --blood "$BLOOD" --capture "$CAPTURE" --approved-native-scratch
```

The prior default source fixture originally came from the earlier exact
commit/restore measurement. Its exact prior launcher and all 11 helper
pins and dataset are recorded in `F/prior-source-fixture-provenance.json`,
with original source report hash. To recreate only the needed five-revision
predecessor, this package includes the new portable *unexecuted here*
`F/recreate-predecessor.py` recipe with exact historical bundle checks
and independent complete typed/physical/history audit equality against
original report. Set `OLD_BUNDLE` to that earlier exact 11-helper directory.
If the recreated fixture differs, stop and use the exact predecessor
fixture from the earlier qualified campaign rather than weakening checks.
The same seed and historical file generator are used; no raw earlier
fixture needed to distribute. Reproduce current native matched experiment
only with the original current default bundle and qualified predecessor.

```sh
python3 "$E/F/recreate-predecessor.py" --historical-bundle "$OLD_BUNDLE" --out "$E/previous"
export ATR_HIST="$E/previous" ATR_F_RUN_ROOT="$E/F-run"
export ATR_BUNDLE_ROOT="$CURRENT_BUNDLE_ROOT" ATR_GO="$GO" ATR_CAPTURE="$CAPTURE"
# CURRENT_BUNDLE_ROOT contains bundle/pebble-blood and pinned sibling helpers.
mkdir -p "$ATR_F_RUN_ROOT/actual/bin"
cp "$E/bin/pebble-atrdirect" "$ATR_F_RUN_ROOT/actual/bin/"
python3 "$E/F/paired_authority.py" --chunk default --label preflight --prepare-only
# Compare the generated preflight's exact staged capture/root and reference
# transition to F/actual/paired-default-first/report.json before timing.
python3 "$E/F/paired_authority.py" --chunk default --label paired3 --approved-timing --pairs 3 \
 --preflight-report "$ATR_F_RUN_ROOT/actual/paired-default-preflight/report.json"
```

Exclusive idle machine timing, sufficient scratch headroom (350 MiB free
floor), no other builds. The portable benchmark changes only directory
locations (including querying free space on that scratch volume). The
earlier frozen script's pins, deterministic orders, actual operation,
elapsed timer, and exact independent verification are intact. The benchmark
experiment shows the current full graph cost dominates; a protected,
proof-carrying incremental authority may someday change the cost model,
but cannot infer correctness from a root hash alone. Future actual
authority-only add/staging, protected writer epochs, independently
qualified fast proof admission, crash/retention/reader refusal and wider
corpus remain separate tasks. No claim of speed, format activation or
production readiness.

## Archive integrity

Original exact frozen archives, full actual source manifests and all
possible source/receipt bytes verified before packaging. Original archive
SHA values and original vs published member hashes in `result.json`.
Original `EVIDENCE_SHA256SUMS` / `F-EVIDENCE_SHA256SUMS` preserved as
historical manifests; `CONTENTS.sha256` is authoritative for packaged
copies. Only workspace-specific path literals in harnesses and output
logs relocated. Unrelated executor cache-cleanup inventory omitted, exact
original SHA and bytes recorded. One added portable predecessor recipe
has no prior executed-source SHA and is explicitly unexecuted. No binaries,
actual generated repositories, seeds or raw capture streams, or private
executor paths are included.
