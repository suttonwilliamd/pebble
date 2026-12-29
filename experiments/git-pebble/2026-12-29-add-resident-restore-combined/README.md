# Native ADD checkpoint and resident restore optimization

Source [b4011cc5c3efb76a4c9e858027902316c850e058](https://github.com/suttonwilliamd/pebble/commit/b4011cc5c3efb76a4c9e858027902316c850e058), tree 625af95b1c2fa486199be0d4918fe9de44a8b272. Only six native Blood sources changed. Exact ADD-only proof cache and bounded resident restore target/preimage comparisons, preserving independent fresh graph checks, byte verification and durability barriers. Strict fallback for ineligible paths and >32 MiB combined images. Go frozen; no default policy change.

## Matched actual four-way workload

16 MiB asset, 64 source files and one configuration file, five revisions with four localized 4096-byte edits, three serialized randomized trials per variant. Real native public launcher, Blood 0.0.26/Clang19, Git 2.56.1 and frozen Go 1.24.4; setup and verification excluded from timers. No forced cold cache. All 12 histories, 3960 history hashes and exact restored bytes verified; all native retained intents audited. Opt-in and Go share exact 432 canonical noncommit records each trial (digest 2b31d9554c57e1ed8e62d62e4303b94b5e21457b6b6e434c5869419f6a5c5f77). Full fsck passed; its verification contracts differ across tools.

| Operation (seconds, median) | Git | Go | Blood default | Blood opt-in large |
|---|---:|---:|---:|---:|
| init | 0.007207 | 0.062964 | 0.039121 | 0.031439 |
| initial add | 0.734020 | 3.288723 | 2.128237 | 1.353622 |
| initial commit | 0.011091 | 0.342049 | 1.799249 | 1.025791 |
| repeat add | 0.786137 | 0.918821 | 4.259069 | 3.338226 |
| repeat commit | 0.123310 | 0.827870 | 2.178771 | 1.789306 |
| status dirty | 0.067545 | 0.312212 | 0.357808 | 0.262306 |
| status clean | 0.008196 | 0.344235 | 0.419724 | 0.412195 |
| restore | 0.127923 | 5.818043 | 2.333092 | 2.021127 |
| fsck | 0.503088 | 1.396053 | 0.443691 | 0.492131 |
| initial add commit | 0.749708 | 3.642872 | 3.901275 | 2.379414 |
| repeat add commit | 0.881072 | 1.752164 | 6.457727 | 4.937386 |

Git remains much faster at most workflows. Full fsck medians are close for opt-in Blood and Git; no strong dominance claim from this run. Current default and opt-in repeat add+commit and restore medians improved compared to the previous separate campaign, but comparator medians also changed. Do not treat those cross-run medians as paired optimization effects.

The matched isolated ADD sixth-edit trials (same control, exact resulting bytes and syncs) showed medians 7.148 to 5.673 s on opt-in large (5 pairs), 10.803 to 7.466 s default (3 pairs); pack read bytes down 36.25%. Resident restore matched isolated 3-pair medians 2.690 to 1.532 s, unchanged pack and worktree bytes/syncs. Both compiled helpers are byte-identical to isolated candidates. Exact paired reports, patches and tests are in evidence archive.

After restore, apparent repository plus retained external intents: Git 83,966,920 B; Go 17,446,375 B; Blood default 137,214,041 B; Blood opt-in 135,125,435 B. Ordinary benchmark includes retained dirty recovery images and external intents; no explicit or automatic compaction. Storage experiment remains separate.

[Qualification](QUALIFICATION.md) contains full native CI (87 native tests, 33 releases, 164 codec and 1204 proof checks), 19 regression suites, opt-in targeted suite, strict fallback, and exact preflight. [Result](result.json) contains all rows, hashes, sample sizes and methodology. The raw timing JSON is unmodified in the evidence archive. Reproduce using saved source manifests, original policy overlay and exact bundles:

```sh
python3 benchmark_final.py --default-bundle /path/default-bundle --large-bundle /path/large-bundle --go /path/pinned-go --preflight-report /path/preflight-result.json --out /path/new-disposable-output --approved-timing
```
No real repositories or live user data in evidence.
