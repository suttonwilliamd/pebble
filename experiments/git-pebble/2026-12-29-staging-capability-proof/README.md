# Exact resident capability proof optimization

Source [df8c20bff56cb1bdd34734c4570323f0fbd38cba](https://github.com/suttonwilliamd/pebble/commit/df8c20bff56cb1bdd34734c4570323f0fbd38cba), tree 5314e808aabb5bae8a6cb4b2f497881b7263d018. Only two native ADD source files changed from qualified b4011cc5. In an already-enabled nonempty raw packed store, the complete original semantic graph proofs remain independently bounded; subsequent no-op capability confirmation reopens and compares every pack/index/catalog byte with the initially strictly verified resident bytes, and verifies exact canonical ref membership and all guard pins. No proof reuse across publication or add phases. Initial/bootstrap/legacy fallback unchanged. No durability removal. Duplicate-address corruption may be rejected earlier with a more specific diagnostic (record-address instead of address), never a successful ack or mutation.

## Fresh matched actual four-way benchmark

16 MiB asset, 64 source files and one configuration file, five revisions with four localized 4096-byte edits, three serialized randomized trials per variant. Real native public launcher, Blood 0.0.26/Clang19, Git 2.56.1 and frozen Go 1.24.4; setup and verification excluded from timers. No forced cold cache. All 12 histories, 3960 historical file hashes and exact restored bytes verified. All native retained intents audited. Opt-in and Go share exact 432 canonical noncommit records each trial (digest 2b31d9554c57e1ed8e62d62e4303b94b5e21457b6b6e434c5869419f6a5c5f77). Full fsck passed; its verification contracts differ across tools.

| Operation (seconds, medians) | Git | Go | Blood default | Blood opt-in large |
|---|---:|---:|---:|---:|
| init | 0.020997 | 0.057556 | 0.038688 | 0.035299 |
| initial add | 0.980060 | 2.601802 | 2.408044 | 1.662454 |
| initial commit | 0.021029 | 0.409679 | 1.335382 | 0.771317 |
| repeat add | 0.773295 | 1.131927 | 3.971873 | 2.789085 |
| repeat commit | 0.101417 | 1.260267 | 2.361534 | 1.658884 |
| status dirty | 0.086851 | 0.191255 | 0.349400 | 0.294244 |
| status clean | 0.005766 | 0.309483 | 0.435849 | 0.461452 |
| restore | 0.106733 | 5.688217 | 2.066373 | 1.916712 |
| fsck | 0.459832 | 1.052251 | 0.402916 | 0.381506 |
| initial add commit | 0.994382 | 3.011481 | 3.526488 | 2.634317 |
| repeat add commit | 0.981687 | 2.261787 | 6.200865 | 4.489817 |

Git remains much faster at most operations. Full fsck is faster on this scoped fixture for both Blood policies, with different verification contracts. Cross-run medians are not paired optimization effects, since comparator times varied. Previous opt-in repeat add+commit 4.937s, current 4.490s; only native-add executable changed; other phases vary with host conditions.

Separate actual sixth repeat-add paired experiments: baseline/candidate 7.4914→6.1244 s default (18.25%), 5.1403→4.7488 s opt-in (7.62%); all six pairs faster. RSS default +1.11%, large +10.19%. Diagnostic pack pread bytes fell 17.64%, worktree reads and every sync count unchanged. All independent raw history/stage hashes and native/Go fsck passed. No claim of faster operations not changed by this candidate.

After restore, apparent repository plus retained external intents: Git 83,966,921 B; Go 17,446,375 B; Blood default 137,214,035 B; Blood opt-in 135,125,429 B. Ordinary benchmark includes retained dirty recovery images and external intents; no explicit or automatic compaction.

[Qualification](QUALIFICATION.md), [code review](CODE-REVIEW.md), [result](result.json), original raw timing JSON in compressed evidence archive, exact source and bundle manifests, actual paired reports and independent test scripts. All 87 native tests, 33 release roots, 20 integration suites, exact preflight and strict >32 MiB restore fallback. Only native-add changed in all 33 releases. Reproduce using exact source and toolchain:

```sh
python3 benchmark_final.py --default-bundle /path/default-bundle --large-bundle /path/large-bundle --go /path/pinned-go --preflight-report /path/preflight-result.json --out /path/new-disposable-output --approved-timing
```
No real repositories or user data in evidence.
