# Follow-up: restore and repeat history verification

## Scope

This extends the already isolated, fully combined Go experiment (larger new-file chunk policy + candidate2 durability + candidate3 read forest + candidate4 empty-pack proof), never the production branch. Same completed five-revision synthetic fixture from that experiment: 16 MiB asset, 64 small source-like files. No user repo or user data. The source patch applies to that combined source snapshot.

## Remaining bottleneck, actually measured

A separately compiled instrumented build ran plain `restore assets/scene.bin` after flipping one byte. Restored SHA256 matched the untouched source. Wall 3.534s, CPU samples 3.41s. The profile is diagnostic only, not a timed release result.

- Hardware SHA256 block: 2.56s / 75.07% flat CPU; syscall6: 0.48s / 14.08%.
- 15 full graph verifies, 2.537s inclusive; 14 GetRef calls, 2.375s inclusive.
- 12 calls to inspectHistory, 1.941s inclusive. Each is a fresh proof of the expected symbolic HEAD and immutable commit closure.
- 12 inspectTransaction, 2.491s inclusive; 12 inspectJournalFile, 0.547s inclusive.
- 42 working-file hash calls, 0.619s inclusive; 23,105 object loads, 2.596s inclusive.
- SHA256 checking of the whole history dominates, not further file-sync savings. CPU profiler samples and instrumented inclusive spans are different measures and nested, so do not add their totals.

The code repeatedly proves history and recovery images before publishing an intent, at both sides of working-file moves, before symbolic HEAD CAS, and before journal retirement. The original deliberately refuses corrupt or changed refs/objects and later external changes. A command-wide cache of verified history based solely on IDs, mtimes, inode stamps, or cooperative writer locks would weaken that property: IDs describe expected bytes, not current bytes, and external alterations can happen without the cooperative guard. No such cache is implemented.

## Candidate5: a narrow coherence fix

- Both restore entry paths pin one current HEAD and validate staging with existing `indexAt(head,id)` under the same worktree guard; no duplicate independent initial current read.
- For exact explicit revision string `HEAD`, the verified current HEAD already resolves the source. Other revision strings retain normal revision resolution, and unborn HEAD is still refused.
- Within **each fresh** `inspectHistory`, a restore source exactly equal to a nonzero expected branch pin is verified by that pin's complete, fresh GetRef graph check. A distinct source (e.g. a historical orphan) still gets its own Verify. Missing/changed refs fail, not silently skip. Every checkpoint, history pin comparison, staged/live/retained/backup hash, recovery journal, real sync, CAS and retirement remains. No persisted or cross-call validation cache, no new object IDs, no format change. The patch is modest and leaves existing restore semantics intact.

## Paired uninstrumented evidence

On independent copies of the exact same combined synthetic repo, one warm-up per binary per operation followed by three randomized interleaved runs, Linux same host. One byte flipped before every restore; CLI startup included; hashes and metadata checked outside timed intervals. Each timed/warmup operation restored the exact SHA256 and canonical metadata digest, same stdout for same operation, zero active journal on success.

| Operation | Combined prior median | Pin candidate median | Result |
|---|---:|---:|---|
| Plain restore (implicit HEAD) | 3.551 s | 3.593 s | No demonstrated speed improvement; overlapping ranges, 1.2% slower median |
| Explicit restore --source HEAD | 5.793 s | 3.650 s | 1.59x / 37.0% less time; nonoverlapping ranges |

Plain ranges (seconds): prior 3.332–3.622, candidate 3.250–3.777. Explicit ranges: prior 5.716–6.820, candidate 3.422–3.730. Raw data `runs/paired/report.json`. This is not a new Git benchmark; do not replace prior plain-restore measurements or infer improvement in other commands. The explicit variant is a different operation path, benchmarked fairly against the same operation.

## Safety gates

Focused tests added:
- Stale index after direct external store HEAD change refuses plain and explicit restore, preserving working bytes and canonical metadata.
- Four late tests corrupt the actual pinned source object at retain-anchored boundary, after previous successful checks: implicit HEAD, explicit HEAD, typed identical commit, distinct independent source. No rename destroys the dirty file, journal remains; repair only the injected corruption, then actual recovery restores correct selected bytes and preserves HEAD. All six subcases passed (0.887s; `profiles/focused-tests.txt`).

Additional broad regression logs are written separately, see qualification appendix below. Linux native interruption/fault tests and CLI evidence are not hardware crash or Windows qualification.

## Recommendation

Keep this as a small independently reviewable patch: explicit HEAD restore measurably benefits, plain restore does not. Candidate reduces duplication rather than fundamentally redesigning graph verification. A larger performance breakthrough must reduce full-history revalidation costs **without** changing the guarantee, for example a verified immutable storage snapshot with strong identity and namespace proof, lock discipline, bounded lifetime, corruption injection tests, and conservative fallback. A useful next lower-risk algorithmic study is a streaming graph walk that computes typed chunk validation and first manifest reconstruction together in one physical read (while still doing full ordered raw checksums, exact per-root graph bounds, fresh subsequent checkpoint checks, and standalone page/chunk verification). Do not silently downgrade historical integrity checks to trust-on-first-read or stamp cache. The Blood port can benefit from a transactional immutable pack design; same-file and same-namespace correctness still require proof, not shortcuts.

## Reproduce

Build source at the fully combined experiment commit + this patch, then run the harness on a fresh path.
```sh
patch -p1 < candidate5-restore-pin.patch
GOFLAGS=-buildvcs=false go build -o pebble-pin ./cmd/pebble
python3 compare_restore.py --source <completed-synthetic-fixture>/run-16m/pebble-1 \
  --baseline <fully-combined-binary> --candidate ./pebble-pin --out runs/paired-new --runs 3
```

### Qualification appendix (final)

The exact candidate source used in the paired measurement passed the established native repository recovery/fault/race test gate (38.702s), built CLI regression gate (8.216s), and the revision restore/preview/link/directory-transition/focused-pin test family (4.171s). Logs: `profiles/recovery-tests.txt`, `profiles/cli-tests.txt`, `profiles/restore-extra-tests.txt`. Focused subcases were also run separately before measurement. Test time is not a performance measurement. The changes are limited to the three repository source files plus the new test; no store-format, chunking, network, platform, or journal-schema change. Leave this as an experiment unless explicit-source usage warrants adoption and review; no broad performance headline should be updated for ordinary restore.
