# Sealed snapshot experiment: interim confirmation (2027-01-01)
Status: explicit opt-in laboratory command only. Not a default change, migration, or release. Qualified baseline remains b27420b753086f0518b98dd413bdb03b65936d49. Source under test: 7eeaf24b7ef6546fc68178e68aa94d01ac276937, tree 2beb87a8433a9fba85cdd1ef4b18ad94945de02e. Stock Git is still faster.

## Semantics
`fast-add-snapshot-lab` is fresh, selected-file ADD (v2, no deletes), keeping both initial captures and pre/post-durable intent worktree stamp checks. In the same process, once the snapshot is sealed, the immutable captured bytes may be staged even if the live file changes afterwards. The later change remains dirty. Ordinary add and strict cross-process resume retain their original behavior. The 8 initial policy tests explicitly compare these behaviors, including tampered intent refusal, not equal concurrency semantics. Repository authentication, typed identity, graph checks, pack proofs, CAS and durability are retained.

## Completed qualification and evidence
All 598 original **default/strict** test groups passed (17 v1 summary lines, 8 v2 summary lines, 52 checkout, 35 legacy checkout and 54 restore groups). This verifies the unchanged default path, not 598 explicit lab exercises.

Independent confirmation: nine matched triples each, on CPU 2 on the same Linux host; 81 verified stable-worktree workflows, outside-timing audits, exact staged/committed files and typed history. Figures are median ADD+COMMIT milliseconds, paired ratio is median per-pair explicit/bounded wall-time.

| Workload | Bounded baseline | Explicit lab | Git | Paired ratio |
|---|---:|---:|---:|---:|
| Existing 1000-file flat, single edit | 54.6 | 49.4 | 20.5 | 0.8900 |
| Existing 1000-file flat, all edited | 232.6 | 142.0 | 68.1 | 0.6283 |
| First 1000-file flat | 157.3 | 116.5 | 45.1 | 0.7527 |
| First 16 MiB + 65 other files (six matched triples, native workflow helpers) | 1467.2 | 1234.5 | 580.1 | 0.8362 |

The first16 report and harness were adapted from an earlier ROCK split experiment; the JSON scope string and a few comments/assertion labels are inherited stale text. The actual measured lanes, dispatch, and exact identities are unequivocal: baseline bounded native helpers, candidate explicit snapshot native helpers, stock Git. See command() and add_helper() in the archived script. The lab does not change ROCK. Raw results preserved unmodified.

Remaining: complete edit16 and long1 timing cohorts, then explicit process-kill recovery against independent raw/native/Go audit and unchanged-worktree strict resume. No adoption decision before those gates. Measurements are Linux synthetic/disposable workloads; not Windows, real power loss, or real project migration.
