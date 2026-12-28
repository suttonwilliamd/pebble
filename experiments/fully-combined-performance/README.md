# Four-patch Pebble performance experiment (Go)

Isolated development source from `b27e8fbd38d37e4f79c57dc45133321165f36f6e`; no production/master mutation, no real user repository modification, not a Blood implementation. Applies **four** separately investigated patches in the following order:

1. `large-policy.patch`: regular working files ≥1MiB use explicit ROCK 64KiB-minimum/256KiB-maximum/window48 (unchanged hash/mask/prime); old small-file/symlink policy retained. New chunk boundaries and new canonical object IDs can differ. Crossing threshold can reduce reuse; stable persisted policy or explicit opt-in remains necessary before default change.
2. `durability.patch`: verified Linux same-inode duplicate Put and cold-closure reaffirm (candidate2), keeping genuine file and directory fsync barriers, exact byte/ID verification, inode and anchored namespace substitution checks. New objects and non-Linux fallback publication retain existing behavior.
3. `candidate3-read-forest.patch`: one verified HEAD pin under status worktree guard; fsck physically scans every object/copy, validates refs/index, and uses command-local graph forest proof after longest-path DAG audit. Each uncovered logical root retains its original full walk/budgets; no persistent proof and no skipping disconnected corruption.
4. `candidate4-pack-proof.patch`: graph-level exact absence/valid-empty-catalog and zero-pack namespace proof, revalidated at graph completion; only eliminates redundant pack directory work for existing loose objects. Missing loose objects and nonempty packs retain normal lookup/validation. New/malformed/disappeared packs or changed catalog fail closed/conflict-retry. Restore safety/history/journal/live/staged/prior-image checks remain unchanged.

The last two patches independently passed the candidate4 default-policy gate: all storev2 tests (5.886s); native targeted repository process/fault/recovery/races/corruption tests (36.957s); built CLI recovery/status/staging/revision/filesystem tests (8.583s). Exact logs copied under `qualification/` from that prior independent experiment. These are not full-repository test execution on the four-patch combination, nor real power-loss qualification. This specific combined binary passed targeted combined storev2 regressions (0.232s), three complete history/restore/fsck checks, and backwards-reader validation detailed below.

## Reproduce

From an independent copy of the pinned original Go source:
```sh
git apply /path/to/large-policy.patch
git apply /path/to/durability.patch
git apply /path/to/candidate3-read-forest.patch
git apply /path/to/candidate4-pack-proof.patch
go build -trimpath -buildvcs=false -o ./pebble-four-patch ./cmd/pebble
go test ./internal/storev2 -count=1 -run 'Reaffirm|Duplicate|Durab|Exact|Packed|Corrupt|IngestFile|InventoryForest|EmptyPack'
python3 benchmark.py --pebble ./pebble-four-patch --out ./new-run --size-mib 16 --revisions 4 --trials 3
python3 verify_compatibility.py --original /path/to/unmodified-go-pebble --baseline-run /path/to/stock-pebble-run --candidate-run ./new-run --out ./compatibility.json
```

Fixture: seeded deterministic incompressible 16MiB binary, 64 source-like Python files, initial commit plus four localized 4KiB asset edits/source-line appends. Actual CLI, alternating fresh paired Git 2.56.1 (stock defaults/system and global config excluded, normal compression) and four-patch Go Pebble, Go 1.24.4/Linux amd64, three fresh repos per tool and 12 edit timings per tool. Data generated before timers; no cache eviction, process startup included, no CPU pinning/isolated hardware guarantee. All 5 historical asset/source revisions verified per repo, exact restore bytes and fsck passed. Git's packed history measured separately after default git gc. Metadata excludes working files, allocated includes directory blocks.

## Results

