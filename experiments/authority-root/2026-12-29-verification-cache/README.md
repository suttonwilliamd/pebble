# ATR01G/H — repeated physical comparison vs fresh semantic cache

Continuation of isolated authority-only native commit experiment ATR01F.
These are separate alternatives on exact F source, not cumulative patches.
**G rejected as speed candidate. H qualified as a scratch-only architecture
improvement. Neither is a production format, public CLI/default change,
migration, protected writer authority, or measured advantage over Git.**

## Actual architecture and qualification

G replaces whole immutable old pack/index byte allocations with bounded
1 MiB reusable exact comparison. Every expected byte, length, original
identity/stamp, name/namespace and guard still checked. Final exact
new/nonold reads, 33 namespace scans, four reaffirm reads, three
independent full semantic graphs, publication, sync, rename and
acknowledgement remain. Native release and F95 regression cases passed,
98 F/G boundary/fault/refusal parity rows on actual >1 MiB packs.
The first ptrace attempt did not produce qualified evidence
(`paired-default-diagnostic1` is explicitly unverified), and the subsequent
instrumented libc diagnostic passed. It observed 1,143,359,641 bytes and
88,074 opens identically for F and G; preads 200,619 → 200,323;
71 fsync, zero fdatasync and five renameat2 identical. Allocator requests
were lower, but uninstrumented median paired G/F 1.01248, mixed (1.09535,
1.01248, 0.90597), not material wall latency. **Reject G**, despite
lower allocation requests and slightly lower peak RSS. Diagnostic is not
a kernel trace, a heap residency measure or the latency measurement.

H instead enables already existing bounded exact typed-chunk semantic cache
inside a separately named scratch-only fresh authority checkpoint in F.
Strict generic entry remains uncached; no stored cache from a caller,
no cross-operation or cross-root semantic proof reuse. Every one of three
independent actual old/prospective/post-visible graph verifications fresh.
Every selected pack/index/raw digest and every physical record, duplicate,
orphan, actual namespace and descriptor/name/identity pin, canonical root/
receipt, effective tree/stage/parent, tag and full graph depth semantics
still verified. Cache admits only previously fully loaded typed chunk
bytes, matching physical duplicates and genuine loose absence; every
occurrence manifest digest and virtual charge remains, including loose
probe overhead, with strict original fallback where limits require.
No timestamp/hash shortcut, new trust or reduced durability.

Native H F95 regression and 98 F/H actual >1 MiB boundary/fault/refusal
rows passed, plus six semantic cases (valid exact later physical duplicate;
checksum-valid malformed duplicate; off-path valid physical but wrong
semantic digest, tested F and H). Cache cap 4,096 chunk objects / 32 MiB;
actual H diagnostic saturates 4,096 with 16,721,691 admitted bytes **each**
checkpoint. The 32 MiB byte limit is conservatively unreachable within
this bounded authority raw fixture contract (packing overhead/metadata
positive). Default corpus has more than 4,096 distinct chunks; saturation
is actual, fallback remains exact. Fault, SIGKILL/reaffirm, post-proof
rebind and malformed boundary cases unchanged. No wholesale history
proof skipping, no persistent cache/authority, no physical power-loss proof.

## Measured diagnostic (separate instrumented process)

Both F and H actual full commit/recovery contract; same names, exact old
and new raw content, 396 historical checks and independent full Go/native
fsck 4304 objects. Dynamic libc instrumented actual observed totals:

| Metric | F | H |
| --- | ---: | ---: |
| Returned read bytes | 1,143,359,641 | 839,590,129 |
| opens | 88,074 | 15,654 |
| preads | 200,619 | 55,779 |
| fsync | 71 | 71 |
| fdatasync | 0 | 0 |
| renameat2 | 5 | 5 |

Virtual accounting identical, independently at each checkpoint (not just sum):

| Full root proof | Records | Virtual graph charge F=H | Effective total charge F=H | H resident cached chunks |
| --- | ---: | ---: | ---: | ---: |
| Old | 4303 | 118,363,817 | 118,367,267 | 4096 |
| Prospective | 4304 | 118,364,012 | 118,367,462 | 4096 |
| Post-visible | 4304 | 118,364,012 | 118,367,462 | 4096 |

F has no chunk cache admissions. Same virtual charge arithmetic and graph
traversal with fewer repeated physical reads. The raw diagnostic report
includes per-name old/new reads/opens and exact flush parity. Instrumented
F/H builds are **not** the release latency executables; source patches,
all diagnostic and release source manifests, C interposer source and raw
reports are included. Allocation/proxy evidence only; no extrapolation
to resident usage or a claim of constant time.

## Actual uninstrumented same-operation timings

