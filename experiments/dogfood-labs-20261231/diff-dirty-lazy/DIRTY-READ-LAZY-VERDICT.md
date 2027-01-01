# Sparse-aware dirty DIFF namespace proof (isolated; hold pending sparse confirmation)
Candidate parent full-read qualification 9ac77c9 source (also excludes unrelated switch and manifest reuse); proof only used when ordered paths >=128 and at least eight actual changed live files have been materialized. First eight use the original exact read. Full original initial and final hash epochs and touched stored-record repin unchanged. Exact isolated DIFF helper rebuilt and baseline 7fc40d5 other helpers copied. 216 actual timings (9 paired triples each clean/dirty layout x all/single edits), 24 policy groups PASS, including actual alias after second opening f0010 during scoped materialization.

|Workload|Base ms|Candidate ms|Git ms|paired candidate/base wall|paired CPU|wins vs base|
|---|---:|---:|---:|---:|---:|---:|
|Flat clean all-cohort|43.06|44.53|47.33|.948|.959|6/9|
|Flat all dirty|313.80|98.26|77.43|.306|.305|9/9|
|Nested clean all-cohort|48.13|46.54|53.42|.935|.943|6/9|
|Nested all dirty|125.34|92.83|82.16|.841|.844|6/9|
|Flat clean single-cohort|41.57|51.94|47.99|1.339|1.329|3/9|
|Flat single dirty|60.74|50.15|50.12|.917|.910|6/9|
|Nested clean single-cohort|55.77|50.73|43.95|.910|.904|5/9|
|Nested single dirty|41.54|45.51|54.04|1.142|1.142|1/9|

Flat single dirty prior 1.557 paired regression removed in this run; significant variability remains for clean and nested sparse. Git still faster in six of nine flat all-dirty pairs and seven of nine nested. Don't call a universal gain. Confirm sparse with more paired samples and inspect actual call counts; hold promotion until all controls are established. No default change.
