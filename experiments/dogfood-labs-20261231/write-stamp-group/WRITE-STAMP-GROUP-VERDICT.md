# Grouped parent stamp isolated ADD: actual source results (held)

Exact source 096533429ce9c4d90abfea18d17d640bf02f5fee on guarded7fc40d5. ADD helper changes; COMMIT and all others identical. 14 actual policy groups pass. 108 paired public ADD+COMMIT source workflows, fixed 569 files, 4.43 MB pin 77068da349306d72fe6d4d7f5c76f50e782b5dec; exact native stage/final raw witness, native/Go fsck, Git history and staging, exact intent replay. Six rotated triples per layout/mode, stock Git2.56.1, same cloud host.

| Workload | Guarded median ms | Grouped stamp ms | Git ms | Paired vs guarded elapsed | CPU | Wins vs guarded | Paired vs Git | Wins vs Git |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| nested first add |653.1|638.1|182.4|0.937|0.906|4/6|3.662|0/6|
| nested first commit |111.8|137.0|21.0|0.970|0.963|3/6|6.262|0/6|
| nested first total |785.6|754.9|201.3|0.913|0.887|4/6|4.117|0/6|
| nested all add |685.4|655.6|190.3|0.999|0.997|3/6|3.061|0/6|
| nested all commit |153.8|110.6|44.2|0.764|0.763|5/6|2.573|1/6|
| nested all total |832.7|770.6|248.7|0.925|0.925|5/6|3.007|0/6|
| nested single add |67.6|76.3|6.5|1.151|1.148|3/6|15.596|0/6|
| nested single commit |29.0|30.3|29.5|0.938|0.937|4/6|0.961|3/6|
| nested single total |99.1|107.1|37.1|1.121|1.120|2/6|3.525|0/6|
| flat first add |565.8|479.8|167.2|0.842|0.847|5/6|2.690|0/6|
| flat first commit |107.6|108.7|10.8|0.961|0.968|3/6|8.410|0/6|
| flat first total |681.1|604.5|179.7|0.862|0.871|5/6|3.125|0/6|
| flat all add |572.8|509.3|172.3|0.934|0.940|4/6|3.619|0/6|
| flat all commit |128.9|111.1|37.7|0.945|0.946|3/6|3.126|0/6|
| flat all total |719.3|632.1|208.9|0.982|0.985|3/6|3.296|0/6|
| flat single add |62.3|47.7|6.9|0.729|0.729|4/6|6.890|0/6|
| flat single commit |22.8|27.3|35.3|1.204|1.203|2/6|0.784|5/6|
| flat single total |81.3|86.7|44.5|1.145|1.152|2/6|1.677|0/6|

Nested first ADD modest improvement, nested all essentially unchanged, flat first and all improve. Nested single (+15.1% paired) falls into untouched small-selection branch, indicating possible binary layout/host effects; COMMIT unchanged binary shows actual timing variability. No causal statement about those variations. Combined workload still much slower than Git.

## Actual metadata diagnostics, 4 untimed observations

- nested base: opens 57,143, dot 17,413, fstat 41,289, fstatat 22,096, pread 35,869, pread bytes 82,554,236.
- nested candidate: opens 41,183, dot 13,433, fstat 35,489, fstatat 22,646, pread 35,869, pread bytes 82,554,236.
- flat base: opens 33,243, dot 10,465, fstat 28,513, fstatat 22,096, pread 35,868, pread bytes 82,072,226.
- flat candidate: opens 21,983, dot 4,835, fstat 28,633, fstatat 22,126, pread 35,868, pread bytes 82,072,226.

Logical event counts are actual wrappers, not physical I/O or timing. Grouped stamps reduce duplicated parent walks, but no consistent required target improvement and small-selection timing mixed. Hold as independent experiment, not full qualification. No guarded promotion.
