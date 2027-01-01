# Qualified ordinary revision reads benchmarks — Jan 1 UTC
Exact qualified native experimental b27420b753086f0518b98dd413bdb03b65936d49, restored pinned toolchain and 9 helpers; original code unmodified. Actual paired same-host CPU2 pinned workflows, 50 samples per fixture, five rotating pairs of full log and selected text diff modes. Independent native/raw/optimized Go fsck and logical history outside timing, typed IDs in log and expected selected revision edit markers; exact repeat native and Git output hashes per case. Different patch/log display formats (Pebble whole-side text and committer output, Git compact edit hunks); not byte-equivalent output, identical display workload, or equivalent integrity policy. Ordinary native bytes unchanged, source fixtures frozen. Git may refresh stat-only .git/index even with GIT_OPTIONAL_LOCKS=0; two initial rejected iterations retained, final harness allows only .git/index refresh while exact logical stage/path/mode/OID bytes remain unchanged; no worktree or object change permitted. No qualification or adoption claim.

| Fixture | Verb | Native ms | Git ms | Paired native/Git |
|---|---|---:|---:|---:|
| 1 MiB / 20 revisions | log | 9.062 | 4.028 | 2.710 |
| 1 MiB / 20 revisions | pair | 6.789 | 4.937 | 1.707 |
| 1 MiB / 20 revisions | staged | 8.739 | 3.080 | 2.627 |
| 1 MiB / 20 revisions | unstaged | 13.817 | 3.289 | 4.478 |
| 1 MiB / 20 revisions | clean | 9.549 | 2.929 | 3.129 |
| 16 MiB / 5 revisions | log | 11.741 | 3.725 | 3.689 |
| 16 MiB / 5 revisions | pair | 11.781 | 3.221 | 3.444 |
| 16 MiB / 5 revisions | staged | 16.688 | 2.997 | 5.106 |
| 16 MiB / 5 revisions | unstaged | 9.948 | 3.302 | 2.869 |
| 16 MiB / 5 revisions | clean | 14.361 | 2.954 | 4.093 |

Git faster in all cohort medians; native results now milliseconds rather than seconds for selected text. Next bottleneck ordinary unfiltered many-file diff: per-leaf whole-directory sibling stat/scan twice, plus exact content authentication. Measure on actual 1000-flat/nested fixtures; initial flat control confirms >1.5s. Separate scoped directory proof candidate in progress.
