# I-E — Compact stage receipts: less retained data, not faster end-to-end

An isolated experimental authority-root workflow with versioned compact stage
pending. A canonical typed-ID/length recipe, exact old/new root and receipt,
new pack/index payload and original full-frame digest reconstruct the original
PBBATCH from actual independently checked physical records. Legacy v1 frames
stay immutable/readable; unknown formats refuse; tiny cases fall back to v1.
No real repository migration or production/default feature.

**Correctness:** 221 actual native cases, including 60 injected faults and 60
true SIGKILL seams across stage and commit, strict recovery, immutable old
frames, exact canonical reconstruction and matching physical duplicates.
The matched 16MiB default selected sixth-edit stage+commit independently
verified the same 4,060-record original batch, exact staged index/tree and
commit, 330+66 staged and 396 historical file hashes, full native/frozen Go
fsck, unchanged dirty/ignored unselected worktree. All nine actual timing
trials and three instrumented operations pairs were verified.

**Storage / measured successful libc reads:** on the exact matched 16MiB case,
stage pending 17,228,555 → 228,134 B (98.68% reduction); inclusive authority
storage 35,048,031 → 18,047,610 B (48.51% less). Ordinary native v2 repository
plus external intents 34,981,222 B. Compact stage-pending/draft read bytes
499,628,095 → 6,615,886 during stage; 689,142,200 → 9,125,360 during commit.
Total observed stage read bytes 1,923,824,770 → 1,448,566,951; commit
1,600,338,100 → 938,075,650. Same authority fsync calls 69/75 and rename
counts 5/5. These are successful libc calls, not physical storage media
traffic. No instrumented timing claim.

**Negative wall-speed result:** three matched randomized blocks, seconds:

| Median | ordinary native v2 | original authority | compact authority |
|---|---:|---:|---:|
| Stage | 4.736 | 6.467 | 7.251 |
| Commit | 2.502 | 3.938 | 3.768 |
| Total | 7.324 | 10.405 | 11.077 |

Compact lost all 3 total pairs against ordinary native v2, and 2 of 3 against
original authority. Median paired total ratio 1.51968x and 1.05911x respectively.
Do not adopt as a speed improvement. The measured retained-storage reduction
and independent correctness are genuine, but this still needs performance work.

The first timing block completed and independently passed before the harness
shadowed a fixture variable, causing a KeyError *before* the next timed
operation. Original incomplete report, script and failure log are preserved
byte-exact. The corrected harness validates all first-block rows and identities,
then resumes only the remaining two prescribed blocks without rerunning the
first. No competing heavy workload during exclusive slot; explicitly an
interrupted series, not a claim of uninterrupted execution.

Three frozen archives: original I/O diagnostic explaining the bottleneck,
exact compact native qualification, and complete matched raw diagnostic +
timing reports (with original/resume harness and interruption). See result.json
and manifest.json for exact trial ratios, hashes, and evidence member sizes.
No Git comparison, no production/default, format migration, GC, general add,
power-loss or broad performance claim.
