# Bounded header read-ahead: actual source writes and I/O (held)

Exact source ec2aae6a279e9cd2592ce3304f7567b05e03cdb3 on guarded7fc40d5; isolated ADD/COMMIT, rest unchanged. 32 actual dense framing/mutation and unchanged unselected payload acceptance cases. 108 matched actual source ADD+COMMIT workflows, fixed 569-file/4.43MB pin 77068da349306d72fe6d4d7f5c76f50e782b5dec. Six rotated triples per layout/mode, Git2.56.1, same host, exact native staged/final physical bytes, raw/native/Go fsck, exact Git history, intent retries and unchanged worktree.

| Workload | Guarded median ms | Window median ms | Git ms | Paired candidate/guarded elapsed | CPU | Wins vs guarded | Paired vs Git | Wins vs Git |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| nested single add |67.5|81.6|7.2|1.125|1.098|2/6|11.821|0/6|
| nested single commit |29.3|22.5|38.1|0.823|0.815|5/6|0.589|5/6|
| nested single total |96.3|106.2|45.4|1.048|1.025|2/6|2.331|0/6|
| nested first add |685.8|637.8|228.2|0.935|0.938|4/6|2.540|0/6|
| nested first commit |126.0|112.4|24.1|1.126|1.107|2/6|4.975|0/6|
| nested first total |791.6|747.9|247.3|0.921|0.919|4/6|2.881|0/6|
| nested all add |692.9|636.6|172.1|0.956|0.963|3/6|4.086|0/6|
| nested all commit |120.6|111.7|41.0|0.875|0.894|4/6|2.983|0/6|
| nested all total |869.4|745.7|211.6|0.940|0.944|3/6|3.906|0/6|
| flat single add |47.2|74.6|5.5|1.520|1.528|0/6|16.182|0/6|
| flat single commit |22.9|17.7|32.5|0.882|0.886|4/6|0.577|6/6|
| flat single total |71.2|94.9|38.2|1.254|1.261|0/6|2.362|0/6|
| flat first add |556.4|546.6|175.5|0.997|1.008|3/6|3.083|0/6|
| flat first commit |128.5|104.5|16.8|0.745|0.746|4/6|7.733|0/6|
| flat first total |735.1|662.2|199.3|0.906|0.922|5/6|3.397|0/6|
| flat all add |665.9|559.2|205.6|0.803|0.801|4/6|2.694|0/6|
| flat all commit |133.8|128.8|29.1|0.892|0.876|5/6|4.948|0/6|
| flat all total |797.5|675.9|229.9|0.829|0.828|4/6|2.950|0/6|

Actual all-edits flat paired ADD .803, COMMIT .892, total .829. Nested all total .940. But flat single ADD paired1.520/CPU1.528, 0/6 wins; nested single ADD1.125/1.098. Combined flat single +25.4% paired wall; nested +4.8%. No universal win, hold candidate.

## Actual I/O diagnostic tradeoff (8 untimed actual runs)

| Selection/helper | Guarded pack pread | Window pack pread | Guarded pack bytes | Window pack bytes | Total pread guarded→window | Total read bytes guarded→window |
|---|---:|---:|---:|---:|---:|---:|
| single add |10,823|5,293|1,464,539|2,179,309|11,647→6,117|6,231,337→6,946,107|
| single commit |8,683|4,259|919,887|1,491,703|9,515→5,091|4,468,171→5,039,987|
| all add |34,767|27,029|45,970,072|46,954,766|35,869→28,131|100,311,344→101,296,038|
| all commit |26,827|17,987|28,668,734|29,780,398|27,659→18,819|34,972,946→36,084,610|

Actual nested single ADD pack preads reduced 51.1% but pack bytes +48.8%; single COMMIT pack preads −50.9%, bytes +62.2%. All-dirty total bytes grow <4%; no claim about physical disk I/O or cold-cache performance. All header, selected-payload proof, footer, pin and durability obligations retained. More bytes read incidentally, not authenticated or interpreted, and not a candidate for ordinary/default use. A narrow follow-up could scope the window only to explicitly bulk ADD append/open, leaving sparse/recovery/other commands on original exact scan. No manufacturing universal speed claim.
