# Ancestor directory proof: actual source write results (held)

Exact source 048fe3b1114032955b53bd72d5f6e0b6f4d3bce0 on guarded7fc40d5, isolated ADD helper changed and COMMIT/rest identical. 16 actual ancestor policy gates pass. 108 actual matched public ADD+COMMIT workflows, 569 tracked source files 4.43 MB, fixed 77068da349306d72fe6d4d7f5c76f50e782b5dec. Six triples same host per layout/mode, Git 2.56.1, exact native stage/final byte witnesses, raw/native/Go fsck, Git staged/history, replay and untouched worktree.

| Workload | Guarded median ms | Ancestor proof ms | Git ms | Paired candidate/guarded elapsed | CPU | Wins vs guarded | Paired vs Git | Wins vs Git |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| nested first add |698.3|694.5|204.6|0.974|0.973|4/6|3.200|0/6|
| nested first commit |118.5|98.6|18.4|0.912|0.906|4/6|5.115|0/6|
| nested first total |897.7|799.6|221.7|0.873|0.874|4/6|3.391|0/6|
| nested all add |638.0|725.1|193.4|1.058|1.063|2/6|3.089|0/6|
| nested all commit |122.9|108.1|27.1|0.914|0.896|5/6|4.260|0/6|
| nested all total |747.7|837.8|220.5|1.036|1.036|2/6|2.983|0/6|
| nested single add |82.0|84.1|7.1|0.968|0.962|3/6|9.089|0/6|
| nested single commit |28.5|23.3|32.0|0.867|0.864|4/6|0.736|5/6|
| nested single total |114.5|109.7|40.6|0.890|0.884|3/6|2.214|0/6|
| flat first add |579.8|499.1|202.1|0.898|0.890|4/6|2.501|0/6|
| flat first commit |115.0|107.3|13.7|0.960|0.975|3/6|7.492|0/6|
| flat first total |677.2|601.9|215.2|0.910|0.906|4/6|2.862|0/6|
| flat all add |544.2|519.5|184.5|1.009|1.010|3/6|3.006|0/6|
| flat all commit |116.9|125.3|26.2|1.087|1.086|2/6|4.514|1/6|
| flat all total |650.1|622.2|220.4|0.989|0.990|4/6|3.131|0/6|
| flat single add |50.1|53.3|5.5|1.027|0.991|2/6|7.921|0/6|
| flat single commit |24.2|22.3|33.6|0.941|0.958|3/6|0.610|5/6|
| flat single total |73.3|77.6|40.2|0.993|0.997|3/6|1.822|1/6|

Nested first ADD paired .974 wall/.973 CPU, four of six; nested all 1.058/1.063, two of six. Flat first .898, flat all 1.009, sparse ADD mixed. COMMIT unchanged binary: commit timing differences demonstrate host variability; do not attribute to scoped ancestor proof. Exact metadata diagnostics saw nested dot opens17,413→10,349 (-7,064), but fstat41,289→49,793 (+8,504); flat dot10,465→8,201 and fstat28,513→30,821. Actual read/pread counts/bytes and fstatat unchanged both layouts. Fewer scans but substituted stat calls, no consistent target improvement. Hold isolated source, no full build or guarded promotion.
