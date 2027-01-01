# Header scratch isolated ADD/COMMIT: actual source results, held

Source b0605f50ea46e68ef622290188a8f6c602c39b64 on guarded7fc40d5, exact isolated ADD and COMMIT helpers only, same host Git2.56.1. 18 actual framing/mid-header mutation cases and 79 hostile/recovery checks across five groups pass. 108 actual public ADD+COMMIT workflows with fixed 569-file/4.43MB source pin 77068da349306d72fe6d4d7f5c76f50e782b5dec; same exact staged/final native witnesses, raw/native/Go fsck, Git staged/history, intent replay, preserved worktree. Same host six rotated triples per layout/mode. Diagnostic controls ongoing; no full build/promotion.

| Workload | Guarded median ms | Isolated scratch ms | Git ms | Paired vs guarded elapsed | CPU | Wins vs guarded | Paired vs Git | Wins vs Git |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| nested single add |108.7|75.5|6.9|0.689|0.698|4/6|12.175|0/6|
| nested single commit |34.3|34.2|37.9|0.988|0.992|4/6|0.797|4/6|
| nested single total |136.9|118.4|45.5|0.866|0.871|4/6|2.648|0/6|
| nested first add |552.2|681.7|179.4|1.209|1.209|0/6|3.949|0/6|
| nested first commit |104.8|115.4|21.5|1.022|1.024|3/6|5.350|0/6|
| nested first total |652.3|797.1|207.0|1.213|1.204|1/6|4.167|0/6|
| nested all add |665.0|612.8|204.0|0.981|0.980|3/6|2.806|0/6|
| nested all commit |110.1|108.6|47.8|0.985|0.984|3/6|2.263|0/6|
| nested all total |774.7|725.6|243.9|0.956|0.957|4/6|2.772|0/6|
| flat single add |45.3|44.0|4.4|0.970|0.987|4/6|8.720|0/6|
| flat single commit |23.2|27.7|34.2|0.892|0.888|3/6|1.079|2/6|
| flat single total |68.3|74.6|38.5|0.924|0.977|4/6|2.206|2/6|
| flat first add |623.2|515.0|238.4|0.767|0.764|4/6|2.227|0/6|
| flat first commit |97.7|110.6|15.5|0.971|0.976|3/6|6.962|0/6|
| flat first total |728.2|621.8|256.5|0.792|0.782|4/6|2.551|0/6|
| flat all add |623.4|628.6|168.7|0.948|0.963|3/6|3.660|0/6|
| flat all commit |125.1|174.7|38.6|1.384|1.358|1/6|4.675|0/6|
| flat all total |743.4|796.9|211.0|1.036|1.027|3/6|3.543|0/6|

Nested first ADD 0/6 wins, paired +20.9% elapsed and CPU, total +21.3%; flat first and nested single improve. Other lanes mixed, no broad win. Git faster in all combined writes. Exact logical pread/bytes controls pending; code layout/allocator effects not inferred from this run alone. Hold this lab, no guarded promotion. Target measured nested ancestor scans separately, not combined with this source.
