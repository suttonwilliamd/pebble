# Query-local verified selected manifest summaries
Isolated DIFF-only candidate on adaptive lazy source 1869b20 (code b18291c), 216 real exact timing observations, 26 large actual differential policy groups PASS including actual pack payload mutation after pread in both lanes, both refuse without stdout and only injected pack changed, then full fsck after restoration. 8 separate actual instrumented diagnostics. Every selected unique manifest wire is authenticated and decoded via exact header/address, original logical per-reference budget and independent final rehash retained. No unrelated payload read, no persistent cache. Original qualified guarded branch remains 7fc40d5; direct comparison and full-source qualification pending.

|Workload|Adaptive prior ms|Batch candidate ms|Git ms|paired candidate/prior wall|paired CPU|wins vs prior|paired candidate/Git wall|wins vs Git|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|Flat clean all-cohort|46.50|41.68|55.46|.790|.764|8/9|.752|8/9|
|Flat all dirty|93.37|80.13|87.37|.889|.887|6/9|.957|5/9|
|Nested clean all-cohort|51.60|42.34|44.83|.954|.953|5/9|.913|5/9|
|Nested all dirty|125.11|96.33|64.62|.957|.950|6/9|1.360|2/9|
|Flat clean single-cohort|40.51|31.87|60.13|.790|.789|7/9|.530|8/9|
|Flat single dirty|39.42|36.88|46.69|.937|.931|5/9|.697|7/9|
|Nested clean single-cohort|46.46|52.90|45.23|1.124|1.130|3/9|1.134|3/9|
|Nested single dirty|56.87|41.62|64.10|.703|.701|6/9|.617|7/9|

Both layouts actual clean pack openat 1009→10, pread 2840→841, dirty4009→3010 and pread10840→8841. Flat dirty reaches near Git in these paired observations; nested dirty and nested clean control still not assured. Actual libc calls, not physical IO. Hold until direct baseline and stronger controls. Review logical budget prior to grouped allocation, especially oversized selected manifests, before full qualification.
