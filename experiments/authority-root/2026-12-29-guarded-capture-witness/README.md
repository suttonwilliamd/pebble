# I-F — Guard-scoped capture witness: fewer reads, not a wall-speed win

Isolated native Blood authority-root scratch experiment using the exact
original v1 stage frame, not the I-E compact variant. Each of three existing
guarded capture epochs still obtains two independent complete physical
observations from actual selected named leaves; canonical record and ROCK
boundary/content replay uses retained wire bytes from each fresh round.
All existing exact physical/graph/namespace and prepublication recaptures,
durability, immutable pending and recovery assertions remain. No reliance on
watchers or timestamps alone. The old scheme sampled four times per epoch,
so no assertion of identical detection for every arbitrary transient hostile
edit between observations. Not production/default, general add or migration.

**Correctness:** 252 actual native tests, including original 198 stage+commit
fault/SIGKILL/lineage/wrapper tests, 34 fresh round seam tests (12 stable-mtime
content mutations, 12 actual SIGKILL retries, identity/symlink/ancestor/
hardlink/mode/ignore/deletion/pack/guard and ignored/unselected dirty),
five actual count/byte-bound and duplicate-rich cases, 15 content/ROCK shape
oracle cases. Exact 4,096 canonical records accepted, 4,099 refused; exact
32MiB batch and +1 exercise identical separate physical-limit vs batch-limit
classification, and 33MiB duplicate-rich selected source retained exact
59,574-byte batch. Independent native/Go materialized content and history.

**Actual matched 16MiB diagnostic:** same 4,060-record original PBBATCH and
full v1 frame, exact staged tree/index/commit/root/receipt, 330 historical +
66 staged and 396 final history file hashes; native/frozen Go full fsck.
Selected scene.bin successful libc reads 201,326,592→100,663,296 B (12→6
full observations), anonymous spools 6→0 (206,003,004 read and 103,001,502
written bytes removed). Stage total returned read bytes
1,923,824,770→1,617,155,068 and write bytes120,289,838→17,288,336.
Physical pack read bytes stage1,003,618,122/commit899,160,970 unchanged,
same fsync69/75 and rename5/5. Inclusive logical authority storage unchanged
35,048,031 B. Instrumented wait4 peak RSS stage208,276→230,652 KiB (+10.7%),
commit256,348→256,496 KiB. Counts are successful libc calls, not kernel
trace or physical media traffic. No instrumented latency claim.

**Negative wall-time result:** same-host three randomized matched triplets,
all nine exact independent correctness checks, ordinary actual stage+commit.
Median seconds:

| Operation | ordinary native v2 | original authority | witness authority |
|---|---:|---:|---:|
| Stage | 5.951 | 6.715 | 6.585 |
| Commit | 2.477 | 3.217 | 3.378 |
| Total | 8.427 | 9.932 | 10.080 |

Witness lost all three total pairs against ordinary native v2 (median paired
ratio1.196164x) and two of three against original authority (1.014904x).
Despite fewer read/write bytes, reject wall-speed adoption. Preserve actual
correctness and memory tradeoff; no Git speed or production claim. All raw
trial rows, exact source patches and harnesses in frozen archives.
