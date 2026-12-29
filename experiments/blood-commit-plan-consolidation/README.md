# Same-phase commit inspection consolidation

Source baseline `39ecbb22f6285234f92ca82ef73335130e987ebf`, Linux, Blood 0.0.26 / Clang 19. The exact repeated commit workflow included redundant initial staging inspections: both resume_exact and guarded Exact already inspected the stage, current_plan repeated the inspection, and plan/resume then repeated it again. Pass the already fresh snapshot within each same phase, retain independent final unchanged inspection, exact state/index canonical hash binding, base/next record reads, bundle binding, all original physical equality and publication/durability checkpoints. No cross-phase or persistent proof cache. Existing read-only planner and writer wrappers still get a fresh initial inspection. No change to Go implementation, wire formats or default policy.

## Paired real native repeated commit, identical disposable 16 MiB staged sixth revision

| Independent group | Baseline median | Candidate median | Faster pairs |
|---|---:|---:|---:|
| Initial, three matched pairs | 4.783950 s | 3.495785 s | 3/3 |
| Confirmation, seven matched pairs | 4.997859 s | 3.797350 s | 7/7 |

Confirmation medians 24.0% lower wall time, 30.6% lower user CPU; median paired wall ratio 0.738. Initial paired ratio 0.906 (baseline outlier). Each timed actual command includes external intent creation and all required phases. Fresh identical staged clones, balanced randomized serial order, verification outside timed interval. Exact full metadata, commit ID, 32 file and 6 directory acknowledgement syncs, 396 independent historical file hashes/trial (7,920 total across 20 trials), frozen optimized Go and native fsck passed. Same observed physical semantics; no claim Git was beaten or this is whole-workflow speedup. RSS is contaminated by fork-parent high-water marks, hence no standalone memory conclusion.

Separate actual libc diagnostic on the same stage: pack bytes 2,160,978,872 -> 1,546,530,044 (-28.4%); preads 76,029 -> 51,165; opens 21,182 -> 14,134. Pack and directory fsync counts unchanged at 23 and 10. Both diagnostic histories verified. Wrapped events are not physical block-device reads or timings.

## Qualification

26 focused actual adversarial/resume scenarios, 44/44 native public CLI scenarios, 18 standalone intent repositories exact Go constructor/bytes, 41 guarded commit transactions with Go recovery. Native CI 86/86 actual definitions, 37 workspace members and 33 release roots, codec 164/164, 1,204 canonical receipt oracle checks, 37 repository init and 42 durability scenarios. Only three release roots differ (commitintent, commitwriter and native commit); all others identical. Exact release native commit SHA256 debc23541976b3a5c1e1fca324bc72c4a46d6fd35582e7a2a24100c2486785b4 matches timed candidate. Candidate tested with unchanged large-policy helper in both bundles; the implementation is independent of chunk policy. Same harness as the previous single-root commit proof experiment (confirm_pairs.py and profile_pair.py; exact stage fixture from preceding benchmark). Results contain raw samples, commands' outputs, metadata fingerprints, independent audit and exact binary hashes. No live user repository touched.
