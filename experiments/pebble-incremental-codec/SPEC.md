# IV01 experimental canonical integrity metadata codec v1

Standalone data-only Blood helper. Not a Pebble repository format marker, not an active capability, not a trusted authority or proof that a physical object exists. This is the first codec/map slice of the explicit incremental integrity design. Existing v2 writer, reader and integrity semantics unchanged. The caller supplies a root; proof success says a particular canonical path/value is committed by **that root**, not that the root was authorized, live or fully admitted. No secret, network, repository open/write, deletion, generation activation, latency claim or default policy change.

## Binary frame and typed addresses

All integers unsigned big-endian; bytes exact, no trailing accepted. Frame: ASCII `PBIC` (4), version u8=`1`, record-kind u8 (below), payload length u32, exact payload (≤1,048,576 bytes), checksum 32 bytes = SHA256(`PBIC-check-v1` + NUL + header+payload). Record address is kind u8 + SHA256(`PBIC-address-v1` + NUL + entire frame with checksum); displayed `ic1:<kind>:sha256:<64 lower hex>`. Empty map or absent internal predecessor is **only** kind zero + 32 zero bytes (`empty`); nonzero kinds require nonzero digest. v2 typed IDs use existing kind 1..6 + digest32; optional typed ID sentinel only entire zero; these are not IV01 addresses. Every record decode validates fields, exact grammar and byte-for-byte canonical re-encode as well as checksum. Canonical check/typed digest not a signature. `bytes` below uses u32 length then exact bytes; text is strict UTF-8 and validated canonical path/ref syntax where applicable. UUID 16 nonzero bytes, validator u32 >0 is version token not proof validity. No system secret used.

| Kind | Name | Payload layout in order |
|---|---|---|
| 1 | Segment | raw segment digest32, physical length u64 (1..1GiB), count u32 (1..100,000), inventory map root address, seal algorithm u8 (0 absent/1 32-byte SHA256 seal digest), seal digest32 (zero iff absent), validator u32 |
| 2 | Receipt | typed v2 object ID, segment descriptor address(kind1), independent range descriptor address(kind7), offset/stored/raw u64 each, codec u8 (0 raw,1 bounded zlib), validator u32, semantic-summary digest32, dependency count u32, sorted distinct typed IDs |
| 3 | Patricia leaf | scope u8, key bytes (1..4096), value-domain u8 (1 IV01/2 v2), value-kind u8, value digest32 |
| 4 | Patricia branch | scope u8, prefix bits u32 (0..255), masked prefix32 (all suffix bits zero), nonempty distinct left/right map child addresses (kind3/4; at depth255 both leaves) |
| 5 | Generation | repo UUID16, epoch u64 (≤2^63−1), previous generation address, validator u32, mode u8=1 (experimental AOD token only), objects/segments/refs map root addresses, symbolic HEAD text, optional v2 target commit, optional staged tree and staged-base commit |
| 6 | Journal | repo UUID16, old/new epoch u64 (exact +1, no overflow), old/new generation addresses, operation u8 (1 stage/2 commit/3 compound), nonzero external intent digest32, count u32 ≤4096, sorted distinct segment descriptor addresses |
| 7 | Range | typed v2 object, offset/stored/raw u64, codec u8, exact stored-byte SHA256 digest32 |

Receipt/range u64 range checks use subtraction after bounds check, no overflowing offset+length. Raw envelope size limits match v2 MAX_CHUNK/MAX_META+header; raw codec requires stored==raw; zlib stored≤raw+65536. Physical bytes not read, decompressed, or hashed here. Receipt dependency set maximum4096 (explicit experimental bound; larger valid v2 closure requires future adapter or explicit fallback). Sorted by type then digest, unique, no self-reference. Structurally allowed edge kinds: chunk none, page one+ chunk up to v2 page entries, manifest page, tree manifest, commit exactly one tree and zero..64 commit dependencies, tag exactly one typed ID. This **sorted distinct set** is not the ordered v2 semantic record (repeated chunk refs, ordered parents, path/mode/length, raw SHA, link target and other semantics remain in canonical object and future admission). Semantic-summary digest is opaque, not verified by codec. Actual root membership, every range, inventory cardinality/non-overlap, physical duplicate validation, stored hash/decode/typed SHA and manifest reconstruction are IV03 admission gates.