| Median operation | Fresh paired Git | Four-patch Go | Earlier stock Go | Earlier two-patch Go |
|---|---:|---:|---:|---:|
| Init | 0.00504s | 0.01395s | 0.01784s | 0.01770s |
| Initial add + commit | 0.54574s | 1.56132s | 16.22891s | 1.62886s |
| Initial add | 0.49782s | 1.31435s | 8.88485s | 1.36598s |
| Initial commit | 0.04629s | 0.26755s | 7.56654s | 0.36056s |
| Repeat edit add + commit | 0.58208s | 1.35889s | 18.18027s | 1.49315s |
| Repeat edit add | 0.53214s | 0.63798s | 9.11111s | 0.61937s |
| Repeat edit commit | 0.04147s | 0.79132s | 9.08331s | 0.81601s |
| Dirty status | 0.06746s | 0.13856s | 0.74288s | 0.26420s |
| Clean status | 0.00343s | 0.22391s | 1.20843s | 0.40626s |
| Restore | 0.06759s | 3.90913s | 11.52156s | 4.34377s |
| fsck | 0.32829s | 1.08193s | 7.06243s | 2.64281s |

Add and commit medians are independently computed, not summed to obtain combined median. Fresh initial range: Git0.492–0.656s / four-patch1.547–2.112s. Repeat edit range: Git0.454–0.700s / four-patch0.811–2.106s. The stock-Go and two-patch columns come from separate earlier sessions, not the fresh pairing: differences across them can reflect host variation. Compared with stock Go this prototype is ~10.39x faster for initial add+commit and ~13.38x faster for repeat add+commit. Compared with the earlier two-patch prototype, dirty status is ~1.91x faster, clean status ~1.81x, fsck ~2.44x and restore ~1.11x. Repeat add alone slightly regressed compared with that separate two-patch run (0.619 to0.638s); don't claim every additional change sped every operation. **Actual Git remains faster on every measured timing in this workload.**

| Metadata | Git loose | Four-patch Go | Git after gc |
|---|---:|---:|---:|
| Logical bytes | 83,966,525 | 17,446,375 | 16,858,629 |
| Allocated bytes | 84,770,816 | 18,853,888 | 16,998,400 |

The four-patch candidate retains the larger-policy object's exact count pattern and storage tradeoff (279 unique chunks vs stock 4,134). Logical history growth from initial commit over 4 edits: 607,894B versus original Pebble 242,960B; 2.50x extra incremental history bytes due to larger chunks, despite 40.7% less allocated metadata than stock. Git loose logical growth 67,138,735B; combined 79.2% less loose logical total, but packed Git remains ~3.4% smaller. Real compressed/rewritten assets may reuse less. Not a universal, remote, or production performance claim.

The unmodified original Go CLI decoded and validated all three four-patch storages without modification to their object IDs: 10 independent historical file hashes per repo (30 total), clean status, and fsck verified all 437 stored objects and all refs. Candidate's own restore was byte verified in the timed suite. This confirms compatibility on this fixture, not an identical-chunk-policy claim or a production upgrade/downgrade proof.

Raw fresh benchmark samples and method: `run-16m/report.json`; original reader and object-count evidence: `compatibility.json`; all source, patch, harness, report, binary and qualification hashes: `SHA256SUMS`. The binary hash is evidence only; do not publish transient binaries, toolchains, caches or generated repos/assets. Standalone exact source patch history remains available.

## Changed source files

- internal/repository/index.go
- internal/repository/repository.go
- internal/repository/worktree.go
- internal/storev2/empty_pack_proof_test.go
- internal/storev2/graph.go
- internal/storev2/inventory.go
- internal/storev2/inventory_forest_test.go
- internal/storev2/pack.go
- internal/storev2/reaffirm_linux.go
- internal/storev2/reaffirm_linux_test.go
- internal/storev2/reaffirm_other.go
- internal/storev2/store.go

Next: qualify transactional durable pack ingestion, not batch away required fsync. Keep full ref/working-image history checks; profile and safely amortize repeated graph work under pinned, fail-closed proofs. Independently test realistic source and compressed/asset workloads, larger repos, Windows/macOS, and actual recovery/power-loss cases before any production adoption.

