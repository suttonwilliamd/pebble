# Authority-root selected stage and commit: correctness milestone, speed loss

**I-C** constructs an actual native Blood commit from the immutable staged root
published by I-B from real selected worktree paths. No precomputed v2 staged
capture is used as authority. The bounded synthetic scratch workflow supports
explicit selected edits, additions and deletion, restricted root ignore policy,
separate immutable stage and commit pending/receipt lineage, with independent
v2/Go oracle projections. It is not full general-purpose add or repository
migration. The stage frame remains byte- and inode-identical through commit.
Late dirty selected content and recreated deleted paths were excluded.
Actual qualification: 91 full native scratch tests + 5 lineage/guard checks +
14 direct stage-wrapper gates, including real SIGKILL/fault seams, exact
generation transitions, stale/foreign state refusals and recovery reaffirmation.
The 1MiB fixture checked 198 historical file hashes and full 468-object native
and frozen Go fsck. Exact source, tests and reports in the I-C archive.

**I-D** evaluates end-to-end stage+commit on identical default 16MiB sixth-edit
fixtures. Both actual implementations select the same binary and text paths,
keep dirty unselected and ignored files untouched, construct actual staging
from worktree, and commit with identical explicit author/time/message. Setup
and independent verification are outside both timers; stage+commit includes
all ordinary publication and durability operations. Three randomized matched
pairs, no hidden cleanup.

| Median (seconds) | v2 | authority |
|---|---:|---:|
| Stage | 5.682 | 7.304 |
| Commit | 2.792 | 4.348 |
| Total | 8.207 | 11.508 |

All three complete operation pairs lost. Median paired authority/v2 ratio
1.368214 (36.8% slower), stage 1.281964, commit 1.630888. This rejects
end-to-end speed adoption, despite a previous separately scoped H commit-only
win. All six outputs were independently verified: identical 4,060-record
PBBATCH hash, staged index/tree, exact commit ID, 330 historical +66 staged and
396 final historical file hashes, full native/frozen Go fsck 4,303/4,304.
Inclusive logical storage: authority 35,048,031 bytes (17,228,555-byte stage
pending and 4,913-byte commit pending); v2 34,981,222 bytes (repo and external
intents). Both include retained evidence. Exact raw timing/preflight reports
and harness in I-D archive. See result.json for full values and hashes.

This is a genuine architecture experiment on synthetic data, no default,
production format, migration, power-loss, broad workflow or Git speed claim.
No binaries or disposable repositories in archives. Next step: instrument
actual read paths and evaluate a distinct proof-preserving redesign.
