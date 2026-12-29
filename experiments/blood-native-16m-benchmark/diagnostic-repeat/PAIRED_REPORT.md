# Native add/commit: paired checkpoint-session candidate

**Qualified candidate measurement, separate sixth-revision lane.** Exact frozen baseline source f1683f448a642800d12c340a6eb839ec503ac3a8; patch only stage-session.blood and staging/main.blood. Other public bundle executable bytes unchanged, only the rebuilt native add and commit helper binaries substituted for the candidate. No upstream source or real repositories modified. All candidate safety gates are preserved and documented in CANDIDATE.md.

Each trial clones its corresponding already verified native-created 16 MiB five-revision repository, including existing raw packed history, modifies the same 4,096 asset bytes and appends the same source line, then performs a real public add and commit (external exact intent directories included in timing). Three paired independent fresh clones per version, deterministic seed 20261228 interleaved order, serialized exclusive timing, no interposer, no cache eviction/pinning. Worktree fixture setup and post-timing verification excluded. 120-second operation timeout; no timeout, censoring or failed sample occurred.

| Operation | Baseline median seconds (min–max) | Candidate median seconds (min–max) | Time reduction |
|---|---:|---:|---:|
| Add | 7.387671 (7.357837–8.248329) | 6.804077 (6.803933–7.400499) | 7.9% |
| Commit | 9.715880 (9.327235–10.811443) | 6.947507 (6.499133–7.330729) | 28.5% |
| Actual add+commit pair | 17.103551 (16.685072–19.059772) | 13.899633 (13.751583–14.134662) | 18.7% |

Pair speedup 1.2305x; all three individual pairs improved. Pair medians computed from actual paired add+commit durations, not summing separate medians. This is a sixth-revision diagnostic performance cohort, not the earlier five-revision end-to-end median, so the two numbers must not be substituted for each other. Candidate still substantially slower than Git and optimized Go on earlier comparable datasets.

Independent complete raw fixture verification performed on all six clones after timing: 4,304 typed objects and 396 historical file hashes each (25,824 object instances, 2,376 historical file checks total). All three pair comparisons exact: canonical typed IDs and payload bytes including newest commit metadata, parent chain, physical pack/index/catalog hash inventory, add and commit exact intent bytes excluding only physical repository binding and its dependent checksum. All 6 histories verified complete; exact working bytes unchanged except intended edits. No skipped proof. The independent fixture audit is not general fsck. Existing small original-Go cross-language mutation/repair/guards tests passed with candidate. No unverified claim about old Go full verification on these larger sixth-revision candidate clones.

See paired-run/report.json for per-trial output, exact full-bundle and candidate helper binary hashes, raw samples and six independent closure proofs. Reproduce only on disposable qualified benchmark directory and serialized machine window:

```sh
python compare_session.py --benchmark /path/to/frozen-16m-benchmark \
  --candidate-add /path/to/new/pebble-native-add \
  --candidate-commit /path/to/new/pebble-native-commit \
  --out ./fresh-paired-run --runs 3 --approved-timing
```

Next optimization opportunity is the remaining repeated strict ref-catalog and complete history proof inside guarded commit metadata checkpoints. Do not replace those with stale proof or loosen validations; further improvements need independently qualified operation-local reuse and fresh fault/race/recovery tests.
