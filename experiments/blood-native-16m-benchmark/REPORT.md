# Native Pebble Blood: genuine 16 MiB five-revision workflow, 2026-12-28

**Qualified experimental benchmark, not a production-readiness claim.** The entire Blood history was created natively through the actual public eleven-executable bundle, not imported or pre-created by Go. Source commit `f1683f448a642800d12c340a6eb839ec503ac3a8`; Blood 0.0.26 and Clang 19, Linux x86-64. Git 2.56.1 and the separately qualified five-patch Go control (base `b27e8fbd38d37e4f79c57dc45133321165f36f6e`, exact binary and all native helper SHA-256s in JSON). The Go control is the large-file ROCK, durability, read-forest, pack-proof, and graph-stream variant, not a newer restore or packed-reader candidate.

## Timed medians (seconds)

| Operation | Git | Optimized Go | Native Blood |
|---|---:|---:|---:|
| Init | .005849 | .022279 | .010763 |
| Initial add + commit pair | .492676 | 1.377421 | 3.373590 |
| Repeat add + commit pair | .572582 | 1.207794 | 11.093645 |
| Dirty status | .051326 | .131123 | 1.476721 |
| Clean status | .003115 | .181718 | 1.629538 |
| Restore one dirty byte in the existing 16 MiB asset | .067945 | 3.242552 | 6.193934 |
| Full fsck | .355009 | .714463 | Unsupported |
| HEAD graph only | Not measured | Not measured | .244259 |

Three independent fresh histories per implementation, deterministic randomized serialized trial order. Initial operations and restore n=3; repeat operations n=12 correlated observations (four successive edits in each of three histories). Pair medians are calculated from each actual add+commit pair, not summed component medians. All 162 timed operations passed; no timeout, failure, skipped trial, or censored result. Timing includes executable starts and required external intent directory creation; excludes fixture creation/edits, metadata accounting, and verification. No cache eviction or CPU pinning. Operation timeout 120s; trial budget 600s. Raw per-sample times and ranges are in the JSON.

The same seed produces 16,777,216 random bytes + 64 generated Python sources + .pebbleignore (66 selected files). Four later commits each XOR-edit 4096 contiguous asset bytes and append one source line. Restore starts with a dirty byte in the final asset and restores its exact final image. Git uses its clean index; Go uses default current restore; native explicitly restores HEAD. No comparison of native HEAD graph time to full fsck.

## Retained storage

Median apparent bytes; all external mutation intent artifacts counted for Blood. Allocated bytes and exact per-trial breakdown in report.

| Implementation | Before restore | After restore |
|---|---:|---:|
| Git (before GC) | 83,966,920 | 83,966,920 |
| Five-patch Go | 17,446,375 | 17,446,375 |
| Native Blood | 103,657,728 | 137,214,047 |

Untimed default Git GC after verification reduced apparent bytes to 16,859,041 (allocated 16,998,400). Native committed repo alone 17,754,929 apparent bytes (11 raw packs, 17,504,444 data bytes, 249,946 index bytes), but ten retained external exact intents add 85,902,799 bytes. Native additionally retains 33,556,319 bytes in the retired restore archive, which is why post-restore storage increases. No cleanup timing or synthetic deletion. Native does not beat the controls on comparable large-workload speeds or total retained storage in this dataset.

## Correctness

All nine complete histories and restores verified. For each native trial independent bounded raw audit validates catalog/index/pack framing and hashes, 4,295 unique typed objects, graph reachability, ordered manifests and raw checksums, 330 exact historical file images and each typed commit and parent, plus public native history and exact retained stage/commit intent frames (4,252 records initially: 4,096+156 packs; 4,060 each subsequent intent, physical dedup). All 990 native historical file checks passed. The independent auditor is specialized to this generated raw regular-file fixture; it is not a full native fsck. The original stock-Go-qualified five-revision loose fixture provided independent canonical comparison: 4,290 noncommit typed object IDs and actual bytes matched each native history (12,870 comparisons). Commit metadata differs deliberately and is excluded from that comparison. Git and five-patch Go history and restore bytes also independently checked. Prior legacy Go reads of native 16 MiB packed histories timed out and were not rerun; this report does not claim a successful legacy packed fsck. The optional separately qualified newer Go packed reader was not used in this report.

## Reproduce

Use only disposable generated directories. Obtain exact Blood source commit and five-patch control binary, build the public package with the source tree's installer documentation and pinned toolchain. Source hashes are in source-snapshot.json (relative to Blood workspace root). The bundle contains eleven native binaries; use exact names from binary-sha256.txt, relative to directory containing bundle/. The inspection binary was built from an isolated reduced workspace (format/ingest/staging/inspection) with identical source bytes to avoid a non-root Host wiring conflict. Check all source hashes and binaries; no absolute local paths are required by the harness. Run with Python 3 and Git installed:

```sh
python benchmark_native_16m.py --timing --approved-timing --out ./fresh-run \
  --bundle /path/to/native/bundle --go /path/to/five-patch-go \
  --source-snapshot ./source-snapshot.json
python benchmark_native_16m.py --verify-only --out ./fresh-run \
  --bundle /path/to/native/bundle --go /path/to/five-patch-go \
  --source-snapshot ./source-snapshot.json
# Optional independently qualified original Go same-seed loose fixture comparison:
python compare_stock_go.py --native-run ./fresh-run \
  --stock-go-run /path/to/qualified/original-go-run \
  --report ./fresh-run/stock-go-parity.json
python finalize_public_report.py --raw ./fresh-run/report.json \
  --out ./public/report.json --parity ./fresh-run/stock-go-parity.json
```

The timing flag is an explicit acknowledgement of the exclusive timing requirement. Do not run on a real repository. The original report is immutable: publication redacts only the synthetic-run absolute path in command output, derives combined retained-storage accounting and adds the stock-Go parity result. See public/report.json for evidence and provenance. The separate raw audit and stock-Go parity JSONs are unchanged.
