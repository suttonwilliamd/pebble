# Pebble engineering handoff
**December 31, 2026, 5:22 PM Eastern.** Actual completed work, measured results, and how to continue. Not a claim that Pebble has replaced Git.

## 1. Where to start

Use the private repository **suttonwilliamd/pebble**, branch **blood-fast-dogfood-experiment**, exact commit **5a2bc2484940f85e0e2034fb74658cc070cf44e8**.

This is the most recent selected, integrated and correctness-qualified Blood experiment: **373 actual integrated gate cases and all eight hosted CI jobs passed.** It is not a production release or default-format change. The performance experiments after this commit are local, unmerged work. The ZIP includes source deltas and actual evidence. I finished the current benchmark batch for this handoff; no successor timed trial has been launched.

The best architectural speed lead is larger, deterministic content-defined chunks (Gear CDC), especially large binary files and offset-shifting edits. The newest combination cut ADD + COMMIT time by about 25–44% relative to our selected fine-chunk Blood build, but was still 1.55–1.96× Git's elapsed time. Much of that improvement was Gear64 alone; the other changes were not uniformly better. Don't merge the entire combination blindly.

Git remains dramatically ahead on ordinary COMMIT. Repeated actual staged object authentication, historical pack inventory and durability work are the main differences. Deferring staged payload verification in a separate experimental marker made COMMIT faster but Git still won. That intentionally weaker integrity policy was rejected.

**No real-repository migration, release or production default change occurred.**

### Exact refs (remote heads verified at handoff)

| Ref | Commit | Purpose |
|---|---|---|
| master | b27e8fbd38d37e4f79c57dc45133321165f36f6e | Go/main baseline; not changed during these Blood experiments |
| blood-rewrite | bf3a8b8bf429bb52598ebb6a3bb80f2d4505a80b | Strict native development: guarded ADD authentication reuse and earlier qualified recovery work |
| blood-rock-experiment | d563b6429c9ec06e27190ae2bdfd279275e4968b | Baseline sparse-binary/ROCK comparisons |
| pebble-performance-experiment | 5e32fde099115f7ed3b3e0471e2812c6f0ead01b | Go operation-local verifier; handle cleanup and Windows tests |
| blood-fast-dogfood-experiment | 5a2bc2484940f85e0e2034fb74658cc070cf44e8 | **Selected integrated fast Blood experiment** |
| prior integrated fast experiment | 559989786b77826a8b6c26c3b349ae21c603a683 | 231 gate checks; earlier status, restore, log feature set |

