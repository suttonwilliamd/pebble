# Request-backed managed leaf deltas (fixture-only)

Alternative physical representation for the same canonical content-addressed
extent tree. For length-preserving patches, retain the exact authenticated
request once and store a compact dependency descriptor instead of another
copy of the changed 64 KiB canonical leaf. Initial batched pack is unchanged.
Distinct PBMF-FIXTURE-v3 and PBMGEN3, no real repository migration or general
CLI claim. Blood 0.0.26 / Clang 19 native SHA256
`4ede13a74940e81783d6d9cd0e3481388d8b8b507595889cdf9f62b40b19774d`.

## Integrity and recovery

- In a private cooperative fixture under the original guard, a canonical
  node address resolves to the initial pack or the single loose node file.
  PBMDEL1 contains previous leaf hash, request SHA256, extent index,
  total file size, declared depth and canonical path label. The entire
  canonical bounded request is parsed and validated against the old map
  before durable request installation and derivative publication. The
  reader authenticates the exact request then derives the selected
  path/range intersection and reconstructs a canonical leaf, checking
  its SHA256 against the demanded logical address. Descriptor is a
  storage representation, not proof of original authorship or provenance.
- Four-dependency maximum, actual depth verified bottom-up and recursion
  budget refuses cycles. The fifth new representation is raw materialized,
  then a chain can restart. A smaller raw representation is retained for
  tiny leaves. Identical already-present canonical content is verified
  and reused; no fallback when demanded packed/delta/request/base data
  is corrupt or unavailable. Old representations and requests are never
  deleted. Immutable file durability, full map/head CAS, request exact
  replay and lost acknowledgment recovery preserved. Full scrub verifies
  initial pack plus reachable delta dependencies; cold unselected data can
  remain undemanded during patch or diff, not a whole orphan-store scrub.
- Two independently created 97-group runs (exact byte-identical results)
  include prior 69 cases, 10 actual SIGKILL and 10 injected patch seams
  (new request seam), 10 actual SIGKILL and 10 injected enrollment seams,
  deep overlapping chains/depth reset, no-op/revert/cross-leaf, corrupt
  descriptor/binding/request/base/cycle/overflow/depth, missing and
  linked request, valid alternate request wrong reconstruction and
  explicit cold corruption. Every historic canonical root, raw physical
  base/index and reconstructed raw node independently checked in Python;
  21 additional diff groups including 36 ordered large comparisons.
  Process-kill evidence, not physical power-loss or hostile same-UID proof.

## Matched native scope

Two distinct 16 MiB assets and 4 KiB source, five localized atomic edits,
same input bytes, fresh randomized serial pairs. Three initial groups and
five confirmation groups; 16 trials, 288 historical raw files, 80 exact
adjacent diffs plus timed full first-to-last diff, selected export and scrub
in each trial. Exact file bytes/outputs independently checked. Baseline
batched native SHA256
`8593ac82828e9d6819b77103dacfb57364e61983fcbd263506f2c98e9e71d6e1`.

| Measured confirmation medians (seconds) | Batched | Delta | Median paired delta/batched |
|---|---:|---:|---:|
| Initial enrollment | 0.472 | 0.419 | 0.980 |
| Five edits | 0.417 | 0.478 | 0.939 |
| 16 MiB selected export | 0.219 | 0.147 | 0.808 |
| First-to-last diff | 0.00680 | 0.01535 | 1.991 |
| Full scrub | 0.200 | 0.258 | 1.079 |

No uniform speed improvement: especially full historical diff lost all five
confirmation pairs (~2× paired latency at millisecond scale). Other timings
are noisy/overlap; initial group had materially different ratios. Retained
logical bytes are deterministic: **34,397,689 → 33,727,121**, 670,568 bytes
less, 1.95% of complete store; growth beyond unchanged 33,670,464-byte
initial store **727,225 → 56,657**, 92.21% lower. Prior Git packed result on
the identical deterministic logical history was 33,645,381 bytes, so this
delta-only candidate still retains **81,740 bytes more**. Not a new direct
Git timing comparison. Actual allocated file bytes about 34,861,056 →
34,193,408 (can vary by filesystem). File count 117 unchanged.

Reproduce using check_delta.py, check_diff.py and benchmark_delta.py with
the previous batched native and this release, deterministic seed
Python random.Random(20261228).randbytes(16 << 20), order seeds 1229
(3 groups) and 29126 (5 independent groups). Source and JSONs contain
exact measured sample values, limits and independent checks.

Next: compact initial raw payload segment + authenticated leaf guide with
derived internal branches, keeping same canonical raw hashes. Qualify
separately; delta complexity/storage tradeoff remains experimental.
