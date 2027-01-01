# Full rebuild selected read and ordinary small-file write controls
Full nine-helper candidate fd6bf8e; 180 actual selected read/log samples, 36 actual public ADD+COMMIT existing-file workflows; paired on same host pinned CPU2, exact native output, independent raw/native/Go checks, same source and exact stage/history. Candidate codegen may differ in unrelated helpers despite shared source change; measure rather than infer equivalence. Git compact display differs from native whole side. 
   
| Workload | Baseline ms | Candidate ms | Git ms | Paired candidate/base wall | Paired CPU |
|---|---:|---:|---:|---:|---:|
| long1 log | 5.449 | 6.764 | 3.442 | 0.9562 | 1.0998 |
| long1 pair | 5.439 | 8.533 | 2.799 | 1.2726 | 1.3772 |
| long1 staged | 9.073 | 8.023 | 3.416 | 0.9897 | 0.8957 |
| long1 unstaged | 8.001 | 10.738 | 2.912 | 1.0769 | 0.9221 |
| long1 clean | 9.462 | 11.562 | 2.950 | 1.0392 | 1.0872 |
| edit16 log | 10.515 | 9.692 | 2.980 | 1.0267 | 1.0345 |
| edit16 pair | 11.886 | 10.558 | 3.618 | 1.0910 | 1.0877 |
| edit16 staged | 8.621 | 9.119 | 3.637 | 1.2044 | 1.2039 |
| edit16 unstaged | 12.193 | 11.064 | 2.397 | 1.0098 | 0.9792 |
| edit16 clean | 11.654 | 11.606 | 2.315 | 1.1675 | 1.1814 |
| 1000 flat single existing ADD+COMMIT | 104.857 | 78.049 | 37.028 | 0.7481 | 0.7563 |
| 1000 flat all existing ADD+COMMIT | 313.993 | 329.872 | 93.409 | 1.0309 | 1.0289 |

Selected worktree diff paired wall +1–17%, little absolute latency (typically sub-12ms); single selected immutable pair in long1 +27% wall/+38% CPU, does not execute changed worktree scanner; 16 MiB staged +20%. Do not declare all read cohorts improved. Flat single-file edit ADD+COMMIT faster, all-file existing paired median +3.1% wall/+2.9% CPU, high run-to-run variability (three of six candidate wins). No significant general write win or robust many-file write regression established. Large public write controls still underway.
