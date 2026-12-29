# Next storage and integration bottleneck: physical allocations and transaction envelopes

Logical parity on a deterministic fixture does not establish disk usage parity.
The compact guide still uses one loose file for every newly created branch,
delta descriptor, map, and request. Tiny records on a block filesystem can
dominate their actual allocated bytes. Git regular GC packs them.

## Bounded immutable transactional segment prototype

Use a separate fixture version; retain exact canonical logical node hashes
and request-backed leaf deltas. Build all new node representations in a
bounded in-memory pending set for a single patch. Same canonical hash must
resolve to exact bytes; if already committed, verify and reuse the physical
representation instead of inserting a duplicate. For duplicates within the
pending set, compare exact reconstructed canonical bytes. No partial visible
HEAD, no in-place data mutation, no release of old requests or unique base.

At commit, write one immutable segment with canonical typed record directory
and payload coverage; include new full/delta node representations, exact
request and new map. Record directory stores kind, canonical hash, offset,
length with no overlap/gap/trailing bytes. Header and directory digest are
bound by the new generation (with complete segment SHA256 and size),
alongside logical map/request addresses and prior generation. Sync segment
file, verify actual installed bytes before publishing, then sync immutable
generation + directory, expected-head CAS, directory sync and readback as
today. Any orphan from a pre-HEAD crash remains harmless; exact retry
deterministically reconstructs and revalidates immutable bytes. Never collect
orphan data by default. HEAD/gen remain separate small records to avoid
circular addressing.

For a bounded pilot, build an invocation-local lookup from the authenticated
pinned generation's ancestor segment directories; enforce fixed cap (e.g.
128 generations, bounded index bytes/record count), same base pack/fixture
ID and exact predecessor binding to genesis, no duplicate node physical
addresses or invalid map/request association. Explicitly list cold segment
integrity as out of selective reads; authenticate demanded record and its
dependencies by canonical reconstruction and request hash; never fallback.
Full scrub verifies entire base and every reachable historical segment's
physical SHA, exact indexed record coverage/address and dependency closure.
Validate older pinned generations against their own ancestors, not an
untrusted newest lookup that could introduce future records. For new
transactions, use current pinned ancestry under guard. A persistent indexed
catalog (authenticated trie or checkpoint) is a later scaling step; do not
claim unlimited history on the bounded prototype.

Qualification: old 101-group fixture tests, 21 historical diff groups,
exact independent container/record directory oracle and raw history, expected
pointer publication, crash seams at pending computation, segment write/sync,
gen write/sync and HEAD boundaries, malformed offsets/duplicates/cycles/
missing dependencies, cold physical corruption and retention of exact
requests. Measure actual enroll/patch/export/diff/scrub, logical and allocated
file bytes and file counts on same corpus, fresh matched groups. Compare
directly to Git after GC, state separate contracts. No actual repository
migration.

## Delivering an opt-in working CLI instead of endless format experiments

Once this storage architecture is qualified, design the pilot interface
separately from v2 ordinary commands. A managed workspace needs an explicitly
created version/marker, safe caller-supplied exact range API, durable generation
authority with independently retained pin, path/file mode policy, init/
enroll/status/export/log/diff and guarded recovery. Use safe snapshots and
round-trip raw Git import/export before real repository adoption. Enforce
that existing v2 commands reject the new format without mutation. Document
upgrade/rollback as an export into a fresh repository, not an in-place rewrite;
no implicit migration or default activation. A first pilot can be restricted
to Linux and length-preserving known-range edits with an explicit refusal
for unsupported operations; retain actual general CLI qualification unchanged.

## Tracked implementation tickets

- [WG-09: Immutable transaction segments](https://github.com/suttonwilliamd/pebble/issues/46)
- [WG-10: Explicit opt-in managed native CLI pilot](https://github.com/suttonwilliamd/pebble/issues/47)
- [WG-11: Lossless managed workspace Git interchange and migration pilot](https://github.com/suttonwilliamd/pebble/issues/48)

These are scoped follow-ons to existing WG-04–WG-07 design tickets and
PB-BLD-09. No default capability, production migration or automatic GC
is authorized by any ticket.