Selected commit CI: [Blood native qualification](https://github.com/suttonwilliamd/pebble/actions/runs/53011425974) and [general CI](https://github.com/suttonwilliamd/pebble/actions/runs/53011426013), both completed successfully. Earlier strict guarded ADD source 0710c3fe2492f893a62994bd7b00165ef6b337ef, evidence companion 9eba1a631955b3de83f263a4b211f90de6c751e8; historical recoverable restore source f29379e49dd972398211801f30eaabe15ea254bb. These are historical refs, not the restart point.

[Unlisted benchmark dashboard](https://william64.com/lab/pebble-7fd6c2a91b4e.html). Includes methodology, comparisons and rejected experiments. The attachment includes the latest combined run even if the live site is on the preceding revision.

## 2. Features and correctness

- Strict Blood development: regular guarded ADD and historical recoverable restore; ADD verification reuses authenticated chunks while preserving exact canonical IDs, recovery intent, lock/ABA checks and full strict graph verification. Directly committed to development only after native + Go compatibility and hostile/recovery qualification.
- The **explicit experimental fast format** requires incremental-integrity-v1 and staging-v1. Routine operations check complete physical pack framing, derived index/catalog and actual typed object bytes selected by the operation, rather than scanning every unrelated historical payload. Full independent fsck still audits the entire repo and detects unrelated historical corruption. An arbitrary old pack is never trusted just because its mtime matches.
- Integrated fast INIT/recovery, ADD, explicit tracked deletion, COMMIT, selected status, optional external status cache, history/log/ref reads, SHOW, selected staged/historical/working DIFF, root and nested regular-file restore. Restore preserves the dirty original in a recovery archive and leaves unrelated dirty files alone.
- 373 selected integrated gate cases include exact typed/staged objects, interrupted recovery, guard refusal, bad marker, old and newly appended physical corruption, namespace/inode/ABA changes, stale intent, deletion, new 16 MiB/66-file repo and separate native strict and Go audits. Actual process-kill tests are not hardware power-loss proof.
- Explicit selected regular-file paths only. Not full Git CLI parity. Current fast v1 is single-branch.
- **Separate unmerged multi-branch v2 experiment:** canonical whole-ref-catalog binding (PBIRFB2), versioned ADD/COMMIT intents (PBIADD2/PBICMT2), explicit multi-branch init/recovery, ADD/COMMIT on two branches, guarded branch creation, cross-branch read, and clean **same-tree branch switch**. Feature-specific actual tests: route 5, ADD recovery 13, COMMIT recovery 12, init 6, bootstrap 19, branch create 10, read 9, switch 10 including interrupted seams. Individually qualified helper builds; final exact integrated eight-helper rebuild and all v1/v2 gates outstanding. Different-tree checkout and v2 restore unfinished. Review the packaged multibranch patch and contract. Do not simply remove the single-branch guard.

## 3. Root cause of poor speed

Early strict Blood 16 MiB sparse edit did approximately 930 MB of pack reads during ADD and 650 MB during COMMIT, even though the change was small. One ADD trace showed roughly 95% repeated read bytes. COMMIT CPU was dominated by graph verification and physical pack rescans. Git largely trusts staged immutable objects and records the staged tree; Pebble's strict path repeatedly scans/decodes/validates storage and recaptures files.

Moving unrelated old history verification to explicit full audit was the big architectural breakthrough, not loop tweaks. A later exact feature-only fast control still had enormous actual syscall activity:

| 16 MiB sixth edit, actual libc trace | ADD | COMMIT |
|---|---:|---:|
| Pack read bytes | 138,791,356 | 103,935,157 |
| Pack pread calls | 70,508 | 41,968 |
| Pack opens | 24,450 | 12,287 |
| All read bytes | 317,757,404 | 111,016,485 |
| fsync calls | 65 | 73 |

Long-history 1 MiB had 181/189 total fsync calls for ADD/COMMIT. Repeated canonical batch/intent handling, actual selected payload reauthentication and boundary repins still cost substantially more than Git. Fewer syscalls are not automatically faster; don't optimize a metric at the expense of real end-to-end time.

## 4. Latest completed four-way race

8 balanced pairs per fixture; **128 actual end-to-end ADD+COMMIT workflows**. Fresh disposable logically equivalent histories; independent full actual staged and historical hash audits, Blood strict and Go fsck, retry and worktree/source preservation. Same Gear profile lanes also matched exact typed stage/final object fingerprints. Distinct chunk profiles intentionally produce distinct IDs. No selected corruption detection deferred.

- Fine = selected fast Blood, original ROCK 512–8192 byte chunks.
- Gear64 = deterministic Gear CDC alone (16–256 KiB, target64 KiB).
- Combined = Gear64 + >=8 MiB fresh-capture proof routing + single-pass streamed manifest actual payload proof.
- Git = stock Git.

Absolute median ADD+COMMIT milliseconds (lower better):

| Workload | Fine | Gear64 | Combined | Git | Combined / fine paired | Combined / Git paired |
|---|---:|---:|---:|---:|---:|---:|
| Fresh16 | 1685.54 | 1059.51 | 1007.08 | 574.99 | .5800 | 1.7567 |
| Sixth 16 MiB localized edit | 1763.40 | 1023.21 | 1061.47 | 657.72 | .5590 | 1.5485 |
| 21st 1 MiB edit | 133.65 | 112.49 | 99.75 | 56.56 | .7487 | 1.9620 |
| Sixth 16 MiB offset-shifting edit | 1580.42 | 949.27 | 866.93 | 588.17 | .5784 | 1.5741 |

Combined paired ADD/COMMIT ratios vs Git: fresh 1.4917/17.4476; localized16 1.3615/17.0796; long1 1.7442/1.9229; shift16 1.3627/13.6463. COMMIT plainly remains uncompetitive. Compared with **Gear64 alone**, combined total ratios are .9397/1.0983/.9774/.8884. Localized edit16 regresses 9.8%; no automatic promotion.

| Workload | Fine retained bytes | Gear64 & combined retained bytes | Git unrepacked object bytes* |
|---|---:|---:|---:|
| Fresh16 | 17,506,076 | 16,883,660 | 16,795,017 |
| Localized16 | 17,812,584 | 17,498,810 | 100,717,138 |
| Long1 | 1,810,371 | 3,068,906 | 22,081,888 |
| Shift16 | 18,425,556 | 17,346,927 | 100,717,143 |

*Different layouts/metadata accounting; Git numbers are unrepacked object bytes, not a fair packed-storage comparison. Gear64 costs about 70% extra native retained storage on long1. Consider adaptive chunking rather than bigger chunks everywhere. Combined lab not fully qualified for release (no complete hostile/recovery/platform suite of this exact combination). ADD SHA-256 6619622285b5bec2470a41cb66882e739573e76df0f921c1e9d27bd3c6654692; COMMIT 4ba031690878383bb19ebe11e9b3ab8f36a233552fa2d869dfa741915c5e6254. Source patch and actual 128 rows in ZIP.

## 5. Speed experiment ledger — what worked and what didn't

Ratios are median of matched candidate/control pair ratios, not division of the absolute medians. .80 = 20% less elapsed time. Hardware/load variation is significant; early experiments had different versions, modes and layouts. Do not compare unrelated absolute runs as matched evidence.

| Experiment | Evidence and disposition |
|---|---|
| Strict guarded COMMIT reuse | Adopted on Blood development after qualification; early combined workflow ~14–19% improvement vs old Blood, not Git. |
| Strict guarded ADD authentication reuse | Adopted; six matched pairs 19.4% and 44.2% lower large/long ADD wall, ~13% large RSS growth, long RSS flat. |
| Verify history once, tree/path index, batch writes | Isolated and combined. Combined failed robust speed gate; index flat, batching sometimes slower, verification reuse strongest. Some duplicate-looking writes are real crash barriers. |
| Explicit incremental integrity | Major architecture breakthrough, unrelated historical payload audit moved to explicit fsck, actual selected payload checks preserved. Explicit qualified experiment; not production default. |
| Direct recapture, prepared rows/image, structural decoder and append pins | Reduced repeated canonical parsing/encode and batch/image derivation. Original independent recapture retained; structural decoder and append pins rejected later despite reduced work. |
| Inventory reuse | Initial separate total .8728/.9294 on large/long. Exact feature-only ablation found existing regression; removed. Combined inventory+touch large total1.1241. |
| Grouped touched-wire rehash | Isolated total .9716/.8175; useful long result but no clear integrated large gain. Don't assume entire candidate merged. |
| Graph proof cache | Fewer pack bytes, total .9514/1.1822. Rejected on long regression. |
| Direct held locator | Actual I/O unchanged, total .9792/.9990. Rejected. |
| Same-transaction fsync receipt | Large ADD65→40, COMMIT73→46; long181→98/189→104 fsyncs. Initial gains, independent long regression. Rejected. |
| Held pack descriptors | Fewer opens, total .9393/1.0788. Rejected. |
| Windowed physical headers | Fewer calls but large ADD pack payload ~139→221 MB. Total1.0926/1.0043. Rejected. |
| Contiguous physical header table | Read-only format lab; same physical bytes, large preads4317→33, per scan 5.25→2.67ms, long headers .788 paired. Twelve hostile checks; actual full audit. Promising format layout, not yet end-to-end writer or Git win. |
| Coarse ROCK ~64KiB | Total .765/.800/.912 fresh/localized/long vs fine, Git ahead. Long storage ~90% larger. Lab only. |
| Gear64 CDC | Better long and shifted edits vs coarse ROCK; fewer typed objects. Gear64 is strongest direction, but Git faster and storage trade-off remains. |
| Gear256 CDC | Long retained bytes 2.47× Gear64 for flat paired total, shifted edit regression. Rejected. |
| Streaming manifest proof (COMMIT) | Avoids reading actual chunks twice for graph and aggregate. ~16% less COMMIT pack read bytes; total .9554/1.0297. Not promoted individually. |
| Streaming manifest proof extended to ADD | 160 gates plus exact shared root/page/chunk differential. Large ADD1.1494, long .8935. Rejected universal. |
| Blood --opt 3 --lto full | Exact source, different binary, I/O identical. ADD1.0581/1.0859; long total1.2096. Rejected. |
| Grouped selected batch wire equality | Expected canonical SHA and actual selected byte equality, physical headers, stamps, loose absence, independent touched rehash. Large ADD opens24450→12305 and preads70508→46448, same bytes. Initial long ADD .837, confirmation1.0155/total1.0213. Dense/sparse/single differential +18 faults pass. Rejected no robust elapsed gain. |
| Staged payload audit marker | **Different integrity policy LAB ONLY.** COMMIT actual canonical staged metadata and physical chunk header/size checks, defers chunk SHA/aggregate to full fsck. Actual post-ADD corrupt chunk accepted by lab COMMIT then fsck refused; baseline refuses immediately. ADD reuse still refuses corrupt data. Big COMMIT reduction but total .9290/.9172, Git faster. Rejected: no reason to weaken guarantee, no real repos used. |
| Fresh same-process capture proof | Original canonical capture + exact pinned saved intent, independently hash actual live content before pack and final stage instead of twice re-chunking. Resumed process still full canonical recapture. Large ADD .7569, long1.1264. Reject universal. |
| Fresh-only >=8MiB threshold | Initial large ADD1.2643, independent confirmation .7658. Small initial .9807, confirmation1.0785. Same actual small I/O. Both 20-case large hostile matrices exact matched baseline; 14 actual large recovery/changed-resume/installed retry pass. Mixed performance, not promoted. |
| Combined Gear64 + threshold + streamed manifestation | 128 verified workflows above, positive versus fine, localized regression vs Gear64, no Git win. Local lab patch included. |

## 6. Other operations, actual progress

Selected branch contains qualified normal routes; these timings are previous measured experiments, not a claim latest combined lab improves every command. SHOW/DIFF measured on prior inventory-bearing integrated nextdog; exact SHOW/DIFF binaries match selected feature-only. Median milliseconds:

| Operation | Strict Blood | Optimized Blood | Git |
|---|---:|---:|---:|
| long1 LOG HEAD | 96.21 | 7.11 | 6.70 |
| long1 LOG HEAD~2 | 97.80 | 5.87 | 5.73 |
| long1 historical SHOW | 92.79 | 4.35 | 3.86 |
| default16 historical small-file SHOW | 600.80 | 11.79 | 4.23 |
| default16 selected clean DIFF | 933.13 | 10.36 | 60.94 |
| default16 selected dirty DIFF | 1117.24 | 11.23 | 4.44 |
| long1 selected clean DIFF | 204.61 | 4.96 | 10.94 |
| long1 selected dirty DIFF | 195.84 | 5.16 | 3.99 |
| default16 clean status external cache | 473.76 | 14.56 | 4.54 |
| default16 staged+dirty status cache | 517.46 | 203.22 | 6.70 |
| long1 clean status external cache | 88.35 | 8.66 | 3.35 |
| long1 staged+dirty status cache | 87.37 | 27.17 | 9.18 |
| default16 historical keep-both nested restore | 2718.28 | 568.05 | 21.48 |
| long1 historical keep-both nested restore | 674.70 | 54.97 | 6.02 |

Clean selected DIFF wins are measured but selected **two small sources**, not whole project or warm-cache proof. Git/Pebble patch formats differ; exact logical changes, native output and preserved worktree verified. Status cache optional, seeded and warmed outside timing. Git ordinary restore doesn't keep completed dirty recovery archive; comparison has different recovery guarantees. A separate earlier qualified specialized **large historical recoverable restore** test beat Git at that workload: 1.137 s vs 2.340 s across nine trials of three 16 MiB blocks. Do not extrapolate to regular restore.

## 7. Evidence and reproduction

- Blood pinned **0.0.26**, stock Git 2.56.1, same Linux x86_64 host (6.18.64, glibc 2.41). Balanced pairs, multiple runs, wall/CPU/RSS and actual I/O where relevant. Compiler flags and actual binary SHA-256 values in evidence. Strict native, selected fast and verified Go may use different layouts/integrity timing, explicitly labeled.
- Default16 fixture: deterministic asset 16 MiB, 64 generated source-like files and config (66 selected paths); five prior commits, sixth localized 4 KiB edit plus one source line. Long1: 1 MiB asset and 20 prior commits, then 21st edit. Fresh16: unborn repo. Shift16: insert 4 KiB near front, truncate same length at tail. Exact logical selected/historical bytes, fixed identities/timestamps, independent Go and strict full audit on copies. Setup/audit separate from elapsed time. Git default layout; don't infer packed-storage results from unrepacked Git object bytes.
- Experiments are synthetic and limited to observed fixtures, bounded pack/record/batch/path counts; don't claim large enterprise scales, Windows elapsed performance, real hardware power-loss, or warm Git parity. Actual compiler/load variability significant, even for identical COMMIT binary. Repeat on real coding/game-asset repos, same NVMe hardware, cold/warm conditions.
- ZIP contains actual compact JSON reports, gate logs, exact source patches against selected code, test scripts, design, binary hashes, and latest raw 128 rows. Later local-only patches are not remote commits. Apply one appropriate patch to a clean checkout of selected ref, check build and tests; do not cherry-pick every rejected experiment. Paths in logs normalized for portability; metrics unchanged, original raw hash references may not match a path-normalized copy. No private user repo histories or credentials included.
- Reproduction harnesses are experimental and require adapting toolchain/fixture path setup. Use isolated temp repos and distinct external intent dirs, deterministic prepared logical histories, independent raw audit and no overlapping timing. See repository's experiments/ordinary-v2 and the included scripts.
- Native helper hashes of selected baseline: ADD be5a417f7e68de9d1762133a6241aa3ec14a435b7f43c6ea66bb233481868585; COMMIT d84d99b94c779f1f6a5c25aeffd08ffded031c4411551554bea62ac8df92d77f. No distributed production binary implied.

## 8. What I recommend next

1. **Start from 5a2bc248.** Reproduce the four-way latest race using exact combined patch, Gear64-only patch and independent harness. Gear64 is best primary lead; inspect the added changes separately when same Gear profile combined regresses.
2. Explicit **adaptive content-defined chunk profile**. Keep fine chunks on small, often-edited text/small assets and Gear64-like chunks on large binaries. Preserving dedup and storage on long workloads matters. Test adaptive and shifted edits, real game assets, Git repacked vs packed Pebble, memory and cross-language canonical checks. Explicit profile/versioning and migration tests before any real repo change.
3. **Attack the architecture of COMMIT** instead of more micro-tuning. A versioned authenticated contiguous physical header table and catalog could make repeated inventory scans small, without deferring actual selected data verification; separate lab proves fewer syscalls but not final speed. Correct durable generation and typed ID membership, crash/ABA mutation and recovery require careful design. Hardware-accelerated SHA256/native provider and profiling remain hypotheses, not verified speed improvements. Don't assume fs-verity; earlier synthetic ioctl returned ENOTSUP (95) on cloud filesystem. Don't enable the rejected deferred payload marker.
4. Finish explicit v2 different-tree checkout with reversible worktree journal and v2 restore, rebuild exact integrated helpers and full regression gates. Preserve canonical before/after ref/HEAD bindings, complete ref inventory and dirty-data recovery; ordinary Git usability is important for dogfooding.
5. Establish real dogfood acceptance: explicit comparable workload, independent correctness audits, multiple balanced same-host matched trials, stable measured improvement/no meaningful regression elsewhere, storage/memory accounting and actual CI return. Only claim a Git win when actually measured on a meaningful equivalent workflow.

**Handoff point:** latest combined race and large threshold recovery finished. No new timed run started. Selected remote refs unchanged; local source and evidence are packaged for continuation. Keep master and strict branch intact, and don't force-push or migrate existing repo without explicit qualification.
