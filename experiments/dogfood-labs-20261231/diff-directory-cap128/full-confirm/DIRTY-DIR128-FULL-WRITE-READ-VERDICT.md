# Full cap128: selected read and real-source write controls

Exact source a5d6fe3, nine-helper SHA manifest c171c9a, direct against guarded 7fc40d5 and stock Git 2.56.1. All 180 selected read samples and 108 real-source public ADD+COMMIT workflows passed exact native typed/physical parity, logical Git staged/history verification, strict Go/native fsck, exact resume, immutable fixture. Fixed 569-file source pin 77068da349306d72fe6d4d7f5c76f50e782b5dec; 4.43 MB. Each row six matched triples, warm same cloud host, no timing overlap. Candidate and Git output semantics differ on reads.

## Selected read controls

| Workload | Guarded ms | Full cap128 ms | Git ms | Paired wall | CPU | Wins vs guarded |
|---|---:|---:|---:|---:|---:|---:|
| long1 clean |7.30|6.62|2.72|0.883|0.826|4/6|
| long1 log |6.77|5.36|3.65|0.831|0.853|4/6|
| long1 pair |9.10|6.95|3.24|0.775|0.752|5/6|
| long1 staged |7.71|6.06|2.54|0.906|0.890|4/6|
| long1 unstaged |8.89|8.26|5.43|0.925|0.931|4/6|
| edit16 clean |15.02|11.47|4.86|0.819|0.864|4/6|
| edit16 log |12.92|11.71|2.74|1.068|1.129|3/6|
| edit16 pair |13.77|12.92|6.10|0.944|0.954|4/6|
| edit16 staged |11.34|11.15|4.64|1.057|1.062|2/6|
| edit16 unstaged |16.44|11.47|4.47|0.759|0.772|4/6|

Both large selected staged and log on 16 MiB modestly regress paired, not universal read improvement. Git remains faster for these selected commands.

## Actual source ADD/COMMIT controls

| Workload | Guarded ms | Full cap128 ms | Git ms | Paired wall | CPU | Wins vs guarded | Paired vs Git | Wins vs Git |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| nested first add |668.9|713.2|166.3|1.049|1.045|3/6|4.416|1/6|
| nested first commit |104.4|105.7|20.7|0.923|0.912|3/6|5.116|0/6|
| nested first total |821.6|834.6|189.6|0.984|1.005|4/6|4.415|0/6|
| nested single add |82.0|86.9|6.6|0.892|0.911|3/6|13.082|0/6|
| nested single commit |34.8|28.7|36.8|0.897|0.904|3/6|0.611|4/6|
| nested single total |111.8|119.2|44.3|0.896|0.907|3/6|2.112|0/6|
| nested all add |683.0|572.4|198.8|0.906|0.909|5/6|3.081|0/6|
| nested all commit |151.3|108.9|42.4|0.834|0.822|4/6|2.322|0/6|
| nested all total |846.4|698.2|232.9|0.932|0.932|4/6|2.983|0/6|
| flat first add |547.0|523.9|165.5|0.983|1.015|3/6|3.104|0/6|
| flat first commit |131.4|137.5|11.2|1.077|1.069|3/6|12.608|0/6|
| flat first total |677.3|643.6|176.8|0.959|0.981|4/6|3.874|0/6|
| flat single add |54.3|55.9|5.7|0.842|0.866|4/6|10.560|0/6|
| flat single commit |26.7|33.1|30.6|1.292|1.138|2/6|0.894|4/6|
| flat single total |85.7|92.8|35.7|1.197|1.126|2/6|2.168|0/6|
| flat all add |551.9|600.5|191.6|0.987|0.985|3/6|3.213|0/6|
| flat all commit |110.6|149.8|25.0|1.300|1.286|0/6|6.432|0/6|
| flat all total |651.5|740.8|219.6|1.075|1.073|2/6|3.396|0/6|

Actual flat all-dirty commit is ~30% slower paired (0/6 wins; CPU +28.6%), and flat single combined workflow +19.7% paired, CPU +12.6%. Other cohorts lean mixed/improved. Git wins every combined actual write pair. ADD dominates current native actual workloads, especially single edit vs Git (at least 10× in this fixture). The full candidate is not a universal win, and should remain an opt-in lab; recommended guarded 7fc40d5 unchanged. Larger write controls still running, preserve separately. Next measure real-source ADD/COMMIT actual libc metadata and pack events to identify hot paths; never confuse instrumentation with elapsed timing.
