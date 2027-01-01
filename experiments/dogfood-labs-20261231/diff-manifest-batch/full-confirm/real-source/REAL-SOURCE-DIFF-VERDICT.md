# Actual source corpus DIFF, full candidate versus qualified and Git
Fixed Pebble source `77068da349306d72fe6d4d7f5c76f50e782b5dec`, 569 tracked regular text files, 4,426,190 bytes, verified Git blob and SHA for every included file (manifest in raw reports). Actual source hierarchy or flattened filename layout, same file bytes; one median-size edited file or every file appended with an extra line. Native full old/new output exact; stock Git compact context output equivalent change but different bytes, plus exact staged/historical semantic witness. CPU2 warm local Linux, 6 rotated triples per layout/edit-mode/kind, 144 actual timings, independent complete raw graph+physical verified, strict Go/native fsck, Git fsck/index/history. Baseline 7fc40d5; full candidate exact source a75f949. First harness failure preserved in earlier evidence; corrected run passed, no test outcome hidden.

|Workload|Base median ms|Full candidate ms|Git median ms|Paired candidate/base wall|CPU|Wins vs base|Paired candidate/Git wall|Wins vs Git|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|flat clean (single cohort)|42.59|43.08|78.01|1.012|.938|2/6|.541|6/6|
|flat single edited|35.36|40.88|94.48|1.248|1.242|2/6|.457|5/6|
|nested clean (single cohort)|72.15|71.57|96.42|.970|.967|4/6|.760|4/6|
|nested single edited|84.98|69.42|92.63|.909|.909|4/6|.703|6/6|
|flat clean (all cohort)|46.20|55.96|83.87|1.043|1.063|2/6|.655|5/6|
|flat all edited|193.44|131.83|181.82|.688|.684|5/6|.831|5/6|
|nested clean (all cohort)|80.99|82.57|87.30|1.120|1.120|3/6|.883|4/6|
|nested all edited|263.52|286.23|164.24|1.082|1.081|3/6|1.813|1/6|

Actual native vs Git display payload sizes: flat single11,269 vs305 bytes; nested single11,320 vs373; flat all9,126,196 vs210,978; nested all9,174,397 vs275,246. Different display semantics, no claim Git equals exact full-file output, no transfer across different paired runs. Candidate wins several real-world-like comparisons against both Git and prior, but flat single regresses relative prior and nested all remains slower, so full candidate remains optional separate experimental build rather than a default change. Guarded recommended branch remains 7fc40d5 until further targeted improvements justify promotion. Next profile actual source nested directory and immutable materialization; don't weaken safety or omit actual output to manufacture speed.
