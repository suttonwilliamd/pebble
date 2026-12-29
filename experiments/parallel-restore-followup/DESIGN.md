# Restore fast enough to be a real alternative to Git

Design proposal only. No implementation or performance claim. Existing strict
restore promises remain default; no change to published source or format
is proposed without review and separate format/compatibility qualification.

## Why this is architectural

In the measured fixture, one 16 MiB file and five revisions yielded 15 full
graph checks and more than 1 GiB ordered reconstruction in an earlier
instrumented restore. Current strict graph verification performs address,
physical-copy and whole-file checksum validation across entire reachable
history, repeatedly at recovery/transaction boundaries. This is stronger
than just fetching the requested version. A new worktree operation therefore
scales with history it will not change, not only bytes it installs. Hardware
SHA256 accounted for ~74% CPU in the latest profile. The bounded concurrent
experiment had overlapping latency ranges and is not a shipping improvement.

Do not fix the number by dropping a verification step, trusting mtime/size,
assuming that merely having a content-addressed filename authenticates bytes,
or disabling journal/durability safeguards. Git's small local restore timing
is a comparison of actual operations, not equivalent integrity guarantees.

## Proposed future opt-in: sealed store, verify on access

Retain `strict` as today's mode. Explicit opt-in `sealed-access` would make a
different promise: a verified published generation and exact target bytes
before mutating the worktree; unread historical data is not physically
scrubbed each restore. `fsck --full` retains the exhaustive audit of all
objects/copies/history, reports latent corruption and reconstructs all raw
manifest checksums. A sealed opt-in mode must say this difference in CLI
help, repository inspection and crash/recovery documentation.

1. At publication, perform strict validation of new immutable objects and
   closure. Canonical pack/index descriptors bind typed object IDs to byte
   ranges and lengths, pack digest, verified manifest raw checksums and
   graph dependencies. The generation records exact canonical inventory,
   ref/index identities and parent generation. Verify catalog/index bounds,
   uniqueness of IDs, canonical ordering and all manifest semantic rules.
   The local authenticated certificate is never accepted from an untrusted
   fetched remote without verification against actual canonical objects.
