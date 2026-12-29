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

## Experimental PCS01A conditional chunk/page frontier (isolated prototype)

The separate data-only command is:

    pebble-integrity-codec frontier-relative <prior-object-root> <prior-segment-root> <PBFA fixture>

No repository, marker, authority or physical pack is opened. The caller must
establish both prior roots independently from the same trusted semantic
admission history. This condition is not proven by the command, nor does
success establish current physical availability of any off-path old bytes.
Input PBFA v1 is magic/version, policy digest SHA256 of the exact string
PCS01a-chunk-page-raw-v1, prior typed object and segment roots, BE u32
admission count <=128. Per admission, u32 length-framed actual v2 raw wire,
canonical IV01 Segment, Range, Receipt, inventory/segment/object PBIP proofs,
BE u32 child count and length-framed child Receipt and PBIP membership proof
pairs sorted distinct by typed ID; trailer SHA256(domain PBFA-frame-v1 + NUL
+ exact preceding bytes). Total input <=16 MiB. Only kinds 1 chunk and 2
page, codec 0, exact one raw record at offset 0, no kernel seal claim.
Scope child receipt proof binds to the explicitly supplied previously
admitted object root; this slice does not reopen old physical segments or
prove independent cross-map authority. Exact typed semantic child length
checks every ordered page occurrence, including valid repeated chunk IDs.
Receipt dependency list is sorted distinct actual referenced IDs. Summary
SHA256(domain PCS01a-semantic-v1 + NUL + typed ID + BE u64 total + BE u32
occurrence count + ordered typed IDs/BE u64 lengths). Validator u32 0x50435301.
A segment and object mapping must exist together; exact same values are
no-op, half-state/new location/rebind refuses. No duplicate admissions in
one frame. Both maps append/update only exact fresh leaves; no removal.
Each witness is against current root after preceding admission.
Output PBFO v1: magic/version, same policy, object and segment roots,
BE u32 map node count, u32 length-prefixed canonical IV01 map nodes (includes
single-leaf inventory for every new record); checksum SHA256(domain
PBFO-frame-v1 + NUL + prefix). Source raw and receipt/descriptor/range frames
are provided by input, not emitted again. Output nodes <=8 MiB framed.
Validation failure emits no result; stdout write errors are not durability.
Empty batch is exact no-op. Output is only a conditional transition witness,
not a repository seal. This does not optimize v2 whole-manifest SHA256.

Independent check_frontier.py uses actual v2 chunk/page canonical fixtures
and full Patricia rebuilds from the existing independent check_oracle
module. Run with explicit built helper and --report, optionally
--include-boundary, 1000 random default cases after fixed negatives. With
--vectors-only --cases <=32 it builds expected vectors only and never
invokes native code; output is explicitly native_executed=false,
verified=false. The reduced closure qualification of this exact Blood source
executed 27/27 native definitions, 1009 positive and 27 negative actual
frontier differential cases (including max chunk), and the unchanged 1204
IV01 external checks. Separate strict graph correspondence confirmed
that old off-path disk corruption is detected by strict full verification,
not by a conditional prior-root receipt. This is isolated data-only
qualification, not a production capability or performance claim.

## PCS01B actual guarded packed observation (source-only prototype)

The isolated follow-on command is:

    pebble-integrity-codec inspect-packed-observation <absolute-private-disposable-v2-repo>

Native source captures actual bounded raw v2 PBPACK/PBINDX/PBCATL, metadata
and ref bytes under already-existing worktree.guard then write.guard, with
no lock creation. The ordinary strict fsck_core is executed under those
same guards, then every retained raw file and identity/namespace rechecked.
Only raw, packed, complete-derivation, unique physical IDs, <=64MiB pack+
index+ref bytes, <=64 packs and4096 records, private same-owner ordinary
files and directories; unsupported loose, compressed, duplicate, pin,
journal, legacy lock, completed-restore, temporary or foreign metadata
refuses. No old marker, default, authority, or writer changes. Checked
guard release, then project ONLY immutable captured resident bytes; no
post-unlock source reopen or current-state assertion. Read-only and full
strict work paid, not an optimization. Root/admin simultaneous malicious
mutation and restoration outside the cooperative guard contract is not
claimed prevented.

PBPO v1 output is magic/version, policy SHA256 of ASCII
PCS01b-v2-packed-observation-v1, four directory pins and two guard pins
(each nine BE u64: dev,ino,mode,uid,gid,nlink,size,mtime-ns,ctime-ns),
length-framed index-state, metadata count and name/pin/value frames, ref
count and corresponding raw frames, pack count and each ordered name,
pack/index pin, whole physical pack SHA (includes footer), exact index SHA,
canonical IV01 Segment, range count and canonical Range/PBIP proof for
every actual physical record. The Segment's digest is WHOLE physical pack,
not the pack filename/body SHA. Segment inventory authenticates exact byte
offset/length and stored hash. Last object and segment Patricia roots,
sorted receipt list and checksum SHA256(domain PBPO-observation-v1 NUL
+ exact prefix). Output bounded16MiB. Receipts are a **projected** typed
chunk/page semantic object map; all six actual object kinds contribute to
physical segment inventory and ordinary strict graph verification, but
manifest/tree/commit/tag receive no new semantic receipt. Whole v2 stream
checksum remains strict. Distinct validator0x50435302. Byte-exact checksum
is a historical observation token, not a durable writer epoch or authority.

Current native scope is capture only; no native previous-root input or
append command. Independent check_packed_observation.py plans actual
existing native init/add/commit→new edit/add→commit, compares full native
output and actual raw bytes/pins/roots with independently regenerated
Patricia maps, reconstructs prior projected roots from physically retained
old pack subset at successive observations, and exercises explicit existing
native recovery, corruption/refusal, guard/race/SIGKILL cuts. That external
append comparison is an observational test only, not a writer authorization.
No legacy reader is blocked by this sidecar; future protected epoch
authority/capability must use isolated new storage and old reader refusal.
Isolated reduced closure actual native qualification passed (29/29 native
definitions, 24 real packed observation/recovery cases and 15 additional
guard/ref/namespace/historical-release cases, 1009 positive and 27 negative
PCS01A regression and unchanged 1204 IV01 oracle cases). No protected
epoch, production capability, native append verification or speed claim.