Actual public v2 ordinary repeat commit vs F/H authority-only scratch
native commit, default and opt-in large chunk policies, on identical
staged synthetic 16 MiB asset + 64 source + tracked ignore. Preparation/
reference/verification outside timer; actual helper construction, full
graph, durability and acknowledgement inside. Six prior revisions
including current ordinary sixth actual commit, selected localized
4,096-byte binary plus text line edit. Frozen prior seed 20261228,
pair order seed 20261229 and balanced triplet order seed 202612291.

| Campaign | Matched paired median ratio | Lower elapsed | Wins |
| --- | ---: | ---: | ---: |
| G/F default (6 actual timed calls) | 1.012480 | −1.25% | 1/3 |
| H/F default (6 actual timed calls) | 0.602683 | 39.73% | 3/3 |
| H/public v2 default direct (9 actual timed calls) | 0.635168 | 36.48% | 3/3 |
| H/public v2 large direct (9 actual timed calls) | 0.488937 | 51.11% | 2/3 |

H direct default pair ratios 0.633349, 0.635168, 0.755203. Large direct
0.403584, 0.488937, **1.126905**: materially slower in third block against
both v2 and F, not universal speed. Median displayed is the median of
within-block ratios rather than dividing independently calculated wall
medians. Raw all 30 timed calls and all verdicts retained byte-exact. All
actual timed histories pass all 396 independent chronological file
content checks each, exact root receipt and separate strict full frozen
Go/native fsck (4304 objects default; 445 large). The large policy is
explicit opt-in, not the default. These measurements are scoped to this
one synthetic local workload, no Git comparison, no all-workflow claim.

## Reproduce in isolated scratch (Linux)

Use Blood 0.0.26 and Clang 19 and Python 3. Independent A/B/C and D/E/F
evidence packages supply the exact C capture generator and fixture
oracles, exact prior F source and executable prerequisite pins, pinned
historical five-revision fixture/seed. None of the actual binaries, source
repositories or raw generated fixture/capture streams are distributed.
This portable recipe is provided for reproduction, not a new test run.
Do not overlay on a production checkout or real repository.

```sh
sha256sum -c SHA256SUMS
mkdir evidence && tar -xf evidence.tar.xz -C evidence
cd evidence && sha256sum -c CONTENTS.sha256
export E="$PWD"
mkdir "$E/bin"
(cd "$E/G/closure" && sha256sum -c ../actual/FINAL-SOURCE_SHA256SUMS &&
 blood check && blood build --release --offline pebble.atrdirect.main -o "$E/bin/pebble-atrG")
(cd "$E/H/closure" && sha256sum -c ../actual/INITIAL-SOURCE_SHA256SUMS &&
 blood check && blood build --release --offline pebble.atrdirect.main -o "$E/bin/pebble-atrH")
(cd "$E/H/diagnostic-F-closure" && sha256sum -c ../actual/DIAG-F_SOURCE_SHA256SUMS &&
 blood check && blood build --release --offline pebble.atrdirect.main -o "$E/bin/diag-F")
(cd "$E/H/diagnostic-H-closure" && sha256sum -c ../actual/DIAG-H_SOURCE_SHA256SUMS &&
 blood check && blood build --release --offline pebble.atrdirect.main -o "$E/bin/diag-H")
```

In fresh scratch directory, set ABC and DEF to extracted earlier A/B/C and
D/E/F archives. The D/E/F F-specific source and fixture oracle are the
baseline, not G. Set `GO`, `BLOOD`, `CAPTURE`, `F_NATIVE` absolute paths to
exact frozen Go, v2 public launcher (siblings pinned in reports), C helper
and F helper; see each report full binary SHA and exact source manifests.
Regenerate C portable artifacts from prior documented native bridge
with its `--persist-exact-bridge` guard and exact earlier report.

```sh
export ATR_C_ARTIFACTS="$ABC/C/actual/artifacts"
export PYTHONPATH="$DEF/F:$ABC/C:$ABC/C/actual/oracles"
python3 "$DEF/F/check_native.py" --native "$E/bin/pebble-atrG" --go "$GO" --blood "$BLOOD" --capture "$CAPTURE" --approved-native-scratch
python3 "$DEF/F/check_native.py" --native "$E/bin/pebble-atrH" --go "$GO" --blood "$BLOOD" --capture "$CAPTURE" --approved-native-scratch
export ATR_RUN_ROOT="$E/G-run"
mkdir -p "$ATR_RUN_ROOT/actual/bin" "$ATR_RUN_ROOT/work"
python3 "$E/G/check_stream_boundaries.py" --baseline "$F_NATIVE" --candidate "$E/bin/pebble-atrG" --out "$ATR_RUN_ROOT/actual/boundaries.json" --work "$ATR_RUN_ROOT/work"
export ATR_RUN_ROOT="$E/H-run"
mkdir -p "$ATR_RUN_ROOT/actual/bin" "$ATR_RUN_ROOT/work"
python3 "$E/H/check_boundaries.py" --baseline "$F_NATIVE" --candidate "$E/bin/pebble-atrH" --out "$ATR_RUN_ROOT/actual/boundaries.json" --work "$ATR_RUN_ROOT/work"
python3 "$E/H/check_semantic_cache.py" --baseline "$F_NATIVE" --candidate "$E/bin/pebble-atrH" --out "$ATR_RUN_ROOT/actual/semantic.json" --work "$ATR_RUN_ROOT/work"
```

