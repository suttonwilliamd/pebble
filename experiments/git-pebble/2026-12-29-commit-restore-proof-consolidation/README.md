# Scoped reference proofs and HEAD restore selection

Source [9ae5e88ff524ec33617c8e191b209f7456262bb2](https://github.com/suttonwilliamd/pebble/commit/9ae5e88ff524ec33617c8e191b209f7456262bb2), tree 9cf78372141d24917a1f6c8a3bb9dddc0141d313. Four Blood sources changed from qualified df8c20b; intervening parent changed only legacy Go CI partitioning. Commit current/prospective graph caches separate with exact raw physical bracketing and original verification budgets. Restore uses bounded per-session cache and one identical-root selected materialization bound to fresh complete physical bytes and canonical references at initial preparation and post-journal publication. No proof is reused across retain/install or fresh recovery; no durability, destination or dirty-original checks removed. Unqualified shapes use strict fallback. Full native release rebuilt, changed linked helpers tested. No default chunk policy changes.

## Fresh matched actual four-way benchmark

16 MiB asset, 64 sources and one config, five revisions and four 4096-byte edits. Three randomized serialized trials per variant. Blood 0.0.26 / Clang19, Git 2.56.1, frozen Go 1.24.4. Setup and independent verification excluded; no forced cold cache. All 12 histories, 3960 historical file hashes and exact restore verified, including native retained intents. All three opt-in and Go exact 432 canonical noncommit records (digest 2b31d9554c57e1ed8e62d62e4303b94b5e21457b6b6e434c5869419f6a5c5f77). Full fsck passed; verification contracts differ across tools.

| Operation (seconds, median) | Git | Go | Blood default | Blood opt-in large |
|---|---:|---:|---:|---:|
| init | 0.012508 | 0.043406 | 0.028257 | 0.034433 |
| initial add | 0.736423 | 2.772218 | 1.873326 | 1.300965 |
| initial commit | 0.029118 | 0.447293 | 1.103281 | 0.897517 |
| repeat add | 0.886076 | 1.019437 | 4.250642 | 3.084920 |
| repeat commit | 0.131347 | 1.169559 | 2.127317 | 1.693780 |
| status dirty | 0.073897 | 0.282737 | 0.407237 | 0.272485 |
| status clean | 0.004849 | 0.293922 | 0.483000 | 0.390137 |
| restore | 0.095428 | 5.362512 | 0.983499 | 0.789476 |
| fsck | 0.448750 | 1.325330 | 0.408158 | 0.262063 |
| initial add commit | 0.751323 | 3.271436 | 3.003335 | 2.195546 |
| repeat add commit | 1.045542 | 2.382286 | 6.476785 | 4.562439 |

Both Blood restore medians below one second here; Git remains considerably faster. Blood opt-in fsck faster in scoped fixture (different contracts). Prior separate campaign opt-in restore 1.917s, current .789s; comparison not paired causal measurement. Repeat add+commit slightly slower across campaigns; do not hide this. Other variants vary with host conditions.

Separate isolated matched candidate evidence: commit median 2.3097→1.8292 s (3/3 faster, median paired ratio −11.2%; instrumented latency slower, pack reads −14%, sync exact); restore cache A 1.688→1.250 s (3/3 faster, pack bytes −39.6%); A+B versus A 1.436→.957 s (2/3 faster and one reversal; median user CPU −45%; pack pread calls −61.6%). All matched independent histories/dirty preimages and native+Go fscks passed, actual working reads/writes and durability syncs exact. Integrated commit binary byte-identical to isolated; integrated nested binary differs because linked reference source changed, so the full actual workflow above is the integrated performance evidence, not extrapolation.

After restore apparent repository + retained external intents: Git83,966,919 B; Go17,446,375 B; Blood default137,214,041 B; opt-in135,125,435 B. No explicit or automatic storage compaction in ordinary workload; separate retention experiment not credited.

[Qualification](QUALIFICATION.md), [release diff](release-diff.json) and [result](result.json): full native CI, all20 prior suites, added actual 8 commit reference,14 restore root,14 journal binding scenarios, default count and >32MiB cache/physical/working slot fallback, preflight and downstream compatibility. The original positive external reconstruction preview test could not run due to executor repository-boundary guard, identically on old/new helpers. All 36 guarded subset previews/refusals matched exactly, no guard bypass; actual native restore verified independently. Original refusal logs and exact raw timing JSON included. No real repositories included.

Reproduce with exact source and toolchain:
```sh
python3 benchmark_final.py --default-bundle /path/default-bundle --large-bundle /path/large-bundle --go /path/pinned-go --preflight-report /path/preflight-result.json --out /path/new-disposable-output --approved-timing
```
