# Combined native restore, status and commit improvements

**Source:** [e68c5c9c0ddb0c8fe46ada843c94cb3c474e6364](https://github.com/suttonwilliamd/pebble/commit/e68c5c9c0ddb0c8fe46ada843c94cb3c474e6364), tree ce7443cc224778721591e6613656055ab089a289. Nine changed native Blood sources from exact previous core e6ac1cb. Go remains a frozen reference (5e32fde099115f7ed3b3e0471e2812c6f0ead01b). No master or default chunk policy changes.

The combined implementation uses independent, exact, bounded packed graph
checkpoints; caches verified chunk bytes only inside a single fresh proof
(maximum 32 MiB / 4,096 chunks; prior virtual read-budget charges and strict
fallback preserved). Status and commit each keep independent final proof,
no mutation-phase cache, no time-based working-file trust, all actual worktree
bytes verified. Neutral packed HEAD restore consolidates same-phase current
selection/graph and target materialization, and journal target proof uses
already fully verified manifest checksum/size without duplicate materialization.
No independent physical checkpoints, publication order, recovery, byte checks
or syncs removed. See exact candidate reports in evidence archive.

## Fresh complete actual four-way comparison

Blood 0.0.26 / Clang 19, Git 2.56.1, frozen Go 1.24.4. Three deterministic
randomized serialized repetitions, same 16 MiB binary + 64 source files and
one config file; initial plus four localized 4,096-byte edits and one appended
source line each. Public CLI from exact bundles; opt-in large ROCK policy
separate from original default. Timer includes actual CLI startup and
native external intent directory creation. Setup and independent verification
outside timer; no forced cache clearing. All **12 histories**, **3,960 historical
raw file hashes**, actual native intent recovery bytes and full fsck verified.
Each trial's opt-in Blood and frozen Go share exact 432 noncommit typed
address/payload records (digest 2b31d9554c57e1ed8e62d62e4303b94b5e21457b6b6e434c5869419f6a5c5f77).
File hashes and object semantics verified independently; fsck coverage differs
between tools. No other real repository touched.

| Operation | Git | Pebble Go | Blood default | Blood opt-in large |
|---|---:|---:|---:|---:|
| Initial add+commit | 0.760 s | 4.520 s | 4.384 s | 2.585 s |
| Repeat add | 0.853 s | 1.323 s | 6.205 s | 4.135 s |
| Repeat commit | 0.093 s | 1.174 s | 2.700 s | 1.861 s |
| Repeat add+commit | 0.946 s | 2.509 s | 8.787 s | 6.260 s |
| Clean status | 4.6 ms | 290 ms | 497 ms | 372 ms |
| Dirty status | 83 ms | 269 ms | 382 ms | 257 ms |
| Restore | 105 ms | 6.979 s | 4.182 s | 2.488 s |
| Full fsck | 456 ms | 1.572 s | 483 ms | **257 ms** |

Values are medians for the actual respective workloads. Opt-in Blood wins
full fsck against Git on this specific fixture, but Git remains substantially
faster on ordinary editing/restore/status. Compared with the earlier separate
four-way campaign, some medians improved and others (including repeat add
and default restore) regressed; host and comparator times changed too.
Do not treat cross-run medians as a paired optimization claim.

After restore, apparent repository-plus-external-intent bytes:
Git 83,966,917, Go 17,446,375, Blood default 137,214,041, opt-in 135,125,435.
The measured regular workflow retains external transaction intents and
dirty archives; automatic compaction is not enabled. Prior explicit
retention experiments are separate; do not conceal those bytes or assume
a general storage win.

## Prior exact focused candidate evidence

Three isolated before/after tracks were separately measured with identical
control bundles, actual CLI and fresh disposable clones. These are not
the same timing boundary as the above full workflow.

- Restore (initial candidate): median 4.691 → 3.091 s, 3/3 faster; full
  history, dirty preimage and recovery/fault/corruption checks passed.
  Combined release helper differs from isolated restore candidate due to
  shared graph linking; current matched full workflow measures combined helper.
- Dirty status: 0.563 → 0.405 s, 5/5 faster, clean status 0.529 → 0.461 s
  (3/5 faster, slower outlier retained); pack preads down 61.6%, full exact
  worktree reads unchanged. Actual combined inspector hash equals tested helper.
- Staged repeat commit: 3.533 → 2.792 s, 5/5 faster (21.0% median reduction),
  pack preads down 39.1%; all wrapped durability sync counts unchanged.
  Actual combined commit binary equals tested helper. First comparison-only
  candidate was inconclusive and was not adopted.

[Full qualification](QUALIFICATION.md): all 87 native test definitions,
33 release roots, golden vectors, proof checks, repository/durability tests,
17 actual focused regression suites, matched default and freshly built
opt-in preflight. See [result.json](result.json) for all individual
measurements, exact configuration, hashes, verification and summary.
The report records the exact source-publication attestation, retaining the
original raw timing JSON byte-for-byte in qualification-evidence.tar.gz;
the source was moved onto blood-rewrite only after every trial verified.
The archive contains exact qualification logs, paired reports, source
patches and independent test scripts, but no disposable fixture repos or
built binaries. SHA256SUMS hashes these public evidence files.

Reproduce with the original build script and matching source/bundles:
```sh
python3 benchmark_final.py --default-bundle /path/default-bundle \
  --large-bundle /path/large-bundle --go /path/pinned-optimized-go \
  --preflight-report /path/exact-preflight-report.json \
  --out /path/new-disposable-output --approved-timing
```
Use the original opt-in large-policy overlay (sha256
fc0ea393095812f281660f0e907d530e47899d6e6feac61490ccc0d933a8c328),
exact source manifests and same toolchain. No timing on real repositories.
