# Next measured loss: retained history after Git packing

The prior narrow managed API wins repeated known-range edits, but storage after
normal Git GC is a little smaller than managed. The batched initial pack
improves enrollment while adding a canonical location index. Do not call a
large number of loose files or pre-GC Git storage a storage win.

## Technical hypothesis: store the requested edit exactly once

Today each changed 64 KiB canonical leaf is re-materialized and the same
replacement bytes are also preserved in the authenticated request. For a
length-preserving managed patch, represent a changed leaf using a compact
immutable record carrying:

- prior canonical leaf address and expected position/size;
- exact request digest and selected path/descriptor/range intersection;
- exact new canonical leaf content address, verified by reconstructing raw
  bytes from the prior authenticated leaf and verified request payload;
- explicit strict chain depth, cycle check, limits and canonical descriptor.

Do not trust a mutable index or sequence number; the new generation and tree
must remain the authoritative content hashes. Use a distinct experimental
fixture marker/record format. An existing demand must use a single verified
representation, fail closed on corrupt packed/delta records, never silently
fallback. Store the raw request once; avoid storing the changed payload twice.
Bound chain length (e.g. 4), deterministically materialize the full leaf when
the limit is reached, and validate every reconstructed canonical SHA/shape.
Preserve exact retry, full raw history and cold scrub. Full scrub recursively
verifies every reachable delta dependency, exact request digest and all initial
pack records. No deletion/GC of unique source, old request, or base data.

First test the delta-only variant against batched initial pack on same
two-16-MiB + source five revisions, with random overlapping, no-op, reverted,
cross-leaf and deep chain edits, malformed request offsets/path/length,
hash/cycle/depth, corruption/unavailable base/cold sections, failures before
and after publication, actual process kills, same-UID cooperative guard.
Record selected reads, depth, apparent/allocated sizes, real enrollment,
patch/export/diff/scrub latency. Do not adopt if complexity or slowdown does
not justify the storage savings; no claim of packed-Git win from unrelated
samples.

## More ambitious second stage: contiguous initial data + compact Merkle guide

In the current fixture, initial raw data is 33,558,528 bytes; initial segment
store is 33,670,464 bytes. Git's six-revision packed store is 33,645,381 bytes.
Even perfect delta reuse might leave initial headers and index overhead too
large. A compact canonical initial representation could use contiguous raw
asset extents plus per-asset postorder Merkle digest arrays, with bounded
manifest/guide hashing anchored by the new generation. Instead of storing
the leaf's header or branch's canonical body as separate bytes, synthesize
the exact canonical wire from the verified layout (position, total size,
child hashes) and demanded raw leaf content, then verify the requested SHA.
Build the digest-to-location map in memory from the authenticated guide;
canonical deterministic mapping, no timestamp/cache authority. For repeated
identical assets use exact byte/digest-verified dedup, not hash-only acceptance;
scrub validates every physical extent and guide even when not demanded.

This is a design hypothesis, not a measured result. Implement and qualify
one change at a time; preserve the prior batch variant as control, compare
against Git after ordinary GC with identical logical history and explicit
different contracts. The two compact formats would require an opt-in version
and read compatibility/rollback strategy before any actual Pebble integration.
