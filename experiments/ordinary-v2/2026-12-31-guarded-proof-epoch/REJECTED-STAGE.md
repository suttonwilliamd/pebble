# Stage-only broad policy qualification (do not adopt)

Exact same one-path stage-only patch, applied independently over the active Blood baseline with the earlier four-path experimental large-chunk policy (see `large-source-SHA256SUMS`). No commit optimization or rejected ADD-enable patch was applied; candidate and control COMMIT are byte-identical. Both workloads use the same deterministic source fixture and immutable baseline Git objects. The runner checks exact staged index, physical pack/catalog/reference state, historical bytes and complete native + reviewed independent Go fsck. All 12 release histories passed; source fixtures remained unchanged. Three alternating matched pairs per workload, release binaries, CPU exclusive.

| workload | candidate/control median paired ADD wall | ADD CPU | peak RSS | pair wall ratios | wins |
|---|---:|---:|---:|---|---:|
| large16 | +0.44% | +1.07% | +0.003% | 0.757, 1.026, 1.004 | 1/3 |
| large-long1 | +5.63% | +6.15% | unchanged | 1.521, 1.056, 0.752 | 1/3 |

The unchanged COMMIT medians vary by +1.64% and +1.07% wall respectively, consistent with noisy trials. Earlier default16/long1 stage-only gains (-12.13%, -17.05% wall) are not universal. Qualifying physical/canonical/recovery correctness does not establish throughput improvement. Archive this candidate, not recommended for combined/default adoption. The separately qualified commit-only patch is independent and improved all four workloads; no combined-performance claim is made.

Use `run_large_stage.py --case {large16,large-long1} --pairs 3 --report PATH --bundle CANDIDATE_BUNDLE` with the frozen toolchain/source fixtures and exact prior policy baseline. Local machine paths in the harness are parameters from the isolated evidence layout, not public interface. Candidate ADD SHA256 6715eb954c79e05caa79a434095a020cefed4112bf91ba3545b65423170cbfb8; unchanged COMMIT c5a3726071fbd3b56da832e11a8d2541fb561da9b20f4520400ddb906b3ca14b.
