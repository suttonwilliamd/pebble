# Explicit fsck-only reference read proof: second Go packed-reader candidate

Production source base: qualified five-patch Go experiment commit
`3c68b654af4909eee5f3e27106af9787184ce770` (original Go `b27e8fbd38d37e4f79c57dc45133321165f36f6e`).
Apply production.patch and qualification.patch to an isolated copy of that exact source.
The combined patch is also retained. This is an experimental candidate, not a branch activation.
The earlier first candidate and its separate measurements are in sibling first/; that
candidate is archive-only because ListRefs (also used in writer operations) selected the
scoped read proof. The second candidate keeps ordinary GetRef and ListRefs on their
existing strict path. Only explicit VerifyReadRef at the read-only Repository.Verify/fsck
boundary selects the session; the second fresh HEAD/ref check before index validation
is preserved. VerifyRefs uses the proof, ListRefs remains strict. UpdateRef, Pack
publication, barriers and makeDurable are unchanged. Existing read-only Verify,
VerifyInventory and CopyFile scoped proof is retained.

## Matched CLI fsck: actual raw-packed 1 MiB native five-revision histories

Three randomized serialized pairs on fresh byte-identical repository copies.
Wall-clock includes real process startup. No copy/setup or checking in timed
interval, no cache eviction or CPU pinning.

| Implementation | Samples (s) | Median (s) | Range (s) |
|---|---|---:|---|
| Strict five-patch Go | 18.030448, 18.263064, 19.876674 | 18.263064 | 18.030448–19.876674 |
| Explicit fsck session Go | 0.210760, 0.257536, 0.229910 | 0.229910 | 0.210760–0.257536 |

**79.44× faster observed median** on this same-session matched workload, not a universal
speed claim. All six returned exact “Verified 500 stored objects and all references”
with zero stderr; before/after full sorted tree-content digest matched in every run.
No comparison against the first experimental session's non-interleaved medians is
claimed in this cohort.

## Matched 16 MiB one-commit native packed fixture

Separate exact fixture from the native split-add qualification (4252 staged objects,
4253 after commit). Actual full fsck on a fresh clone: second candidate **1.099853 s**,
exit 0, “Verified 4253 stored objects and all references”, zero stderr. Matched strict
five-patch control did not complete at the 30-second limit; elapsed control record
30.031990 seconds is a timeout/censored observation, **not its completion time or
an exact speedup**. Historical original 600-second staged fsck and 120-second
five-patch committed fsck timeouts were separate measurements and not this paired
session's exact baseline. Both copies retained identical complete tree digest
96cece18ab7275dcdc811070e6e718ff74246e1f75124dfd6cb54d862e637948.

Outside timed interval, public `show` with explicit full typed HEAD commit
`pv2:commit:sha256:c3791ee0c2031e93622087016382e79225245cda5b9367a78ed4e7439eab5afb`
returned exact original 16 MiB asset bytes (SHA256
7308d10c21d77e99446deae2aec2b7a174b7bb38587916c0a94051a2b8c12993)
and historical 502-byte source file (SHA256
d97b520346712fb277febc75d35f749bbcb7de7f9ca3882852f55d4421c1b61b)
matching independently preserved staged source. The ordinary symbolic `show HEAD`
untimed check was cancelled because that generic GetRef path intentionally remains
strict; no HEAD-show latency claim. Portable benchmark uses explicit typed revision
for this post-timing audit.

## Independent read verification of newly qualified actual native 16 MiB histories

All three full five-revision native Blood histories (different fixture from one-commit
test above) independently passed actual second Go CLI fsck, each with 4295 stored objects
and all references, zero stderr, exact before/after full tree digests. These independent
checks were untimed and do not modify the native benchmark medians. Separate portable
verify-native-histories.py reproduces on disposable clones.

## Correctness and bounds

Initial and final full checksum/framing/index/catalog scan, exact directory/marker
bindings, per-request reopened matching pack fd stamp and exact record header with
full typed-envelope verification. Every matching packed copy and loose copy still
checked; damaged derived index reconstructs using existing validation fallback.
Unreachable semantic validation preserved by VerifyInventory. No persistent
stamp-only cache. Arbitrary simultaneous hostile filesystem mutation is not a
guaranteed atomic snapshot, consistent with scoped cooperative immutable-pack model.

Go test ./internal/storev2 ./internal/repository -count=1 passed (4.693s and 32.563s);
focused explicit strict-vs-fsck GetRef/ListRefs parity and existing pack session
corruption tests passed (0.091s), including same-mtime corrupt pack and typed address/
duplicate mismatch, namespace changes, directory replacement, corrupted catalog/index,
and unreachable semantic corruption. Strict ordinary GetRef/ListRefs continue to
verify the same graph and reject same-mtime corruption.

Second candidate binary built with the exact qualified source plus production patch:
SHA256 d44216e051d72e39fba2c3e472ab2e92c74002926cc9dcbf40fbb5672630c785.
Strict five-patch baseline SHA256 f4c483ecb7754059e852c7c503d145697304e6dbd00369d1e9c0dc8c1f5b6d82.
The raw report and verification files are source-only reproducible evidence; no
fixture data or binaries committed here. Use benchmark.py only after an exclusive
timing slot, with explicit fixture paths and a new disposable output directory.
See SHA256SUMS for exact archived artifact hashes.
