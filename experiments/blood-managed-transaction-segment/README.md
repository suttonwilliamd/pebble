# WG-09: immutable managed transaction segments

Separate Blood-native Linux fixture-only PBMF-FIXTURE-v5/PBMGEN5.
No normal Pebble CLI changes, migration, or production/data deletion.
Retains the compact initial guide, canonical extent SHA256, and
request-backed bounded delta leaves; a generation adds one segment
instead of publishing each new node/request/map as a small loose file.

## Format and boundaries

Each PBMSEG1 segment contains an authenticated header and sorted node
directory (canonical SHA, explicit raw/delta kind and exact length),
followed by the exact map, exact request, and ordered representation
payloads. A generation binds segment SHA256, directory SHA256 and
length, alongside previous generation, map and request SHA, fixture
identity and immutable base pack/guide. Genesis has zero segment and
still uses its exact initial map file. Strict bounded contiguous coverage,
no duplicate canonical node addresses across initial guide/reachable
segments; bounded pending dedup compares exact canonical bytes, not
only hash. No loose-node or request fallback. Only request/map sections
from their generation are used; a delta request must bind to the owning
segment and the prior canonical node must belong to earlier ancestry.
Depth four then raw materialization, exact canonical hash reconstruction.

Under the original private cooperative guard, new nodes are prepared in
bounded memory; one deterministic segment is fsynced, installed
no-replace, read back byte-for-byte and directory-validated before
generation and HEAD publication. Existing exact segment is reaffirmed
on replay; pre-HEAD orphan stage/segments retained, no GC. Exact lost
ack verifies retained request, reconstructs from only old ancestry and
must reproduce identical generation, then reaffirms gen/HEAD/directory.
Current HEAD ancestry bounded to 128 generations and 65,536 catalog nodes,
per-segment 8,192 nodes/72 MiB, pending 64 MiB (can refuse legitimate
large patches). Selected pinned view builds only relevant ancestor
directories; diff borrows a shared catalog but each endpoint has its
own ordinal cap. Historical reads require an ancestor of observed HEAD,
not arbitrary orphan/future pins. Cold payload corruption may remain
undemanded in selected operations; scrub verifies entire base and full
pinned ancestor segments, all indexed representations, exact requests/map
binding and every historical raw tree closure. An unavailable segment
directory blocks that view. No claims of physical power-loss or hostile
same-UID protection.

Native Blood 0.0.26 / Clang 19 release SHA256
`2de35dad31482dc9b34d76408cfdd73e50adea47e1ef0454800257110c36b833`.
Two independent **120-group** passes with byte-identical reports;
original 101-group guide checks extended/adapted to segment physical
format, 14 real SIGKILL and 14 injected patch seams (four additional
segment boundaries), 10 real SIGKILL and 10 injected enrollment seams,
deep/reverted/cross-leaf/idempotent histories, exact independently
constructed physical segments and canonical raw history, rehashed
malformed directories, duplicate ancestor, actual address-valid
same-generation dependency, older pin/future node and orphan pin refusal,
128-generation actual bound and 129th refusal without publication.
Distinct missing/linked whole-segment vs cold payload corruption
behavior tested. Separate 21 historical diff groups, all 36 ordered
actual large snapshot comparisons. First earlier 118-group run before
additional parser and ancestry tests was not the final timed release.

## Matched native before/after

Same two distinct 16 MiB assets and 4 KiB source, five atomic localized
edits. Input preparation and correctness verification outside timings;
same host, randomized serial fresh groups, no forced cold cache.
Three initial and five independent confirm groups, 16 trials, 288 raw
historic file checks, 80 adjacent exact diffs plus selected 16 MiB export,
first-to-last diff and all-history scrub outputs verified.
The baseline scrub times all six individual pinned scrubs; new scrub
checks all six ancestor snapshots in one call, additionally authenticating
every committed segment/record (different implementation, stronger
physical coverage, not a single-generation fsck comparison).

