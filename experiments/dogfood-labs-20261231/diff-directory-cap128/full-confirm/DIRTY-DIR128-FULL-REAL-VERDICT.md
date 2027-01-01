# Full cap128 source: direct real-source DIFF and regression gates
Exact cap128 source a5d6fe34fd0e79600141cd9dc3aae69115fcd887; full nine-helper build SHA manifest c171c9a, DIFF 168925d2f71e5415102f0c26c7e1c46025ced24f0c67c5c8f7fbb636b13875e7. Direct paired qualified 7fc40d5 versus complete cap128 candidate versus stock Git 2.56.1, same cloud Linux CPU2. Fixed actual 569-file, 4,426,190-byte source corpus pin 77068da349306d72fe6d4d7f5c76f50e782b5dec. 144 exact timing observations (6 rotated triples each workload), exact native display, raw graph, pack, staged/history integrity and semantic Git context. Native full old/new and Git compact context differ, not exact cross-tool output.
 
| Workload | Qualified median ms | Full cap128 ms | Git ms | Paired candidate/base wall | CPU | Wins vs base | Paired vs Git | Wins vs Git |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Flat clean single cohort |37.50|40.06|78.48|1.113|1.117|2/6|.537|6/6|
| Flat single dirty |45.64|36.20|80.60|.819|.819|4/6|.512|6/6|
| Nested clean single cohort |77.60|53.85|82.93|.641|.637|5/6|.601|5/6|
| Nested single dirty |75.46|67.25|90.98|.871|.873|3/6|.595|4/6|
| Flat clean all cohort |46.66|41.91|96.88|.915|.918|3/6|.420|6/6|
| Flat all dirty |210.17|167.50|135.59|.885|.877|4/6|1.391|1/6|
| Nested clean all cohort |88.25|48.98|91.48|.537|.540|4/6|.565|6/6|
| Nested all dirty |181.34|157.41|120.25|.784|.793|5/6|1.456|1/6|

Unlike earlier full grouped candidate, both layout single dirty and nested all-dirty now show paired improvement vs qualified on actual source. But Git still usually wins all-dirty. Flat clean single cohort +11.3% paired, roughly +2.56ms median. No universal win. All 33 integrated regression groups passed, including 34 full cap policy, 26 manifest policy, 53 SHOW, recovery, hostile, bootstrap and full smoke. Selected read controls ongoing; full rebuilt ADD and COMMIT differ in binary hashes, so must establish actual matched write controls before considering promotion. Recommended guarded 7fc40d5 unchanged. 
