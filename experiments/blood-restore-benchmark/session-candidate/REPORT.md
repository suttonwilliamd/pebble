# Verified materialization session: native Blood restore candidate

Isolated candidate from integrated Blood prototype
`a77344fad3bc69a00ab3636d99464f8b1ee17bb4`. No changes to the previously
measured native binaries, public launcher, transaction guard semantics,
publication order, journal wire, user data, or original Go source.
The only production changes are in `materialization-session.patch`:
format/store.blood, nested-restore/main.blood, single-restore/main.blood.
The additional `test-only-cli.patch` is only a direct qualification seam
and must not be treated as production source.

## Paired public CLI results

Same deterministic 1 MiB asset + 64 sources + ignore config, five native
Blood commits as the independently Go-qualified baseline in sibling
`run-1m/report.json`. Three randomized serialized paired trials, each
variant restores on a new independent copy of exactly the same verified
synthetic history. Identical matching public launcher/bundle;
only native nested-restore helper replaced for the candidate.
One-byte dirty edit before each timed ordinary restore; process startup
and all actual durability barriers included; fixture cloning and
correctness checks excluded. No cache eviction, no CPU pinning. Linux
x86_64, Blood 0.0.26/Clang 19.

| Native nested restore | Samples (seconds) | Median | Range |
|---|---|---:|---|
| Frozen | 1.008543516, 0.993472795, 1.133831129 | 1.008544 s | .993473–1.133831 s |
| Materialization session | 0.353042527, 0.361533704, 0.363749214 | 0.361534 s | .353043–.363749 s |

**2.79× faster median, 64.2% less elapsed time** on these same-session
paired trials. All six restored exact original SHA-256 and had byte-
identical logical marker/refs/index/HEAD and immutable stores to their
independently fully verified input histories. Every candidate passes
actual original Go fsck (500 stored objects and all references). These
are measured medians, not universal guarantees. Previous separate full
four-way restore benchmark is not a same-session language comparison;
the optimized Go 0.269149s median there was still below this candidate's
.361534s.

## Diagnostic evidence

Separate LD_PRELOAD libc count profile; observed wrapper events, not
all kernel syscalls/device reads. No instrumented wall times used in
the published speedup. Diagnostic restore bytes exact for both variants.

| Metric | Frozen | Candidate |
|---|---:|---:|
| bytes observed reading pack via pread | 797,947,678 | 153,342,886 |
| pack-data pread calls | 595,774 | 91,894 |
| pack-catalog opens | 523 | 29 |
| pack-data opens | 36,387 | 31,447 |
| absent loose object probes | 31,157 | 31,157 |
| directory fsync | 14 | 14 |
| all fsync calls | 20 | 20 |

Independent full physical pack scans at each object load in target
materialization were the primary redundant I/O. Within **one** ordered
manifest materialization, reuse the anchored physically verified pack
list to find objects instead of rescanning every pack on each chunk.
Before returning, re-open root/meta/objects and verify directory name
bindings, marker capabilities, full fresh pack/derived-index/catalog
namespace/checksums and pack names/stamps. Each actual loaded object
still freshly verifies every packed representation, exact reopened fd
stamp/header/range/decoded content/address, and loose duplicate in
the same load path, and reconstructs exact ordered chunk lengths and
manifest raw SHA-256. Existing bounded byte limits, page partition,
path guards, immutable storage assumption, and corrupt duplicate
failure remain. No materialized state reused across transaction
checkpoints; separate existing verified graph checks remain at their
original locations, and the transaction's worktree/write guard order,
preimage/journal/move/metadata revalidation and all barriers remain
unchanged. No persistent cache, no trust of mtime alone; the fresh
whole pack checks cover not-requested pack content as well.

An adversary with simultaneous permission to mutate arbitrary files
cannot be ruled out by these cooperative locks; the new scope is
explicitly one read session under the existing guards, not a hostile
atomic filesystem snapshot. Corruption or namespace changes during the
tested read and later mutation boundaries fail closed.

