# Bounded multi-pack add qualification

No user repository was accessed or modified. Pinned Go original source
`b27e8fbd38d37e4f79c57dc45133321165f36f6e`. Candidate source patch changes
only five Blood source/test files (see multi-add.patch), existing original
branches and measured binaries unchanged. Linux native Blood v0.0.26,
untimed synthetic test; not a speed claim.

Exact generated random seed 20261228, 16 MiB asset, 64 source-like leaves,
one explicit identical .pebbleignore (66 paths), actual 4,252 distinct
canonical objects. Native count cap now covers this fixture, while each
physical append retains previous 4096 cap. Original Go independently
ingested the same fixture.

## Passed

- 4 native transport tests, 2 guarded stage-writer tests, 3 add-workflow
  native tests (including strict deterministic partition roundtrip and
  duplicate at the 4096/4097 boundary rejection); zero lint in each module
  and successful release build.
- Existing 59/59 disposable add workflow integration checks passed using
  the candidate binary.
- SIGKILL after first durable raw 4096-record pack: exactly one physical
  pack, prior neutral index intact. Original pinned Go fsck passed.
- Corrupt existing prefix refused; replaced HEAD refused; stale selected
  worktree refused; explicit between-packs injected failure while resuming
  deduplicated prefix preserved neutral index and immutable pack/index
  bytes/inodes. Existing identical catalog bytes may be re-published.
- Resume: first physical append new=0/reused=4096, second new=156/reused=0.
  Exactly two packs; existing immutable pack/index bytes and inodes
  preserved. Pinned Go exact full staged index bytes and staged status
  output. All 4,252 original Go loose IDs and actual wire bytes match
  independently parsed native physical raw pack envelopes.
- Real competing native add while older intention paused between packs:
  newer stage wins; prior intention refuses stale stage-between-packs,
  newer index unchanged, old resume refused.
- Separate fresh full native add: new=4096 then new=156; exact installed
  resume after later worktree edit reaffirms staging, preserves all index
  bytes and every physical pack/catalog byte and inode, leaves later
  edit unstaged.
- Native commit from disposable complete two-pack stage: exact historical
  commit c3791ee0c2031e93622087016382e79225245cda5b9367a78ed4e7439eab5afb,
  reported 13 file / 6 directory fsyncs. Subsequent independent native
  external reconstruction recovered all 66 files / 16,812,609 bytes;
  large asset exactly matches input bytes; source equals staged version
  and excludes later working edit.
- Separate Python fixture-specific whole physical closure audit passed on
  staged (4252 objects) and committed (4253 objects) disposable stores:
  verify all pack filenames/physical hashes, every typed wire SHA/size,
  exact derived index entries/offsets/catalog bytes, no duplicate/unreachable
  records, typed edges of every chunk/page/manifest/tree/commit, every
  ordered reconstructed manifest raw length and digest, and all 66 complete
  original expected file byte images. This is not a generic replacement
  for Go fsck; it independently covers all physical records and complete
  history closure of this one synthetic flat regular-file fixture.

## Legacy reader limitations

Pinned original Go complete *staged* raw two-pack fsck timed out at the
explicit 600s subprocess budget. Earlier four-patch Go full staged fsck
also hit 120s timeout. Current five-patch Go complete committed fsck
exited 124 at explicit 120s timeout. Original Go historical 16 MiB asset
show also exited 124 at explicit 180s timeout; the old-Go source show
was not run after that bound. These are resource/performance
limits, not demonstrated corruption or successful full legacy fsck.
Both original Go exact complete staged index/status and old Go fsck at
interrupted prefix passed; full physical and ordered closure independent
proof and native historical reconstruction pass. No claim that original
Go full graph fsck or large historical show succeeds on this store. No repeat indefinite checks.

## Binary identity (not artifacts to commit)

- Native add candidate SHA256 0a19d4707667faf52e7b68658f4e4fee7b39760407f674fba26391d7586281c9
- Native initializer SHA256 33cc7061a64092dcca08f6758c2e14cb8aa4eb4da93e011f3ef29f56093d8b60
- Native commit SHA256 2a927a55f9bb6f30b3a119a07d41ea0b7a0b2a8eef5fbbc2fd9e3f62bdc0641b
- Native reconstruct SHA256 29b22f8baa6642a96887f8c7f7ac0d5673299570dceab54a62de76c65ab973f8
- Pinned old Go executable SHA256 d98fbf932b480c5035af8b50dac9aec34d99f974fe192106e84dac2d30af0402
- Four-patch Go comparator SHA256 68f97817f40fd2c12359a6a8fbbcdaba6033720780a2ab382e8eb8fc71530f31
- Five-patch Go comparator SHA256 f4c483ecb7754059e852c7c503d145697304e6dbd00369d1e9c0dc8c1f5b6d82

Reproduction harness includes portable CLI paths, explicit optional
separately qualified comparator and timeout reporting, the independent
physical-byte and whole-fixture graph closure verifiers. Original pinned
full fsck timeout terminated original long-running combined harness before
installed retry/commit, so remaining successful checks were run separately
on equivalent disposable copies and fresh identical initial fixture; they
are not asserted as one uninterrupted suite run.
