# Pebble Blood dogfood continuation: current recommendation and next engineering work
2027-01-01 UTC. This is a decision record for the next engineer, not a release or production-readiness claim.

## Start here

- **Guarded baseline**: `7fc40d53f288230540bdff3f26d150d796c5bf3f` (experimental Linux native bundle). Exact standalone archive and reproducibility scripts: [portable delivery](https://github.com/suttonwilliamd/pebble/tree/6a6d036af4e5a97cc2c26b7304b6381fa9aa7485/experiments/dogfood-labs-20261231/guarded-portable-delivery). Native Windows and WSL are unverified. Do not convert an existing repo in place.
- **Dogfood a real project safely**: [seed a committed Git snapshot, plus daily CLI](https://github.com/suttonwilliamd/pebble/blob/70755d69187da5a7e76459a6211a2dcd4d710f70/experiments/dogfood-labs-20261231/seed-git-playground/SEED-DOGFOOD-README.md). Verified on the Blood subtree of pinned actual Git source: 400 files, 3,425,738 bytes, each committed file independently read back byte-for-byte, full fsck. Disposable second copy passed edit/add/delete, retained unrelated dirty data, exact retries and full byte-readback. It is not a Git history/remote importer.
- [Guarded build and full prior qualification](https://github.com/suttonwilliamd/pebble/blob/7fc40d53f288230540bdff3f26d150d796c5bf3f/experiments/dogfood-labs-20261231/diff-directory-proof/full-confirm/DIFF-DOGFOOD-20270101.md).
- [Live benchmark evidence](https://william64.com/lab/pebble-7fd6c2a91b4e.html), 1,116 measured cards at time of writing. Matched comparisons only; unrelated runs are not paired. Newer isolated lab branches are not the recommendation.

## What the current evidence says

The tool is useful for explicit staging/commit, exact intent resume, read-only inspection/status/diff/log, selected restore, and guarded branch operations on disposable repositories. It is not a general Git replacement. No implicit add-all, general divergent nested checkout, branch merge, remote sync, or production qualification. Current guarded checkout can replace up to 32 existing clean root regular files within byte limits; same-tree branch switch is narrower and deliberately separate.

The actual source workload is fixed to commit `77068da349306d72fe6d4d7f5c76f50e782b5dec`: 569 selected files, 4,426,190 bytes, nested and flattened. Stock Git 2.56.1 controls, same-host rotating triples, six pairs per cohort unless stated otherwise. Every actual cohort compared staged, history and physical witnesses with separate strict/native and Go checks, not merely exit status. Git remains substantially faster for ordinary writes. Small optimizations sometimes reduce system-call counts but do not reliably reduce wall time. All recorded results must retain losses.

| Independent trial | Exact evidence | Decision |
|---|---|---|
| Pack header scratch | [9bc5637](https://github.com/suttonwilliamd/pebble/commit/9bc563722fc1fdb6a409945fbe9eef3c8d813ad8) | Held. Nested first combined 1.213; flat all COMMIT 1.384 paired. |
| Ancestor directory proof | [ee90540](https://github.com/suttonwilliamd/pebble/commit/ee9054053a5d46fd340dcb8e751e25380a4738e5) | Held. Nested dot opens 17,413→10,349 but fstat increased; nested all ADD 1.058. |
| Grouped parent stamps | [5b080e2](https://github.com/suttonwilliamd/pebble/commit/5b080e206b7ec8f2b9f6f09ecb8d951e6be621e5) | Held. Nested opens reduced 15,960, all ADD paired .999, sparse mixed. |
| Broad 4KiB header read-ahead | [f959786](https://github.com/suttonwilliamd/pebble/commit/f9597866c93e2e8bee1be9dd9ece6121aaacda1a) | Held. Flat all total .829 but sparse ADD 1.520 flat / 1.125 nested; extra incidental read bytes. |
| Fresh bulk-only read-ahead | [d49efbd](https://github.com/suttonwilliamd/pebble/commit/d49efbdcb2c77ed226648947ce6354144dc06759) | Held. Flat all total .854, nested 1.071, flat first 1.242. Nested all pack preads -22.3%, bytes +2.14%; sparse/COMMIT logical counts unchanged. |
| Exact adjacent small raw record read | [d6a3889](https://github.com/suttonwilliamd/pebble/commit/d6a388959433bcbc1abe60e97f7fa57501ccb8d3) | Held. All-edit ADD preads -10.79%, COMMIT -9.44%, read bytes unchanged; flat all total 1.217, nested all 1.084 despite flat single .811. |

Ratios are paired candidate/guarded wall time, below 1 is better. Unchanged helper binaries also exhibit runtime variation in matched cohorts; never attribute every difference to the patch.

## Highest-value product gap: bounded nested checkout

A nested source tree is the normal dogfood case. Existing core checkout must refuse changed nested paths, additions/deletions and nonregular replacements. Do not simply remove `root_leaf` or feed slash-containing paths to root-relative rename primitives: that would bypass nofollow/exact-name safety and parent durability barriers.

Proposed narrow slice, separate branch from the qualified baseline, no default migration:
1. Define a scoped intent for at most 32 existing, clean, regular nested replacements, same path set, no directory creation, deletion, symlinks, aliases or unsupported components; 64 MiB each and 128 MiB combined across before+target. Preserve current strict root and same-tree behavior. Start with read-only preview/refusal, then implement only after the journal compatibility question is answered.
2. Audit original Go v5 checkout/recovery scope and native `blood-port/guarded-checkout/main.blood` (journal parse/verify, slot inspect, retain/install, head CAS). Reuse exact parent-chain nofollow validation from `nested-restore` where possible without importing its different journal semantics. Resolve/validate each existing component and bind parents to their actual filesystem identities. Every worktree read, retain/install, and directory fsync must use the actual pinned parent rather than root plus a slash path.
3. Crash-safe parent identity across resume is the key design issue. Determine whether original Go's exact journal/probe schema can authenticate existing ancestor identities without extension. If not, do not silently extend or relax compatibility: propose an explicit independently qualified format/version decision. A resumed process must refuse foreign directory replacement, even if old filenames look plausible.
4. Preserve all-current native checkout proof: stage complete independent originals/targets, retain every original before any target install, exact atomic no-clobber, per-move all-file and repo/journal/ticket pins, actual source+target parent fsync, exact HEAD CAS only after settled namespace, archive original evidence. Never claim multi-file instantaneous atomicity.
5. Required gates before performance: root/same-tree unchanged, nested same/different parents, 32/33 and byte caps, case/Unicode aliases, symlink ancestors, renamed/replaced parent during each retain/install and during resume, later foreign leaf, dirty tracked/index, unrelated dirty/untracked, reflog/HEAD CAS, all kill seams including per-parent fsync, exact retry and refused-state byte snapshots. Independently strict fsck and optional original Go recovery on disposable fixtures only. Test on a real nested code subtree with deliberate edits after synthetic gates. If no safe wire-compatible design exists, hold.

## Highest-value speed question: repeated physical proof work

Do not keep tuning tiny loops based solely on apparent call reductions. Profile actual same-host workload with separate logical I/O and CPU measurements. Current write path has repeated full framing walks, index rereads, per-object opens and selected cryptographic/decode proofs through distinct transaction phases. The repeated proofs protect against external namespace/data mutations and durable publication races; they are not just needless work. Further design must preserve those exact independent checks, not reinterpret a stat or a warmed OS cache as content authentication.

Candidate next architectural inquiry: an **invocation-local authenticated descriptor/read-plan** per pack within a single verification epoch, with bounded open set, nofollow exact named inode/stamp revalidation at original boundaries, same exact logical record hash/type and duplicate-loose checks, no persistent cache, and fresh independent epoch after any publication/recovery transition. Start with trace counters and narrowly scoped graph-materialization read paths, not global changes to strict fsck. Explicitly measure loads, read calls, bytes, allocations and CPU. Require hostile rename/replacement, hardlink/alias, in-place corruption, concurrent process and exact durable recovery parity. If preserving the guard imposes equivalent cost, document and hold. Consider algorithmic reduction only with formal proof and explicit authorization for any weaker/different guarantee.

## Qualification and workflow rules

- Keep code and evidence on small separate branches, source pin + exact binary hashes + raw successful and failed trials. No default/format migration without an explicit decision. No destructive testing on a real repo or source worktree.
- Run on disposable source and repositories, one timed chain at a time; compare exact adopted guarded baseline, candidate and stock Git on the same host. Profiles untimed and separately labeled; logical libc calls are not measured physical disk reads.
- Do not promote on synthetic-only wins, reduced syscall counts, or a single lucky result. Check first, sparse, all-edit, nested/flat and large file/long-path cases; correctness, crash recovery, unrelated data, and portability all independently tested.
- Next user-facing milestone: practical repeated work on a seeded project on the user's target platform when available; gather observed blockers and timings. Windows/WSL support is not established by a Linux build.
