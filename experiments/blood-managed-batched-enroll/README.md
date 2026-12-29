# Managed initial enrollment: immutable batched base segment

**Experimental fixture-only Blood native format; not normal Pebble CLI.**
The previous managed known-range API beat Git for repeated edits but
lost initial enrollment. This variant packs all initial authenticated extent
nodes into a single durable base segment, with canonical location index.
Update nodes remain loose; ordinary worktree and Git interchange are not
implemented. The new fixture marker prevents opening a prior or actual repo.

## Design and verification

- PBMSPK1 deterministic contiguous raw node records with dedup by exact
  digest **and bytes**, PBMSIX1 canonical sorted digest/offset/length index
  with full nonoverlapping range coverage, bounded 8,192 records and pack
  size, anchored pack/index digests and length in PBMGEN2. Initial pack and
  index durable before atomic expected-head publication.
- Cooperative private directory, no-follow single-link ordinary descriptor,
  stat binding and bounded positional reads. Every demanded raw node address
  and shape authenticated. Missing/corrupt indexed data refuses, even if a
  valid loose copy exists. Unchanged cold nodes remain outside selective
  patch/diff scope. Strict scrub checks full base pack/index and every
  reachable node, not loose orphan garbage. No protected external authority
  or power-loss evidence.
- Exact existing packed-node byte dedup, pack reaffirmed before patch
  publication. Original update request/history/physical sync invariants
  and expected-head CAS retained. Exact lost-ack enrollment retry checks
  original request digest, recomputes identical initial map/segment/gen,
  reaffirms durable records and HEAD, refuses conflicting request.
- Native SHA256
  `8593ac82828e9d6819b77103dacfb57364e61983fcbd263506f2c98e9e71d6e1`;
  prior managed diff native
  `40b01d45e6101a5cff593276213e34db4f9bb38cb56350f18ab3586cfda9377d`.
  Blood 0.0.26 / Clang 19 Linux native.
- Two fresh 69-group runs produced byte-identical reports, containing
  former 33-group patch/history test semantics incl 9 injected / 9 actual
  SIGKILL patch seams, 10 injected / 10 actual SIGKILL enrollment seams,
  exact lost-ack retry, independently derived packed bytes, canonical
  index/gen/map/extent/raw history, malicious rehashed index
  duplicate/overlap/gap/overflow/zero length/count/trailing cases,
  missing/truncated/linked/corrupt pack/index, demanded loose-fallback
  rejection, explicit cold corruption, identical asset dedup and empty
  assets. The first run lacked the valid-loose-fallback extra check, which
  passed in repeat; all 69 reported groups otherwise match.
- All 21 historical diff groups passed again, including 36 ordered
  actual large snapshot pairs and six full scrubs. Exact 6-generation
  history and 18 raw file hashes per managed timed trial, plus five exact
  adjacent diffs in native before/after trials.

## Actual paired performance

Two distinct actual 16 MiB files and 4 KiB source, deterministic seed SHA256
`7308d10c21d77e99446deae2aec2b7a174b7bb38587916c0a94051a2b8c12993`,
five atomic localized patches (4 KiB in each asset plus one source byte).
Same host/volume, fresh serialized randomized pairs. Input preparation and
verification outside timings, no forced cold cache.

| Native before/after | Before | Batched | Before/after paired median |
|---|---:|---:|---:|
| Initial enrollment (3 groups) | 3.685 s | 0.443 s | 8.32× |
| Initial enrollment (5 independent groups) | 3.956 s | 0.712 s | 5.93× |
| Five edits (3 groups) | 0.403 s | 0.517 s | candidate/baseline 1.283 |
| Five edits (5 independent groups) | 0.340 s | 0.338 s | candidate/baseline 1.003 |

All eight initial enrollment pairs faster; confirmation paired candidate/base
ratio 0.16855 (83.14% lower); ranges 2.771–4.608 s before and 0.617–1.097 s after.
Five-edit confirmation is essentially neutral, ranges overlap; the initial
group was slower. No claim of faster repeated edits merely from this change.
Separate diagnostic wrapper counted 1,026 → 5 successful **regular-file
fsync** calls at enrollment, directory fsyncs stayed 2, no other/fdatasync or
failed calls, and both profiled repositories exported exact bytes and scrubbed.
This is a libc call count, not device-level I/O or proof of power-loss behavior.

## Fresh direct Git comparison (three matched groups)

| Lane | Initial snapshot median | Five edits median | Retained before Git GC | Retained after Git GC |
|---|---:|---:|---:|---:|
| Batched managed Blood | 0.820 s | 0.365 s | 34,397,689 B | n/a |
| Stock Git 2.56.1 | 1.533 s | 9.085 s | 201,420,033 B | 33,645,381 B |
| Git fsync-all | 1.769 s | 9.102 s | 201,420,067 B | 33,645,415 B |

Batched managed wins initial and repeated-edit latency in all three direct
groups; within-group paired medians of five edits 22.05× stock Git, 23.17×
fsync-all. Initial median ratio 1.87× vs stock Git; only three direct groups.
Packed Git **still wins storage**. Batched managed adds 49,596 logical bytes
vs prior loose managed, retaining the whole initial extent index. Git GC
ran outside timing and histories were verified before/after. No claim of
comparable allocated device bytes or identical durability.

The 16 native before/after trials checked 288 historical file hashes plus 80
adjacent diffs. The nine direct Git trials checked 162 historical files
before packing and 108 additional Git checks after GC. All were verified.
Git worktree edits + actual add/commit; managed explicit known-range input,
independently pinned generation and bounded cold-scrub semantics. Different
worktree, integrity and durability contracts. This is **not a claim about
normal Pebble CLI or general Git replacement**. Source files and report JSONs
contain complete per-trial inputs/measurements.

## Reproduce and next target

Build with Blood 0.0.26, `blood build --release --offline -o managed-batched`.
Seed is Python `random.Random(20261228).randbytes(16 << 20)`. Run
`check_batched.py` and `check_diff.py` on disposable fixtures, then
`benchmark_batched.py` with the prior managed-diff native release
and candidate, 3 groups/order-seed 1229 and 5 groups/order-seed 29126.
Direct `benchmark_git_batched.py` uses 3 groups/order-seed 3201;
`profile_enroll.py` uses the compiled `sync_count.c` shared wrapper on
separate diagnostic trials. Do not operate on an actual repository.

Packed storage loss is the next target; see NEXT-DESIGN.md for request-backed
bounded leaf deltas and a compact initial authenticated Merkle guide. These
are hypotheses, not measured wins. No production format migration.
