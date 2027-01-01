# Exact read-only Studio inspection on fast repositories (experimental feature)
Jan 1, 2027 UTC. Baseline guarded 7fc40d5 and test/portable docs from 70755d6.

## Reproduced blocker and fix

Actual seeded fast v2 repositories refused `commit-meta`, `tree-page` and `review-page` with `version` because they went through the strict-only marker parser. The branch convenience preview hit that actual failure (preserved failure log). This is a product compatibility gap, not a performance result.

Two format source files add an explicit exact incremental-marker route. The original strict marker route and response schema stay intact. The new read-only path takes existing worktree/write guards in the exact full-fsck order (no guard creation), captures metadata and inventory, verifies the entire physical/semantic repository with strict audit, verifies the exact requested commit/tree closure, constructs the same bounded output, independently audits again, repins exact metadata/refs/inventory/guards/root and child directory identity. Output is emitted only after all checks complete; no persistent cache, data mutation, or weaker fast payload policy. This heavier baseline intentionally prioritizes correctness; future optimization may avoid redundant verification only with equivalent evidence. No default or storage format changes.

Isolated release build changes only `pv2-codec` (SHA256 1f042a4733a671bb90c5c31581c8abfb5393e8353bf0826a4e04763da03e4528); remaining exact guarded helpers are copied, not rebuilt. Build script depends on established local qualified Blood toolchain. Not a production release or a recommendation to replace a working bundle until integrated qualification.

## Verified
- 17 actual disposable policy groups, baseline refusals of all three fast queries; candidate metadata/pagination (70 tree entries, 71 changed paths, content+mode/added/deleted, byte hashes); same revision unchanged; malformed ID/page, held write/worktree locks, missing guard, corrupt index/catalog/pack, unexpected loose file/journal/marker refusals; all zero stdout and original bytes unchanged; real mid-read pack mutation detected with only injected bytes changed. All three strict route responses byte-identical to baseline on actual legacy repo.
- Actual verified 400-file Blood source snapshot: seven tree pages, exact paths, byte lengths, Git executable modes and original seed hashes. Independent disposable edit/add/delete review returned three changes and 398 unchanged, exact committed SHA values, no review or fsck writes. Single sample median page 98.6ms, review 100.1ms. These are absolute observations, not same-host speed comparisons; no speed claim.
- Optional `pebble-playground-branch.py` extends the separate seeded playground wrapper with `head`, `list-refs`, `history`, `branch-create SHORTNAME`, `branch-switch SHORTNAME`, exact branch intent resume, and `checkout-plan SHORTNAME`. Preview reads exact committed revision pages, observes current status, repins refs, reports root-only bounded replacements vs nested/addition/deletion/dirty blockers. It does not attempt checkout or authorize a future write. It requires the new isolated codec, not the original guarded binary. Actual tiny branch test passed create/same-tree switch/reaffirmation, clean bounded root native checkout round trip, clean nested native checkout refusal with byte-identical repo, scope and dirty warning, divergent same-tree switch refusal. Original Git source unchanged. No general checkout, merge, restore or portable Windows claim.

## Use only on a disposable seeded playground with the rebuilt candidate
```bash
python3 pebble-playground-branch.py --bundle /path/to/studio-fast-review-bundle --playground /path/to/seeded-playground branch-create lab
python3 pebble-playground-branch.py --bundle /path/to/studio-fast-review-bundle --playground /path/to/seeded-playground checkout-plan lab
python3 pebble-playground-branch.py --bundle /path/to/studio-fast-review-bundle --playground /path/to/seeded-playground branch-switch lab
```
Branch switch remains same-tree/clean tracked only; actual core checkout still has its existing bounded root-only contract. Preview is advisory and never changes a file, ref, or journal. Keep the original Git repository and previously qualified Linux bundle. No native Windows/WSL test.
