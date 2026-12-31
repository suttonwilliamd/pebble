# Neutral 16MiB extension: initial large regression did not persist; modest historical overhead remains

The six additional balanced alternating pairs per mode reused exact source template, same full rebuilt candidate and feature-only control, same physical I/O profiler separately. 24 uninstrumented +4 diagnostic operations all passed exact selected target, untouched staged/other worktree/metadata, retained dirty original/backup, no active journal. Combined initial/current 16MiB n9 per mode, plus n3 each smaller control. No new source, binaries, or workload tuning.

| mode | cohort | median paired wall change | median paired CPU change | faster pairs |
|---|---|---:|---:|---:|
| HEAD | n=6 extension | -29.07% | -27.91% | 4/6 |
| HEAD | n=9 pooled | -8.66% | -9.71% | 5/9 |
| historical exact | n=6 extension | +2.38% | +1.89% | 2/6 |
| historical exact | n=9 pooled | +3.25% | +3.97% | 2/9 |

HEAD pooled paired wall ratios 0.913, 1.620, 1.305, .579, 2.000, .679, .546, .740, 1.231; CPU .903, 1.591, 1.320, .562, 2.019, .688, .545, .753, 1.253. Historical pooled paired wall ratios 1.027, 1.344, 1.142, .960, 1.035, 1.082, 1.015, .914, 1.032; CPU 1.040, 1.340, 1.147, .964, 1.041, 1.087, 1.001, .906, 1.037.

Both diagnostic cohorts exact invariant pack bytes / opens / fsync: neutral HEAD 349,972,867 / 8,616 /20; neutral historical 1,056,989,674 /123,724 /20. Exact same target and retained preimage and source metadata each trial. Source inspection: the new admission function reads marker/index once before existing capture, then returns None for neutral; `capture_physical` and ordinary snapshot/prepared selection/checkpoint logic proceed unchanged for neutral. No extra graph, pack reads or durability changes in neutral mode. Shared source export and rebuilt nested worker/dispatcher/inspector can nonetheless change codegen layout; ordinary timing variability is substantial. No evidence of persistent large HEAD slowdown. Small directional historical +3–4% cannot conclusively be separated from layout/host variance, especially with only 2/9 historical wins. Do not report universal speed gain or exact no-regression. Separately measured staged named recovery improves ~3x, still loses to stock Git same-contract recovery. Independent reviewer may accept narrowly measured staged gain with documented modest historical control difference, or isolate exact existing neutral worker before adoption. No additional tests/builds/push by worker; final CPU released.