## Qualification

- 17/17 direct session tests: exact raw/zlib/loose bytes, valid packed and
  loose duplicates, corrupt loose duplicate, empty manifest, wrong
  checksum/page-length/partition rejection, multiple full/final pages
  with ordered repeated chunks; native libc interposer mutates a
  requested or unrelated pack after initial verified physical scan and
  first object read, adds orphan index or malformed pack namespace;
  all are rejected without output. Late pack corruption after durable
  restore journal publication refuses worktree replacement; restoring
  exact original immutable bytes to the disposable test repository
  permits actual pinned original Go's recovery.
- Existing 49/49 nested and 43/43 root-leaf restore transactions, including
  native injected faults, kills, namespace races, exact recovery of
  Go-produced journal and original Go recovery of candidate journal.
- Native package checks, zero lint, 14 format + 1 nested + 1 root-leaf
  native tests, all passing. Full paired report verified=true.

## Reproduce isolated

Apply production patch to a separate exact a77344f source checkout,
then test-only CLI patch only in qualification source. Build with
Blood/native compiler, preserve baseline binaries. Public launcher
bundle remains unchanged except substituting candidate built helper:

```sh
patch -p1 < materialization-session.patch
# Optional direct-test read-only CLI in test checkout only:
patch -p1 < test-only-cli.patch
blood check --all-errors
blood lint pv2
blood lint pebble_nestedrestore
blood lint pebble_singlerestore
blood test pv2 --engine native
blood test pebble_nestedrestore --engine native
blood test pebble_singlerestore --engine native
(cd format-cli && blood build --release -o ../bin/pv2-codec)
(cd nested-restore && blood build --release -o ../bin/pebble-nestedrestore)
(cd single-restore && blood build --release -o ../bin/pebble-singlerestore)
# Copy compiled test-only pv2 and nested restore executables into
# candidate artifact's bin/ for test_session.py. Use pinned helper
# binaries described in restore module README for reverse Go recovery.
python3 /path/to/source/nested-restore/test_integration.py \
  --blood /path/to/bin/pebble-nestedrestore --go /path/to/original/go-pebble \
  --helper /path/to/go-nested-restore-helper
python3 /path/to/source/single-restore/test_integration.py \
  --blood /path/to/bin/pebble-singlerestore --go /path/to/original/go-pebble \
  --helper /path/to/go-restore-helper
gcc -shared -fPIC -O2 -o mutate_between_reads.so mutate_between_reads.c -ldl
python3 test_session.py --source /path/to/pinned/source \
  --fixture /path/to/reproduced/run-1m/blood-1/repo \
  --go /path/to/original/go-pebble --report fresh-session-tests.json
python3 compare_session.py --baseline /path/to/reproduced/run-1m \
  --candidate-helper bin/pebble-nestedrestore --out new-pair \
  --approved-timing --go /path/to/original/go-pebble
python3 compare_session.py --baseline /path/to/reproduced/run-1m \
  --candidate-helper bin/pebble-nestedrestore --out new-pair --verify-only \
  --go /path/to/original/go-pebble
```

The paired harness imports sibling baseline `benchmark_restore.py` (keep
published directory layout). --approved-timing requires a quiet dedicated
measurement window. The old Go packed fsck verification is intentionally
outside measurement. Optional diagnostics:
```sh
gcc -shared -fPIC -O2 -o io_profile.so io_profile.c -ldl
python3 profile_restore.py --out new-diagnostic-frozen \
  --source-repo /path/to/reproduced/run-1m/blood-1/repo \
  --source-bundle /path/to/reproduced/run-1m/native-bundle \
  --io-profiler io_profile.so
python3 profile_restore.py --out new-diagnostic-session \
  --source-repo /path/to/reproduced/run-1m/blood-1/repo \
  --source-bundle /path/to/reproduced/run-1m/native-bundle \
  --candidate-helper bin/pebble-nestedrestore --io-profiler io_profile.so
```