### Avoiding circular hashes

Segment inventory must **not** be a map of receipts that refer to the segment descriptor itself. Kind7 Range commits independent typed identity and raw/stored range/codec/stored-byte hash without segment address. Inventory scope5 maps typed object key to exact Range address. Segment kind1 commits inventory map root and raw segment digest. Receipt kind2 then commits segment and range addresses. `bind` checks exact receipt object/range/segment/codec/validator relation, range within segment length, and authenticated **value** inclusion of the exact Range for the typed object key under supplied segment inventory root. It does not assert existence, full inventory validation, seal support or actual stored-byte SHA.

## Compressed canonical Patricia map

Key digest = SHA256(`PBIC-map-key-v1` + NUL + scope u8 + key bytes framing). Five independent scopes:

1. object key exact v2 typed ID → IV01 receipt (kind2)
2. segment key exact raw segment digest32 → IV01 segment descriptor (kind1)
3. canonical ref name → v2 typed target (heads requires commit; tags may target native kind)
4. canonical path → v2 manifest (kind3)
5. inventory key exact v2 typed ID → IV01 range (kind7)

A canonical tree constructed from valid leaves at the first differing key-digest bit has exactly two nonempty children per branch and masked common prefix. No uncompressed 256-level empty skeleton, no duplicate leaves. Hash/typed-key collision between different canonical keys is refused along queried path. Proof path root to terminal validates each frame and exact expected child address, scope, strictly increasing branch prefix lengths and relation to parent/direction, terminal leaf exact key or divergent prefix. Nonmembership terminates at mismatched authenticated branch prefix, different leaf, or empty root; extra/missing/reordered nodes fail. Untouched sibling subtree is opaque address; this is not a global map validity proof for a malicious arbitrary root. Initial trusted root must have been built and admitted by independent canonical construction; subsequent updates derive exact new immutable nodes with sibling roots unchanged. Future authority must bind actual generation/root, not self-checksummed caller data.

Proof file: ASCII `PBIP`, version u8=1, count u32 ≤257, count repetitions of framed record as u32 length + bytes; total ≤2MiB. Frames themselves checksummed and address verified against expected root/child. `prove` checks key membership only; `prove-value` checks **exact complete leaf address** (domain/kind/value included). `update` verifies old path, then inserts/replaces one leaf and rebuilds affected immutable ancestor path; emits exact new root and hex frames in child-before-parent order. Identical value is true no-op (no emitted nodes). No map delete, disk writes, mutable map root or compaction. Independent Python oracle reconstructs whole map from sorted key digests after every incremental update, proving deterministic root equality with no timing claim.

## Generation and journal structural check

Genesis epoch0, empty predecessor/maps/target/staged state and `heads/main`; subsequent generation has typed predecessor kind5. Optional staged-base equals target when staged tree present (unborn base zero), neutral requires no staged-base. `transition` verifies actual canonical old/new generation addresses, journal exact old/new epochs and roots, previous pointer, unchanged UUID/validator/mode/symbolic HEAD. Stage leaves HEAD/refs unchanged and stages typed tree; ordinary commit requires staged old state, changed typed commit target/refs root, neutral new stage; compound requires neutral old and new stage. This checks structural transition only, never performs CAS or durable transaction, proves actual map root membership, authorized selection, commit/tree links, new segments in roots or old/new reference closure. Those need IV02 trusted epoch anchor + IV03/IV04 admission + IV05 coordinator, and full independent strict scrub. No root address supplied by mutable disk treated as trusted.

## CLI (reads disposable record/proof fixtures only, stdout result)

`inspect RECORD` prints typed IV01 address; `roundtrip RECORD` prints canonical binary frame; `prove ROOT QUERY_LEAF PROOF` prints present/absent; `prove-value` prints exact/not-exact; `update ROOT QUERY_LEAF PROOF` prints new root then new node hex; `bind SEGMENT RANGE RECEIPT INVENTORY_PROOF` prints structural-only success; `transition OLD NEW JOURNAL` prints structural-only success. Bad input nonzero, no success output. This CLI has no repository path command or writes. Bounded ordinary file reads. All inputs should be experimental fixtures.