| Confirmation medians (seconds) | Compact guide | Segment | Median paired segment/guide |
|---|---:|---:|---:|
| Enrollment | 0.348 | 0.349 | 0.998 |
| Five edits | 0.213 | 0.073 | 0.363 |
| Selected 16 MiB export | 0.066 | 0.087 | 1.579 |
| First-to-last diff | 0.00647 | 0.00683 | 1.159 |
| Full-history scrub total | 1.270 | 0.393 | 0.317 |

All eight five-edit and full-history scrub matched pairs faster.
Enrollment/export/diff overlap; selected export slower in 4/5 confirmation
pairs. No uniform command-speed claim. Logical total increases
33,634,253 → 33,638,585 (+4,332 B) while actual file allocation drops
34,099,200 → 33,685,504 (413,696 B; confirmation medians) and retained
regular files 117 → 17. Directory allocations excluded. Exact same six
logical snapshots retained.
Separate actual five-patch libc wrapper diagnostic: regular-file fsync
calls **120 → 20**, directory fsync stays 10, no failed/other/fdatasync
calls. Both exact raw historic exports and all scrubs passed. Diagnostic
counts library calls, not device-level physical I/O.

## Fresh direct Git comparison
Three fresh randomized matched groups, nine trials and 162 raw historical
file checks +108 additional Git raw files after ordinary GC. Git 2.56.1.
Blood initial and edit medians won all three against both stock Git and
explicit core.fsync=all/core.fsyncMethod=fsync Git.

| Lane | Initial snapshot | Five edits | Retained logical after Git GC / managed | Allocated file bytes after Git GC / managed | Files |
|---|---:|---:|---:|---:|---:|
| Segment managed Blood | 0.268 s | 0.0544 s | 33,638,585 | 33,685,504 | 17 |
| Stock Git | 1.457 s | 7.217 s | 33,645,381 | 33,730,560 | 29 |
| Git fsync-all | 1.607 s | 7.280 s | 33,645,415 | 33,734,656 | 29 |

Matched median Git/managed five-edit ratios **136.20× stock** and **125.52×
fsync-all**; 3 direct groups only. Unpacked Git logical 201,420,033
(stock) and 201,420,067 (fsync-all). Actual GC medians 9.179 s and 11.404 s,
excluded from edit times. The segment structure reduces full default
packed Git's allocated-file gap on this fixture (managed 45,056 B smaller
than stock), but **not a meaningful normalized storage win**.

Fresh additional accounting-only pair verified the same complete histories
(36 raw checks +18 after Git GC): Git default sample hooks were 26,788
logical bytes and 65,536 allocated bytes. Without those optional samples
(no files actually removed), Git's complete metadata is 33,618,593 logical
and 33,665,024 allocated file bytes, still **19,992 logical / 20,480 allocated
bytes smaller** than managed (about 0.06% of the store). Packed Git objects
alone 33,617,593 logical bytes. Treat storage as near parity, not a general
compression win. No latency claim from the accounting-only pair.

Distinct known-range managed patch API and standard Git worktree edit/add/
commit; different worktree discovery, caller-pinned authority, integrity
and durability contracts. No general Git replacement or storage claim.
Git GC separately timed, excluded from edit latency. Full history raw
verification before/after Git GC. Actual file allocation counts regular
file allocated bytes, not directory/device usage.

Reproduce with pinned native binaries, exact seed Python
`random.Random(20261228).randbytes(16 << 20)`, SHA
`7308d10c21d77e99446deae2aec2b7a174b7bb38587916c0a94051a2b8c12993`;
check_segment.py and check_diff.py, benchmark_segment.py groups 3/5
(order seeds1229/29126), benchmark_git_segment.py groups3/order seed3201; benchmark_git_accounting.py one additional accounting group/order seed4017; profile_patch.py with sync_count.c wrapper in separate diagnostics.
Source, segment_oracle.py and exact report JSONs included. No real repos.

Next: WG-10 explicit native managed CLI pilot and WG-11 bounded lossless
Git interchange into fresh workspaces, not more isolated microbenchmarks.