2. Make published pack files genuinely immutable, not merely chmod 0444.
   On supported Linux filesystems, fs-verity is a potential backend: it
   seals a file with a Merkle tree and checks data read against its measured
   digest. Pin the expected digest in the authenticated generation and
   verify the opened file descriptor's measurement on access; a valid
   substituted pack with the wrong digest must be refused. Use a trusted
   external integrity anchor or locally protected verification key as
   appropriate to the declared threat model. A catalog signature alone
   does not establish that the bytes at a pathname are currently correct.
   See [Linux fs-verity documentation](https://docs.kernel.org/filesystems/fsverity.html).
3. Publish new immutable pack/index and sealed catalog by durable sync +
   atomic generation/ref transitions. Never reclaim an older generation
   while an in-flight reader or journal can depend on it. Recovery checks
   generation identity, publication order and durability as today. An
   incomplete publication must remain unreferenced or recover explicitly.
   A pack rebuild or GC publishes a new verified generation; it never
   silently swaps bytes under a previous identity.
4. A normal restore authenticates the current generation/ref and staged
   intent, resolves the requested path, checks its directory/manifest
   dependencies, reads selected typed chunks, reconstructs and hashes the
   exact target, stages it durably, and performs the **existing** foreign
   edit/recovery checks at every rename boundary. Pin immutable pack
   descriptors across the operation, recheck generation/ref/index changes
   at transaction gates. Check target object's addresses and pack integrity
   while reading. A missing or wrong target chunk always fails before
   installing incorrect bytes; no fallback to arbitrary stale data.
5. Refs/index are mutable and need independent consistency and stale-write
   checks. If the integrity anchor, pack protection or generation cannot
   be authenticated, reject sealed-access or explicitly fall back to strict
   mode before any mutation; never silently fall back to weaker trusting
   state. Windows/other filesystems need a proven equivalent backend or
   strict default. Merely renaming a read-only pack is not equivalent.

**Threat boundaries:** fs-verity authenticates data read against a chosen
digest; it does not scrub unrelated unread pages, reject directory entry
replacement by itself, or stop an actor controlling both binaries and
trust roots. The repository must model local accidental corruption, hostile
external edits, remote inputs, same-user hostile writes, and privileged
attackers separately. Trusted local keys outside the repository cannot
protect against arbitrary code running with the same key access. The
opt-in contract intentionally changes the time at which unrelated latent
corruption is found. No claim that authenticated packs alone preserve
today's full-history-at-each-boundary contract.

## Small safe experiments that might still preserve strict behavior

- Graph-local exact ordered SHA256 prefix memoization. Hash a verified
  sequence of typed chunk IDs and lengths into an ordered prefix for a
  given manifest. Save cloned SHA256 states at bounded boundaries only
  after a manifest's full raw digest succeeds. A later manifest can reuse
  its longest identical verified sequence prefix state while independently
  re-reading and re-verifying **every physical occurrence** as today.
  A different address, length, order, byte count, missing physical chunk,
  malformed duplicate or pack error cannot be skipped. Retain original
  logical budgets and limits; validate via comparison to legacy ordered
  digest, including alias/page boundary and forced cache eviction. Partial
  prefix state carries buffered bytes and total length; it must be cloned
  with the hash implementation's supported API, not guessed algebraically.
  No ability to combine arbitrary independent SHA256 chunk digests into
  standard whole-file SHA256 is assumed. New tree-hash formats could make
  that compositional but require deliberate format evolution.
- Reduce repeated working-image hashing only if the same authenticated
  bytes from the same read are already used at that **same logical
  checkpoint**. Audit actual transaction call graph and identify adjacent
  readers that can share a single stream's validated hash. Do not reuse a
  hash across rename, external callback, recovery or foreign-write check,
  and don't use filesystem timestamps to stand in for fresh bytes. Holding
  an open descriptor alone does not stop arbitrary independent writers.
  If a duplicate check is separated by a mutation opportunity, retain it.
- Avoid more implementation until benchmark evidence supports these
  candidates. Measure profile's typed versus raw SHA components separately
  and actual working-image reader bytes per restore. A same-policy prefix
  experiment can only avoid the raw hash computation for shared verified
  prefixes, not all physical reads; its upside is smaller than redesigning
  normal access around a validated immutable generation.

## Acceptance plan and migration

- Maintain old reader compatibility for strict mode; sealed format either
  interoperates safely with old readers or advertises a required version
  they fail closed on (no quietly misleading mixed-reader repository).
- Test power interruption at every publication/fsync/rename/status boundary,
  foreign edit and concurrent ref/index update, journal recovery through
  an interrupted generation publication, stale reader+GC, pack replacement,
  pack truncation/corruption, forged catalog, wrong/rolled-back trust root,
  missing object and unsupported filesystem. Compare normalized histories,
  exact target bytes, HEAD, refs and unrelated files. Corrupt unread
  historical chunk: strict restore fails as today; sealed access may
  restore an unrelated valid target under its **documented** policy, and
  full fsck must identify corruption. Corrupt read chunk: both modes refuse
  invalid installation. Strict and sealed modes must preserve recoverability.
- Start a disposable benchmark branch with 1/5/100/1000 revisions and
  16 MiB/1 GiB binary (plus normal text) fixtures. Compare default strict,
  explicit sealed-access and local Git on same data with warm/cold
  filesystem, separate pack creation/strict initial scrub and full fsck
  timings, repeat restore and repeated transaction costs, memory/disk
  overhead. Report ranges and actual threat/validation contracts beside
  the performance comparison. Do not advertise a sealed access speed as
  strict restore improvement.
- Gate on no data loss or semantic disagreement under faults first, then
  demonstrable sublinear history scaling on restore. A useful early target
  is restore time approaching actual bytes read/copied and constant
  generation verification rather than multiplying full history by the
  number of mutation boundaries. This is a target, not a result.
