# First bounded native Blood workflow benchmark — verified

Integrated Blood source commit **ec469aac7afb30e5cdcfb4355dc68153bb586d44**, original Go **b27e8fbd38d37e4f79c57dc45133321165f36f6e**, git version 2.56.1. Linux x86_64, same host, 3 randomized fresh paired trials (one trial per tool, five revisions per repository), bounded synthetic regular-file scope only. No live user repositories or production branches changed.

## Dataset and measured workflow

1,048,576 bytes deterministic binary asset (seed 20261228); 64 generated source-like files plus identical preexisting selected .pebbleignore. 66 explicit leaves initially; four deterministic 4096-byte localized edits + one appended source line, same two selected files per repeat operation. Original stock ROCK 512–8192/window48 for both Pebble implementations. Native Blood raw-packed backend versus original Go loose; different algorithms/physical layout, not a pure language performance comparison.

Read-only **separate** preflight passed: 445 distinct records, 1,130,114 bytes; actual stage record counts across each workflow: 445, 253, 253, 252, 253. All below 4096/64MiB caps. No prepublished commit, stage, or marker on any timed repository. The 1 MiB workload is distinct from and does not replace earlier 16 MiB previews.

Native add measured total includes external intent directory creation, stage capability logic, capture, durable bundle, pack publication and guarded index. Native commit measured total includes intent wire producer, Python framing/write of one-record input, native pack append, guarded prepared-index/ref CAS and neutral cleanup. Native process startup and adapter overhead included; Git and Go full staged-only CLI each. No native restore/status/merge/remote/GC timing. File edits, fixture generation, storage accounting, and all correctness work outside timers.

| Median operation | Git | Original Go Pebble | Native Blood Pebble |
|---|---:|---:|---:|
| Init | 0.00455s | 0.01711s | 0.00837s |
| Initial add | 0.04348s | 0.87939s | 0.12786s |
| Initial commit | 0.01280s | 0.85726s | 0.09537s |
| Initial add + commit | 0.05370s | 1.73666s | 0.22322s |
| Repeat add | 0.03248s | 0.97129s | 0.32156s |
| Repeat commit | 0.01188s | 0.99444s | 0.26450s |
| Repeat add + commit | 0.04434s | 1.93615s | 0.59290s |

On this workload, native Blood was 7.78x faster than original Go on initial add + commit and 3.27x faster on repeat combined operation. Git remained faster on every measured median: repeat combined native Blood was 13.37x slower. Workload-specific observed ratios only, not language-level or universal performance claims. No comparison against optimized Go on this bounded workload.

Sample ranges (no overlap in this run):
- Initial combined: Blood 0.20397–0.49901s, Go 1.46012–2.12186s, Git 0.04762–0.06176s.
- Repeat combined (12 samples/tool): Blood 0.41697–0.83353s, Go 1.75712–2.30510s, Git 0.03831–0.05338s.

### Native commit phase medians

| Subphase | Initial | Repeat |
|---|---:|---:|
| Intent wire producer | 0.021429s | 0.060848s |
| Python frame + write | 0.000245s | 0.000204s |
| Native packed append | 0.010525s | 0.013752s |
| Guarded commit writer | 0.060500s | 0.185505s |

Subphase medians are calculated independently and need not add to the complete median. Python adapter is negligible here; repeated guarded graph validation and native add dominate the current prototype. An integrated executable alone does not remove cryptographic or durability work.

## Storage (not hidden external recovery/transport artifacts)

| Median bytes | Git loose metadata | Go loose metadata | Blood raw-packed metadata |
|---|---:|---:|---:|
| Repository logical | 5,299,788 | 1,279,571 | 1,335,135 |
| Repository allocated | 6,090,752 | 3,108,864 | 1,429,504 |
| External intent + batch logical | 0 | 0 | 5,450,564 |
| External intent + batch allocated | 0 | 0 | 5,529,600 |

Native external artifacts are retained by the present prototype and not included in repository metadata. Report them separately; combined raw storage is not a blanket Blood storage win. No GC benchmark or Git post-gc comparison on this run.

## Correctness gates

- All nine fresh repositories completed five actual commits. Historical old-Go CLI read checks: Blood 30, Go 30; Git actual reader 30. The expected asset/source SHA256 matched in every revision. Final working trees exact, remaining unmodified source and selected config checked.
- Original unchanged Go reader reported clean status and fsck on all six native Blood/original Go repositories; Blood reader independently verified exact native history and head graph for all three. Git clean status and full fsck passed in all three. Neutral Pebble index checked after every completed workflow.
- All 3 Go/Blood pairs matched 495 distinct noncommit typed IDs and exact canonical record wire SHA hashes each (1485 total); raw Blood physical pack framing/name/footer and each typed record independently checked, no loose copies. Commit IDs excluded across Go/Blood because wall-clock Go vs explicit deterministic native timestamp. Native writer acknowledgements exactly match intent hashes and verified native history.
- Every staged transport bundle and prepublished commit object batch was independently parsed and hashes checked; cross-interop and full read checks were outside timing. No native status/restore benchmark.

Untimed qualification wall: 360.2s; stock Go reader of raw packs can be much slower because it repeatedly rescans pack files. This is not a timed workflow comparison.

Exact command/reproduction instructions: README.md. Raw samples, per-binary SHA256, dataset hash, exact phase counts and verification results: runs/native-1m/report.json. The prior larger preview remains a separate experiment. These are Linux synthetic prototype results, not a production migration/safety or cross-platform claim.
