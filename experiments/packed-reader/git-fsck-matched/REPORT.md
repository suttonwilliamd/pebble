# Matched full repository verification: Git and adopted Pebble Go

Exact adopted source `23f47b5f6d09a8f87269a2e0e76fe79ccc5b32a0`, tree `bc62a5bd3602d54030f7deed4dd740bfb4e5f241`; newly built Linux executable SHA-256 `436fe2bc2593242fcc23900170c9e8acbc86dee25ba534a3b90ef181e0b8d0bb`. Git 2.56.1. Each workload uses 3 paired repetitions, randomly serialized across three actual CLI implementations/physical store representations; timings include process startup but not copying, hashing, or setup.

| Workload (5 revisions) | CLI and repository physical layout | Median (range), seconds | Stored objects |
|---|---|---:|---:|
| 1 MiB | Git `fsck --full`, loose | .035333 (.033650–.050281) | 94 |
| 1 MiB | Adopted Go `fsck`, stock Go loose original ROCK policy | .154541 (.149883–.161064) | 500 |
| 1 MiB | Adopted Go `fsck`, Blood-created raw packed original ROCK policy | .294379 (.281253–.301493) | 500 |
| 16 MiB | Git `fsck --full`, after Git gc | .589042 (.507409–.595107) | 94 |
| 16 MiB | Adopted Go `fsck`, five-patch Go loose optimized large-file policy | .742813 (.703773–.944782) | 437 |
| 16 MiB | Adopted Go `fsck`, Blood-created raw packed original ROCK policy | 2.417459 (2.370666–3.475498) | 4295 |

All 18 processes exited successfully. Each disposable clone's complete file tree byte digest matched its original before execution and after execution, and all 66 selected worktree files matched between the three representations in each trial. Parent fixture reports independently qualified historical content and recovery, and their SHA-256 digests are in the raw report. Git retained 5 commits and 94 stored objects; small Git fixture was loose and large Git fixture was previously packed by the parent harness's untimed `git gc`. The large Go-origin store uses larger ROCK chunks and far fewer typed objects than the native Blood store, so the observed difference is not a controlled packing-only cost. Blood-created stores are checked by the **Go** verifier, not Blood CLI. Multiple tools and physical histories are equivalent in logical workload, not object model, exact physical representation, or integrity-check semantics.

Git full fsck validates Git object/connectivity integrity; Pebble full fsck also checks typed IDs, every physical copy, ordered manifest reconstruction and reference/index integrity. Neither operation verifies arbitrary dirty working-tree bytes; the untimed byte checks here are separate. Warm cache; no cache eviction or CPU pinning; not hardware-independent results. The exact raw samples are in `report.json`. An earlier partial harness run used an incorrect expected count for the large optimized Go-origin store; it was aborted before collecting its full cohort. The corrected complete second cohort is the only reported measurement set. The verified large Go count is 437; the qualification report separately established the Blood count of 4295. No production repository or user data was changed.

## Reproduction

Use the previously qualified `native-1m` and `run-native-16m` fixture directories (containing `report.json`, `git-{1,2,3}/repo`, `go-{1,2,3}/repo`, `blood-{1,2,3}/repo`). Build the exact adopted Go CLI at the commit above. With exclusive machine timing, run:

```sh
python benchmark.py --approved-timing \
  --small /path/to/native-1m --large /path/to/run-native-16m \
  --git "$(command -v git)" --pebble /path/to/adopted-pebble \
  --out /path/to/new-output-directory
```

The harness uses fresh disposable copies, rejects any failed or mismatching result, and leaves raw output and digest evidence. The source fixture hashes must match the recorded reports to claim exact reproduction.
