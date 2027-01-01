# Pebble dogfood handoff — January 1, 2027 (interim)

## Starting point
The recommended **opt-in Linux experimental** branch remains `blood-fast-dogfood-multibranch` at exact commit `7fc40d53f288230540bdff3f26d150d796c5bf3f`. Keep real repositories and Git defaults unchanged. This is not a claim of universal Git parity. Newer lab branches are useful for continued development, but are not all promotion-ready. Native Windows and WSL performance not qualified.

- [Dogfood build and use](https://github.com/suttonwilliamd/pebble/blob/7fc40d53f288230540bdff3f26d150d796c5bf3f/experiments/dogfood-labs-20261231/diff-directory-proof/full-confirm/DIFF-DOGFOOD-20270101.md)
- [Pinned Linux Blood v0.0.26 + Clang19 and recovery](https://github.com/suttonwilliamd/pebble/blob/f3b95897ad62b4c117e466eadb479c61700cae2f/experiments/dogfood-labs-20261231/recovery/RECOVER-FROM-GITHUB.md)
- [Disposable commands & smoke](https://github.com/suttonwilliamd/pebble/blob/77068da349306d72fe6d4d7f5c76f50e782b5dec/experiments/dogfood-labs-20261231/DOGFOOD-START-20270101.md)
- [Unlisted visual benchmark archive](https://william64.com/lab/pebble-7fd6c2a91b4e.html) (only the benchmark preview; raw immutable evidence is on GitHub).

## Recent exact source/evidence refs

| Ref | Result and status |
|---|---|
| `7fc40d53f288230540bdff3f26d150d796c5bf3f` | Qualified ordinary selected directory-proof DIFF, recommended guarded baseline. |
| `e5b464f988289343a2b64ea4848339217c3d658c` | Same-tree switch full build: 3.62s→94ms (Git12ms); write controls lean slower; held separate. |
| `278c2836e98ef181640400295384843b92585fb1` | Isolated full dirty read directory proof, flat 277→97ms, Git82ms, 24 large hostile cases. |
| `d92215e2bb5992dabe2d77d2e8c2c53a4b8df0c6` | Reuse freshly verified manifest; fewer observed libc calls, mixed speed; not adopted. |
| `9ac77c96f26560c2619e3fe48b2595643ed7b0e4` | Full dirty read (without switch): 340→96ms flat all-dirty, Git79ms, but single dirty regressed 55.7% paired. Held. |
| `1869b20ec3153645800cf120fc2134d48f2d28ff` | Lazy proof after eight actual materializations. 324 direct sparse confirmations; flat single 20/27 Git wins, nested native +10%. |
| `d26fe9c478a4b5ea7dd4645bd3902331fead35b2` | Batch selected verified manifests. Isolated flat all-dirty 80ms vs Git87ms (5/9 wins), single edits 7/9 each layout. Actual pack mutation refusal tests pass. |
| `a75f9491d7ca5b38b077f446da2ff9f8f95489fc` | Full candidate source (budget guard before grouped allocation), exact nine-helper SHA, 32 integrated regression groups pass. |
| `b00a83feee72dab040e4a7a1035d542443fd24bc` | Full candidate performance interim: 324 direct DIFF, 180 selected-read, 36 small-write workflows. See below. |

The above refs are immutable commits, not moving branch names. `blood-fast-dogfood-diff-manifest-full` is the newest full experimental candidate, not the recommended guarded baseline. The source in a75f949 and b00a83f is identical. Check the branch's current head for later evidence. Full candidate excludes unadopted same-tree switch optimization and simple manifest reuse variant.

## Full candidate actual benchmark key numbers
Same cloud Linux host, pinned CPU2, Blood v0.0.26 and Git 2.56.1, exact native output and independent raw/native/Go audit, equivalent Git staged/history bytes but different diff display. No cross-host comparison.

- Flat single dirty: 37.08→30.22ms, Git47.93; 16/18 paired Git wins, paired candidate/base .782. Nested single dirty: 40.73→40.84ms, Git50.28, 11/18 wins. Flat all dirty:250.39→106.18ms, Git81.18, 0/9 Git wins. Nested all dirty:107.50→78.32ms, Git79.80, 4/9 wins. Mixed clean controls generally improve.
- Add+commit small single paired 1.011 wall, all1.050. Selected 16MiB staged diff 8.76→10.46ms and 0/6 wins, paired 1.122 wall/CPU 1.123; no broad performance assertion. First16 full add+commit paired1.002 (6 triples), Git still substantially faster. Further large writes and real corpus underway; do not infer them from earlier tests.
- Exact real source fixture uses committed `77068da349306d72fe6d4d7f5c76f50e782b5dec`, actual text source files across blood-port/internal/cmd/docs; per-file Git blob and SHA manifest; no fake source. Results pending, not a passing test claim.

## Next experiments
1. Finish large write controls and source corpus comparisons; archive raw evidence and build/ref hashes. Only consider guarded promotion with the exact full path tested and explicit tradeoffs; do not change repository default format.
2. If a real-source all-dirty gap remains, profile materialization and output generation. Native DIFF's full old/new text differs from Git's compact context, so don't claim equivalent byte output. Preserve correctness/safety and state output-volume differences.
3. Profile real ordinary ADD/COMMIT and switch; Git remains faster there. Optimize measured hot paths and maintain durable write/recovery and pack proof semantics, not a benchmark-only shortcut.
4. Continue with independent repeated paired tests, not one-off timings, preserve all losses and exact refs. No need to rerun byte-identical helpers without a reason. Never modify actual repositories to benchmark.

Source and raw evidence for each lab live under `experiments/dogfood-labs-20261231/` at those exact refs. For latest full branch use `diff-manifest-batch/full-confirm/`. The previous site benchmark cards are an archive, not a release status tracker.

## Actual source corpus follow-up (17:32 UTC)
Full candidate large writes 54 matched workflows complete, paired combined ratios 1.002 / .975 / .984 for first16/edit16/long1 (Git still faster). Exact fixed 569-file Pebble source corpus 4.43MB now measured: flat single edited35.36→40.88ms Git94.48; nested single84.98→69.42 Git92.63; flat all193.44→131.83 Git181.82; nested all263.52→286.23 Git164.24. Six paired triples each, full native old/new output verified, much more output than Git compact context. This is meaningful Git-beating performance in selected real-source workloads, not universal improvement. Full candidate still separate: actual flat single and nested all regress relative qualified base, and selected staged-read overhead was measurable. Recommended guarded branch remains 7fc40d5; latest raw full experiments in the moving full lab branch. See `diff-manifest-batch/full-confirm/real-source/REAL-SOURCE-DIFF-VERDICT.md` in this commit's tree for exact data. The first harness error was retained, fixed in corrected run. Next real-source diagnostic is untimed and separate.

## Later nested proof experiments (17:54 UTC)
- 2a4085c96a5bd1b3ccec4bde1bc0dc13a1203504: actual profile nested all-dirty fstatat 48,435; cap64 proof admission needs more than 64 dirs for the real source layout.
- 33322af357fca6289497a1077c1ad891376ccf33: over-cap names-only fallback lab reduced nested fstatat 48,435→37,277 but paired elapsed 1.212 (slower). Held.
- a5d6fe34fd0e79600141cd9dc3aae69115fcd887: bounded admission128 (no other limit changed), actual nested all-dirty fstatat48,435→16,383, paired elapsed .888; nested single .729 and 6/6 candidate vs Git. Flat sparse paired1.197 (regression), flat all dirty .845. 144 paired actual timing observations, 34 hostile cases pass, 16 untimed diagnostics. Full rebuild complete, full qualification timing pending at this checkpoint. Held separately.
- Follow latest blood-fast-dogfood-diff-directory-cap128 for exact source and later full confirmation; **recommended guarded7fc40d5 unchanged**. Unlisted archive is 973 cards and will coalesce further results.

## Full cap128 direct confirmation (18:14 UTC)
- Full 33 integrated groups passed, and real source 144 direct timings are in e0b5140b9c9967a137c4fa551dfa982e23c0de67. Flat single dirty 45.64→36.20ms vs Git80.60, nested75.46→67.25 vs Git90.98; all-dirty still slower than Git. Seven of eight paired direct real source cohorts improve vs guarded; flat clean single +11.3%, ~2.56ms absolute.
- 180 selected read and 108 actual source ADD/COMMIT workflows complete. Git wins every combined actual write pair. Relative to guarded, full cap128 flat all commit +30.0% paired wall and +28.6% CPU (0/6 wins); flat single total +19.7% wall, +12.6% CPU. Selected 16MiB log/staged also modest mixed paired regressions. Hold full candidate rather than promote. Larger writes underway and raw reports retained in the moving cap128 lab branch. Recommended guarded7fc40d5 unchanged.
- Next use verified actual source ADD/COMMIT metadata and pack diagnostics to locate write bottlenecks. Preserve exact independent capture, pack proof, durability, and recovery safety. No change to main/default.
