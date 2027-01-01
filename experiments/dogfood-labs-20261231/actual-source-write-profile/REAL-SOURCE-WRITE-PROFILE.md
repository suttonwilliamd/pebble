# Actual source ADD/COMMIT diagnostic baseline (guarded 7fc40d5)

Verified fixed 569-file 4.43 MB source 77068da349306d72fe6d4d7f5c76f50e782b5dec, native guarded helper SHA manifest 7fc40d5. 12 untimed workflows (six workload configurations, separate libc metadata and pack interposers), all exact staged/final raw graph, native and Go fsck, resume and worktree witnesses pass. Actual wrapped successful or attempted libc operations as recorded by each existing interposer; not complete kernel tracing or physical disk bytes. One diagnostic per configuration per wrapper, not timing data. Synthetic-only path name classes are not valid real source classification; aggregate counts and exact pack/index basename counts are valid.

| Layout/selection | Helper | Total opens | fstatat | Total pread | Total read bytes | Pack pread | Pack read bytes | Index pread | Index read bytes | fsync | Write bytes |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| flat single |add|1,190|1,540|11,646|5,813,527|10,822|1,159,266|178|4,363,492|29|106,673|
| flat single |commit|1,274|1,503|9,515|4,307,501|8,683|759,217|200|3,496,880|37|1,692|
| nested single |add|1,226|1,540|11,647|6,231,337|10,823|1,464,539|178|4,363,492|29|154,891|
| nested single |commit|1,274|1,503|9,515|4,468,171|8,683|919,887|200|3,496,880|37|1,692|
| flat first |add|28,897|19,865|24,282|108,239,798|23,496|55,366,421|38|2,363,030|20|14,040,930|
| flat first |commit|6,427|5,411|19,837|31,469,122|19,239|27,942,161|88|3,484,504|28|1,500|
| nested first |add|52,797|19,865|24,283|108,593,272|23,497|55,543,158|38|2,363,030|20|14,105,198|
| nested first |commit|6,427|5,411|19,837|31,549,457|19,239|28,022,496|88|3,484,504|28|1,500|
| flat all |add|29,980|22,096|35,868|99,829,334|34,766|45,664,799|178|6,233,586|29|11,393,862|
| flat all |commit|6,574|5,783|27,659|34,812,276|26,827|28,508,064|200|6,252,808|37|1,692|
| nested all |add|53,880|22,096|35,869|100,311,344|34,767|45,970,072|178|6,233,586|29|11,458,130|
| nested all |commit|6,574|5,783|27,659|34,972,946|26,827|28,668,734|200|6,252,808|37|1,692|

Single file ADD has ~10,822 pack preads and 4.36 MB of index rereads despite one edited file. Source review incremental_scan_pack reads each header independently, allocating a Bytes for every header, and parse_pack_header calls header() to validate type/size but constructs/discards a new 13-byte envelope. Preserve every actual header read, type/bounds and footer/stamp checks; test reusable scratch and shared no-allocation header validation. No unrelated historical payload reads, no skipping proof, no persistent cache or durability changes. First/all ADD nested also has ~24k more opens than flat, consistent with repeated parent walks; another separate possible target. No statement of actual speed until paired trials.
