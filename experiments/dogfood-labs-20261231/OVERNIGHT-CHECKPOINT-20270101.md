# Overnight experimental dogfood checkpoint — 2027-01-01 UTC

## Which branch to use
- `blood-fast-dogfood-multibranch` at `21eef54a83038831bb928855e1e0623c048f729c`: latest qualified **experimental Linux native** code, including explicit multi-branch marker, guarded branch read/creation, bounded different-tree checkout and cross-branch restore, held selected proof checkout improvement and byte-identical ROCK chunk-boundary acceleration. 598 integrated gate groups passed; ROCK also 153 actual matched end-to-end workflows and 1,280 deterministic reference differentials. Not production format/default, no actual repository migration. Prior narrower handoff `blood-fast-dogfood-experiment` at `5a2bc2484940f85e0e2034fb74658cc070cf44e8` untouched.
- Branches below are separate experiments; never infer production readiness from an isolated microbench or from a successful compile.
- [Live unlisted benchmark dashboard](https://william64.com/lab/pebble-7fd6c2a91b4e.html) records actual wins and losses; Git remains faster for ordinary ADD+COMMIT.

## Measured results (paired candidate/control; below 1 is faster)
| Candidate | First 16 MiB | Localized edit 16 MiB | Long history 1 MiB | Decision |
|---|---:|---:|---:|---|
| Exact ROCK independent combined | .9230 | .8579 | .9328 | Adopt experimental only; additive ADD gain replicated first/edit; long1 ADD 1.0282, shifted large ADD 1.0329; no universal gain |
| Contiguous physical pack-table | 1.0065 | .9233 | .8670 | Isolate: modest edits, new wire complexity, Go native compatibility/qualification pending |
| Memory transport | .9682 | 1.0265 | .9835 | Reject flat |
| Grouped graph proof | .9142 | .9506 | 1.0095 | Reject for now: fresh COMMIT .8056 but other cohorts near flat |
| Direct chunk envelope (vs adopted ROCK) | 1.0888 | 1.1628 | .9913 | Reject large-file regression |

All ordinary data above are matched on one host using separate disposable repositories, exact canonical typed/retained storage parity, independent history and worktree verification and actual native ADD/COMMIT. The pack-table lab validates original table wire and exact normalized audit copies (legacy/Go do not natively accept table layout). COMMIT binary was byte-identical for ROCK and memory-only changes, so its timing fluctuations are noise. Git has different durability/recovery behavior on checkout; no blanket equality claim.

## Source and evidence refs
- Checkout pins `640d8e4e12538228d1d270e683b16eedaeb7352e` passed 598 groups, 20–42% native checkout improvement; Git remains faster and does not retain prior files as Pebble does.
- Exact ROCK branch `21eef54a83038831bb928855e1e0623c048f729c` includes all source, tests and raw reports.
- Pack table `e6c0e48aa591732abddab872a5b0dde4802b3674` includes profile source and actual paired results.
- Memory spool `978f0f4de9a58601dd941e1ef0836881549ad392`, grouped graph `9cef01e4234ed541c3594af176ec0a3587be17bd`, direct envelope `7340ff92995480a63b219f511acfdfe381c7fb42` preserve rejected actual experiments.
- Parallel SHA microbench `a899deb46b8a410589bf330788bfc32dd505b8ed`: 48 exact native CPU-only trials; pool/serial ratios 3.3489 (128 chunks), .4512 (4096), .2993 (16384). Process wall speedups smaller; **not a repository workflow/Git win**.
- Parallel rehash candidate `blood-fast-dogfood-parallel-rehash` at `7fabd948de0265e785252bb3e851db205c4b6959`: actual native commit coordinator wires native tasks explicitly; dense selected proof only, bounded 2–32 MiB, serial fallback. Actual build/paired workflow qualification in progress. No adoption.

## Next engineering target
Current measured 16 MiB ADD spends time on fresh capture and independent recapture, with repeated selected graph/append verification; COMMIT still much slower than Git. Avoid weakening selected-data corruption timing or crash recovery. Verify the actual parallel commit path and use targeted fault injection and exact source/build qualification before integration. If no consistent gain, keep isolated and pursue larger architecture changes, using current ROCK baseline and same-host paired workflows. Full repository audit remains separately available under explicit incremental policy. Keep failed experiments as evidence, not features. No paid VPS or production data used.