For timings set `ATR_HIST` to the earlier qualified 16 MiB fixture parent
(containing generated `seed.bin`, `blood-default-1/repo`,
`blood-large-1/repo`). The earlier D/E/F archive documents exact
historical default fixture recipe and complete earlier bundle pins; for
large predecessor use the same seed, native five-ordinary-commit procedure
and exact earlier large bundle, preserve exact physical/history
‘source_history’ audit from the included H large preflight report rather
than changing chunk policy. No actual fixture included. Set
`ATR_BUNDLE_ROOT` to current pinned v2 default/large release bundle parent
(`bundle`, `large-bundle`), `ATR_GO`, `ATR_CAPTURE` to pinned Go/C helpers,
`ATR_F_RUN_ROOT` to isolated path containing F exact helper as
`actual/bin/pebble-atrdirect`. Ensure the exact F preflight reports generated
or recovered from prior archive are used (default from D/E/F and exact
large included under H's `atr01f-preflight-large-report.json`). Do not
weaken any preflight pin, root or reference transition check. Use
exclusive idle machine, 350 MiB free scratch floor.

```sh
export ATR_GO="$GO" ATR_CAPTURE="$CAPTURE"
export ATR_F_RUN_ROOT="$E/F-run"
mkdir -p "$ATR_F_RUN_ROOT/actual/bin"
cp "$F_NATIVE" "$ATR_F_RUN_ROOT/actual/bin/pebble-atrdirect"
export ATR_RUN_ROOT="$E/G-run"
cp "$E/bin/pebble-atrG" "$ATR_RUN_ROOT/actual/bin/pebble-atrdirect"
cc -O2 -shared -fPIC "$E/G/io_probe.c" -ldl -o "$ATR_RUN_ROOT/actual/bin/io_probe.so"
cc -O2 -shared -fPIC "$E/G/allocation_probe.c" -ldl -o "$ATR_RUN_ROOT/actual/bin/allocation_probe.so"
python3 "$E/G/paired_stream.py" --chunk default --label diagnostic --diagnostic --preflight-report "$DEF/F/actual/paired-default-first/report.json"
python3 "$E/G/paired_stream.py" --chunk default --label timing --approved-timing --pairs 3 --preflight-report "$DEF/F/actual/paired-default-first/report.json"
export ATR_RUN_ROOT="$E/H-run"
cp "$E/bin/pebble-atrH" "$ATR_RUN_ROOT/actual/bin/pebble-atrdirect"
cp "$E/bin/diag-F" "$E/bin/diag-H" "$ATR_RUN_ROOT/actual/bin/"
cc -O2 -shared -fPIC "$E/H/io_probe.c" -ldl -o "$ATR_RUN_ROOT/actual/bin/io_probe.so"
cc -O2 -shared -fPIC "$E/H/allocation_probe.c" -ldl -o "$ATR_RUN_ROOT/actual/bin/allocation_probe.so"
python3 "$E/H/paired_cache.py" --chunk default --label diagnostic --diagnostic --preflight-report "$DEF/F/actual/paired-default-first/report.json"
python3 "$E/H/paired_cache.py" --chunk default --label timing --approved-timing --pairs 3 --preflight-report "$DEF/F/actual/paired-default-first/report.json"
python3 "$E/H/triplet_authority.py" --chunk default --label blocked3 --approved-timing --pairs 3 --preflight-report "$DEF/F/actual/paired-default-first/report.json"
python3 "$E/H/triplet_authority.py" --chunk large --label blocked3 --approved-timing --pairs 3 --preflight-report "$E/H/atr01f-preflight-large-report.json"
```

## Evidence integrity

All six original frozen archives checked against exact original member
files, exact release and two H diagnostic source closure manifests verified.
All raw JSON correctness/diagnostic/timed reports are byte-exact. Original
and published SHA in `result.json` per member. Harness absolute executor
paths relocated only to explicit scratch environment variables; historical
absolute-path source manifests and diagnostic logs have path placeholders.
The original archive SHA and original text SHA are recorded, not silently
claimed byte-exact for relocated versions. Archive `CONTENTS.sha256`
is authoritative for distributed copies; original historical source and
qualification manifest entries are retained for provenance. No binary
artifact, real/generated repo, actual seed/pack/capture stream or private
executor paths included. Scope limitations continue to apply.
