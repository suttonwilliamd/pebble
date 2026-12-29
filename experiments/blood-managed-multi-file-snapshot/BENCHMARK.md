# Scoped managed multi-file snapshot benchmark versus Git

**Experimental native managed known-range patch API, not the normal Pebble CLI.**
Two distinct 16 MiB pseudorandom binary assets and a 4 KiB source file, six
atomic snapshots, five edits of 4 KiB in each asset plus one source byte. Real
native patch commands and real Git commits. Each test has all historical file
bytes checked independently; no synthetic throughput estimate.

| Lane | Initial 3 groups, five-edit median s | Independent 5 groups, five-edit median s | Confirm range s | Confirm initial snapshot s | Retained bytes before Git GC | Retained bytes after Git GC |
|---|---:|---:|---:|---:|---:|---:|
| managed | 0.327 | 0.349 | 0.277–0.805 | 3.774 | 34,348,093 | n/a |
| git-stock | 8.238 | 8.132 | 6.937–8.399 | 1.329 | 201,420,033 | 33,645,381 |
| git-fsync-all | 7.881 | 9.757 | 7.364–10.505 | 1.749 | 201,420,067 | 33,645,415 |

Across eight matched serial groups, managed won every five-edit total against
both Git settings. Independent group's **within-group median Git/managed ratios**
were 22.72× stock and
21.10× explicit fsync-all.
Initial group's paired ratios were 23.43×
and 23.00×.
The native initial enrollment **lost** to both Git settings, and standard Git
packing produced a slightly smaller store than the managed loose extent graph.
Standard Git GC ran outside the timed five edits, with confirm medians
11.46s and
11.54s; Git's complete
history was then verified again. No claim that managed storage beats packed Git.

## Boundaries

- Same deterministic bytes on the same Linux host/volume; sequential fresh fixtures,
  randomized lane order per group, two independently seeded order schedules
  (912 and 29126), no forced cold-cache flush. Git 2.56.1, native
  Blood 0.0.26 / Clang 19, binary SHA256 `a005bb07b7ca457b1637f787130a42b3f684a8ca2b2b3d62895c02beecf4a0f2`.
  Host system: Linux-6.18.64-x86_64-with-glibc2.41; 9 logical CPUs.
- Five-edit time: managed reads an externally prepared exact known-range request,
  verifies affected old paths and publishes an atomic fsynced generation.
  Git applies the identical byte ranges to the live worktree then runs real
  `git add -- assets src` and `git commit`. Both input preparation and full
  verification are outside the timing. Initial time is managed enroll vs
  Git add+commit with source input prepared before timing, excludes init/fixture creation.
- Isolated Git config: no global/system settings, auto GC and maintenance off
  for both lanes, stock other settings, second lane explicitly sets
  `core.fsync=all` and `core.fsyncMethod=fsync`. These settings do not establish
  an identical power-loss contract. Managed assumes cooperative private fixture
  writers, an independently retained pinned generation, and trusted explicit
  range inputs. It does not scan a general worktree, enforce all Git semantics,
  or verify unrelated cold subtrees at patch time. Separate full scrub detects
  cold corruption. Previous crash seam tests are process-kill/fault injection,
  not power-loss tests.
- Logical retained bytes sum repository regular file lengths: managed includes
  all generations, immutable maps/nodes, retained update requests and markers;
  Git includes entire .git (refs/index/config/hooks etc.), excludes working
  files, external request/seed inputs excluded for both. Not allocated device
  bytes. No real repository was changed and no production path was activated.
- 24 fresh verified trials, 432 historical raw file checks before packing, plus
  288 repeated Git file checks after its packing. Every managed generation was
  checked against an independent canonical root/ID/node oracle, all 3 files
  exported byte-for-byte and full scrubbed. All retained update requests were
  checked exactly. Every Git history had six commits with identical logical snapshots and raw files,
  passed strict full fsck, and clean status before and after GC.
- Full-workflow integration remains pending; this is a specialized architectural
  result, not a general Git replacement or claim about native add/commit.

## Reproduce

From the prior managed-multi snapshot source, build the native release under
Blood 0.0.26. Prepare the same deterministic seed using Python
`random.Random(20261228).randbytes(16 << 20)`, SHA256
`7308d10c21d77e99446deae2aec2b7a174b7bb38587916c0a94051a2b8c12993`.
Run on a disposable test volume:
```sh
python benchmark_managed.py ./managed-multi --seed seed.bin --report benchmark-first.json --work ./timing --groups 3 --order-seed 912
python benchmark_managed.py ./managed-multi --seed seed.bin --report benchmark-confirm.json --work ./timing --groups 5 --order-seed 29126
```

Next: retain the exact selective integrity contract, add authenticated byte-range
historical diff and address the initial-enrollment and packed-storage losses
with durable batched immutable segments, rather than relaxing verification.
