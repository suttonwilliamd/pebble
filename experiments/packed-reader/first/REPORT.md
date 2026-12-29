# Read-only packed-session Go Pebble fsck experiment

## Evidence and result

Three serialized randomized trials per implementation of full public CLI fsck on independent byte-identical clones of the previously qualified native 1 MiB + 64 source file five-revision raw-packed repository. No fixture creation/copying/hash verification included in timer; wall time includes process startup. Linux x86-64, warm cache, no eviction/pinning. This is not a Git or native Blood speed comparison, and not a 16 MiB measurement.

| Go implementation | Samples, seconds | Median | Range |
|---|---|---:|---|
| Original | 36.484836, 34.135227, 38.388328 | 36.484836 | 34.135227–38.388328 |
| Strict five-patch | 17.752809, 17.545943, 19.275529 | 17.752809 | 17.545943–19.275529 |
| Five-patch + read-session | 6.780932, 6.798480, 8.036201 | 6.798480 | 6.780932–8.036201 |

Session is 2.61× faster median versus strict five-patch and 5.37× versus original, for this bounded packed fixture. Each invocation exited 0, no stderr, identical stdout “Verified 500 stored objects and all references”, complete file-content tree digest unchanged before/after each run (b39a2721623e7af0297efa4d38d5eeed4f1efa51b128e1be2d76b1f6d11ddab2). Digest is sorted relative file-path bytes + NUL + file SHA-256. All 9 recorded samples completed before 90s deadline.

## Source finding

Baseline Store.load calls packed() for every object read, even with a valid loose copy. packed() rescans namespace and each pack with readPack(). scanPack() hashes every pack byte and checks record framing/address; readPack() also reads and compares the complete derived index, with logical validation fallback. Graph traversal loads every node and manifest reconstruction re-reads chunk payloads; original fsck verifies each inventory ID in a fresh graph. Qualified five-patch VerifyInventory avoids repeated logical closure, but real packs retained strict physical rescans. The read-only session is scoped to Verify/VerifyInventory/CopyFile/verifiedRefs and preserves the full physical proof at both operation boundaries, per-loaded exact bounded typed envelope and every matching packed/loose representation. Each loaded physical pack is reopened through regular(), verifies original file identity/size/mode/mtime and exact record header before reading. Final proof reopens guard directories and marker, checks namespace, index/catalog exact presence and digests, freshly scans pack contents and derived offsets. It is not a persistent cache or a guarantee against an adversary allowed arbitrary simultaneous filesystem mutation. The same existing cooperative immutable publication model remains. Ordinary GetRef still uses strict graph; the residual cost is not hidden. No changes to Pack/UpdateRef/makeDurable publication order or durability barriers.

Full storev2 and repository test suites passed (5.673s, 46.495s). Focused corruption tests include intact and damaged derived indexes, unreachable semantic corruption, duplicate typed address mismatch with valid physical checksum/index, mid-copy orphan/new pack, index/catalog mutation, matching header corruption with restored mtime, unrelated pack mutation with restored mtime, pack replacement, invalid format marker, directory replacement, and loose duplicate damage checked on fresh reads. Output provisional until final proof; no write path or live repo tested.

## Exact artifacts

Original Go binary SHA256 d98fbf932b480c5035af8b50dac9aec34d99f974fe192106e84dac2d30af0402.
Strict five-patch binary SHA256 f4c483ecb7754059e852c7c503d145697304e6dbd00369d1e9c0dc8c1f5b6d82.
Read-session binary SHA256 892761b6a0b7559383d5a0fbc5e5800504ad7a00ea1fc2812c59872ae488d512.
Patch SHA256 9c6459ca7eabb33c4e3b6c363eb404100f372b85e5e2ca1c5b7c811e2f761b4e.
Original raw report SHA256 (before removal of environment-specific fixture paths) 3c890704b3d9d4de40d403331775745f10189d763d1e45621033b9cce54218ad; attached report retains all measured values and uses relative fixture names.

Apply patch only to isolated qualified five-patch Go source. Use pinned native 1 MiB history generation from the first native report; never benchmark an actual user repository. Strict controls and session binaries must be prebuilt. The portable reproduction harness accepts paths and a separate output directory; it is the timed harness with argument parsing and relative source names. Timing requires exclusive measurement slot.

Archive is measured experimental candidate only; do not activate as-is because verifiedRefs also serves ListRefs in mutable operations.
