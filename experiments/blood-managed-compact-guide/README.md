# Compact raw asset guide + bounded request-backed deltas

Separate fixture-only native managed-asset format, PBMF-FIXTURE-v4/PBMGEN4.
No normal Pebble CLI adoption, real repository migration, general Git
replacement or identical integrity/durability contract.

The initial immutable PBMRAW1 segment stores exact unique leaf payloads
without the repeated canonical leaf headers or internal branch wires.
Generation-bound PBMSGD1 guide stores canonical sorted path/size entries
and leaf SHA256 plus 32-bit offsets. Each canonical wire is reconstructed
from authenticated guide shape and leaf bytes (or derived child hashes), and
the demanded canonical SHA is verified. Initial raw payload dedup validates
exact bytes, position and length; first occurrence determines offset, no
gaps, overlaps, invalid aliases, duplicates or missing data. A bounded
invocation-local map derives branch hashes and a sorted address locator;
no persistent cache or timestamp authority. Guide path/size binding to
current map and exact root binding at genesis; every generation pins the
same immutable base. Physical pack hash and every initial leaf/derived
branch checked during installation and full scrub, not necessarily for
cold unselected reads. Request-backed deltas, bounded depth and exact
retry/guarded head publication from previous experiment unchanged. No
silent fallback to loose copies. Actual process kills, not proof of power
loss or adversarial same-UID filesystem control.

Native Blood 0.0.26 / Clang 19 Linux release SHA256
`8c385c26619264da12864f4ea24f582314b0eac07ff28bcbfd5b0e7fc0c6454b`;
prior request-delta control
`4ede13a74940e81783d6d9cd0e3481388d8b8b507595889cdf9f62b40b19774d`.
Two independently created **101-group** passes produced byte-identical
results, including all prior 97 delta cases, guide binding/coverage/corrupt
leaf/path and exact cross-asset shared leaf dedup. Separate 21 historical
diff groups and all 36 ordered actual large comparisons passed. Every
historic canonical map/gen/leaf/branch and independent raw file output
verified. Prior full enrollment and patch process-kill/injected seam,
deep chain bounds/materialization, no-op/cross-leaf/reversion, corruption,
request/descriptor binding, no fallback and exact old/new recovery tests
remain exercised in this distinct format.

## Incremental before/after

Same two 16 MiB assets and 4 KiB source, five localized atomic patches.
Randomized serial fresh trials on same host, no forced cold cache. Three
initial + five independent confirmation groups; 16 native trials, 288
historical raw file checks and 80 adjacent exact diffs, plus measured
exact export, first-to-last diff and full scrub outputs in each.

| Confirmation operation medians (seconds) | Delta | Compact guide | Median paired guide/delta |
|---|---:|---:|---:|
| Initial enrollment | 0.327 | 0.352 | 1.188 |
| Five edits | 0.516 | 0.340 | 0.660 |
| Selected 16 MiB export | 0.306 | 0.082 | 0.330 |
| Full first-to-last diff | 0.00711 | 0.00648 | 0.911 |
| Full scrub | 0.203 | 0.168 | 0.987 |

Initial three pairs were noisy and did not replicate a broad latency win.
Confirmation export faster in 4/5 pairs, edits faster 3/5, enrollment
slower 3/5; report the distributions, not a universal claim.
Logical bytes of initial store 33,670,464 → 33,577,596, exactly 92,868
fewer. Final store 33,727,121 → **33,634,253**, same five-edit growth
56,657 bytes. Original batched full-leaf store 34,397,689 (763,436 bytes
more). Complete raw representations reconstructed, not removed history.

## Fresh direct Git comparison

Three matched fresh randomized groups with stock Git 2.56.1 and Git
explicit core.fsync=all/core.fsyncMethod=fsync. Git actually applies the
same edits to its live worktree and add/commits; managed reads the exact
externally prepared patch batch. 9 verified trials, 162 historical
raw file checks before packing, 108 additional Git after separately
timed ordinary GC. All three groups: managed lower initial and five-edit
latency.

| Lane | Initial snapshot median | Five edits median | Final logical metadata before GC | Final logical after Git GC | Final allocated file bytes after Git GC / managed |
|---|---:|---:|---:|---:|---:|
| Compact managed Blood | 0.306 s | 0.294 s | 33,634,253 | n/a | 34,095,104 |
| Stock Git | 1.629 s | 7.861 s | 201,420,033 | 33,645,381 | 33,730,560 |
| Git fsync-all | 1.636 s | 8.551 s | 201,420,067 | 33,645,415 | 33,734,656 |

Five-edit within-group median Git/managed ratios 27.86× stock and 33.20×
fsync-all. Initial median ratio 5.33× stock, only three groups. Git GC time
separately 12.419 s median stock and 12.377 s fsync-all, not included in
edit timings. **Do not overclaim the tiny 11,128-byte logical full
metadata lead:** Git still wins allocated file bytes by 364,544 bytes
and 29 files versus managed 117. Directory allocations excluded from
both file block sums. Additional accounting diagnostic below explains
stock Git default sample hooks; the small full-metadata lead is not a
history-only storage win.

Accounting-only fresh stock Git/managed pair: same complete six-revision
raw history and exact logical full metadata reproduced. Packed Git
objects directory was 33,617,593 bytes; 26,788 bytes were default sample
hook files. Excluding those optional samples (without deleting anything)
packed Git metadata is **33,618,593 bytes**, 15,660 bytes smaller than
managed. The 11,128-byte full default-metadata difference is therefore
only near-parity and depends on templates. Diagnostic also reproduced
34,095,104 vs 33,730,560 allocated file bytes; 36 historical raw file
checks before packing plus 18 additional Git after GC. No speed claim
from this single accounting group.

Explicit supplied known ranges, independent generation pin and selective
cold verification are different from ordinary Git worktree discovery and
its durability configuration. No general VCS speed or compression claim.
Use exact pinned versions and source, input seed Python
`random.Random(20261228).randbytes(16 << 20)`, SHA256
`7308d10c21d77e99446deae2aec2b7a174b7bb38587916c0a94051a2b8c12993`.
Build Blood release, run check_guide.py and check_diff.py, benchmark_guide.py
3 groups/order seed 1229 and 5 independent groups/order seed 29126;
benchmark_git_guide.py 3 groups/order seed 3201. Exact results JSON.
Separate accounting-only fresh diagnostic benchmark_git_accounting.py
one matched group/order seed 4017; no extra speed claim.

Next measured loss: pack per-transaction records to reduce actual block
allocation and file syncs while preserving bounded authenticated history.
Then explicitly opt-in CLI pilot and lossless Git interchange, tracked
in NEXT-DESIGN.md and issues WG-09/10/11. No default activation.
