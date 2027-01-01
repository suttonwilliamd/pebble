# Pebble: current experimental dogfood starting point (Jan 1 2027 UTC)

**Start from `blood-fast-dogfood-multibranch` commit `b27420b753086f0518b98dd413bdb03b65936d49`.** This is the qualified guarded experimental branch, not a production or default format. Do not migrate your actual Git repository, or make Pebble your only copy. Linux native only; Windows users may use Linux/WSL if Blood and native prerequisites are installed (WSL itself not tested here). The initial qualified source passed 598 integrated checks, exact native/Go audits and independent actual performance comparisons. The disposable smoke script additionally passed using that exact compiled bundle: init, add, installed retry, commit, retry, status/diff/log/show, second selected edit, restore with unrelated dirty work preserved, same-tree branch creation/switch and full fsck.

## Build and smoke

Use Blood v0.0.26 and its native LLVM/toolchain dependencies already installed on PATH. This build is offline; it won't install toolchains. Create a separate source checkout pinned at the commit above. Fetch the labs branch and copy `experiments/dogfood-labs-20261231/dogfood-start/build-qualified-dogfood-bundle.sh` and `dogfood-smoke-b27420b.sh` from it into a temporary directory, outside the qualified checkout. The portable build script is currently undergoing clean reproducibility verification; the smoke script was already verified against the exact qualified bundle.

```
bash build-qualified-dogfood-bundle.sh /path/to/exact/pebble-checkout /path/to/new-empty-bundle
bash dogfood-smoke-b27420b.sh /path/to/new-empty-bundle
```

Smoke creates and removes its own temporary disposable repository. For manual experiments inspect the smoke script for exact CLI args and fresh, external mode-700 intent directories. `fast-init-branches` must start in a repository with no prior Pebble metadata. `add` requires explicit `--file` paths (no implicit add-all), commit takes explicit identity/time/message, installed retry uses exact retained intent directory. `fsck` is a full audit. Same-tree branch switch / guarded checkout are limited; up to 32 clean root-level regular replacements for guarded checkout, no general merges/remotes or conversion, no native Windows claim. The generated `.pebbleignore` is shown untracked unless explicitly staged. Keep original project under Git and use an expendable copy.

## What actually improved

- Qualified exact ROCK boundary and memory-bounded directory proof: on bulk 1000-file initial stage+commit, previous native 720ms → qualified158ms; Git47ms in that matched cohort. On existing all-file edit, previous624ms → qualified179ms, Git62ms. These are representative small-file cohorts, not universal speed claims. Same native typed identities and physical/history parity. Full proof checks and explicit full audit kept available.
- New-file expansion index is a strong separate lab: 1000 prior+1000 new files, matched confirmation419.811ms → 219.586ms, Git86.153ms; 598 safety checks and actual alias/retry/graph verification passed. But ordinary all-edit results vary (pooled paired +5.2% wall, +4% CPU; independent A/A also noisy). Not adopted: `blood-fast-dogfood-expansion-index` at `c9628332ac428bc2d5ad52d6d1036f2122a1996b`. Scoped variant `2f3b99233706692437da8bbaf52fb19bf3b63a66` also not adopted due ordinary single regression.
- Broad capture-parent `71dd5986a0b93628efb5c0e7f15cd968f9c10294` confirmed flat gain but nested regression; scoped `03908c4479891704f7b4ac959c268e8b4e4ae2b2` no robust gain. Neither adopted. Parent-stamps `5c2be5c17b17c97dec6feab21342141f0d62cb28`, tree-spelling `dc0449023577423907794de148647b956b47233c`, ASCII portable `bff296e2b6b4a6ef56651c6dc09813eb18fdd91a` all correctness pass but rejected for ordinary performance. Earlier checkpoint covers pack/graph, parallel SHA, memory and chunk envelope experiments and limitations.

Git is still faster on ordinary workflows. The next larger architecture question is whether explicit add snapshot semantics could safely preserve exact captured bytes and recovery while moving independent live-worktree rechecks earlier, without altering the behavior of existing guarded formats. This would be a separate experimental policy, not a silently relaxed check. See raw benchmark/evidence commits and the private unlisted benchmark dashboard.
