# Blood repeat add: same-checkpoint resume planning (untimed qualification)

Exact common native source f0560f189c93876256f3fd608f11a82c601b1056, tree 6ac079e262185ee5a6fa77e5ed6ffb3547c4c954, both variants with the already-qualified 4-file opt-in large ROCK policy. No branch or default-policy change. `large-policy.patch` is the exact applied patch with repository paths. `checkpoint.patch` changes only add-workflow/main.blood, stage-transport/main.blood, staging/main.blood. These three sources are otherwise exact frozen base. The add-workflow resume `candidate_matches` used a full `staging.inspect`, then transport repeated that same initial inspection before planning. One strictly verified initial snapshot now checks expected symbolic HEAD/current, prior/installed index fingerprint and exact advertised marker, then enters the existing private planning code. There is no caller-supplied Snapshot, persistent/cross-checkpoint cache, new wire format, or durability change. Installed retry still skips recapture and passes through full guarded stage verification. Pending intent retains exact post-plan snapshot, fresh working content capture and exact post-recapture snapshot, full batch+sidecar equality, and all independent stage writer revalidations/fault boundaries. No mutation occurs between the original adjacent same checkpoint inspections. Any later detected changes still refuse.

Blood 0.0.26 / Linux Clang 19 release builds pass, full workspace typecheck and focused native test 36/36 pass, lint existing reconciliation advice only. Release binary SHA256 baseline e2ab2df7db3b41824335918459ffc366272f804d5ca5185499289702e17b4541, candidate 98edf5e17e5e1e60c1bc0ce2c76a4accc75bb4a2693a89d399c3bc505270a5c1. Both original external integration suites 59/59, with original Go used only as compatibility oracle. Additional two-variant 16/16 mutation/forgery tests: same-size working bytes restored mtime, executable mode, capability marker, valid moved HEAD, competing index, same-size corrupt raw pack, rehashed forged batch all refused with source and intent unchanged; installed retry preserved later uncommitted edits and original staged state.

One actual public sixth add of identical 4 KiB localized corruption on independent copies of a previously independently qualified 16 MiB five-revision **large-policy native packed** history. All other launcher bundle binaries identical (hashes in profile report). Exactly identical resulting metadata, index, pack bytes, working content, full original sidecar and batch (1024 and 16,800,296 bytes), 4 new/203 reused pack records, adopted Go compatibility oracle fsck verified 441 stored objects and all references separately. Root-bound outer PBADD differs by fixture identity, as designed; canonical inner bytes match. No content or store representation change.

| Actual wrapped I/O events | Baseline | Candidate |
|---|---:|---:|
| Pack data bytes read | 2,710,852,184 | 2,574,451,095 |
| Pack data preads | 108,496 | 102,744 |
| Pack data opens | 31,633 | 30,085 |
| Selected working file bytes | 100,663,296 | 100,663,296 |
| Anonymous spool written | 33,600,592 | 33,600,592 |
| Anonymous spool reread | 67,201,344 | 67,201,344 |
| All wrapped fsyncs | 90 | 90 |

5.03% fewer wrapped pack bytes. Diagnostic lower bound, not physical disk I/O nor release latency. Event counts reproduced via previously validated libc interposer; hidden/direct calls not counted. Count-only run shared CPU with unrelated non-timed qualification, so duration measurements omitted. No actual paired latency measurement yet. The exact focused and diagnostic reports/harnesses are here. `checkpoint.py --profile /path/to/io_profile.so` records counts using the interposer; use `--approved-timing` only after exclusive slot for separate paired n3 actual public add. Both scripts require disposable public bundle, frozen independent history and exact release binary provenance. No production-use, Git win, cross-platform, hostile-filesystem atomicity or power-loss claim.

## Exclusive paired release latency (final; archive only)

The exact same source/binary cohort and large-policy history were then run in an approved exclusive window, randomized order and n=3 fresh copied pairs; only actual public CLI add latency (including launcher startup) timed, without interposer. Preparation, complete exact metadata/worktree/inner intent equality and Go compatibility fsck were outside the timer. All six operations passed and verified 441 stored objects. Raw `timing-report.json`.

| variant | Samples (s) | Median (s) | Range (s) |
|---|---|---:|---|
| Baseline | 4.750872, 4.791039, 5.021265 | 4.791039 | 4.750872–5.021265 |
| Candidate | 4.740206, 4.437788, 5.085707 | 4.740206 | 4.437788–5.085707 |

Median reduction only 1.06%, overlapping ranges, two of three paired candidate runs faster and third slower. This does not establish a meaningful latency improvement, regardless of the 5.03% wrapped pack-read reduction. **Archive only**, no adoption, no new broad comparative benchmark, and no Git win claim. It is a narrowly scoped technical lesson, not a released optimization.
