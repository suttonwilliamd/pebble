# IV09 managed binary extent identity (experimental)

The v2 asset hash commits raw file bytes, so a localized binary edit still
requires hashing the whole logical file to establish the new v2 identity.
This standalone Blood prototype explores a **different** managed-asset
identity, not a replacement v2 digest or a Git benchmark. No repository
commands, real data, existing formats, or default policy are changed.

## Wire and proof contract

All integers are unsigned 64-bit big-endian. Block size is 65,536 bytes,
asset size at most 128 MiB. Split a nonempty file into fixed indexed blocks;
only the last is short. Hash each leaf as SHA256("PBEXT1-leaf\\0" ||
index || actual byte length || bytes). Tree nodes split the extent count
into floor(n/2) and the remainder deterministically, and hash
"PBEXT1-branch\\0" || start index || extent count || left || right.
The empty tree is SHA256("PBEXT1-empty\\0"). Outer root is
SHA256("PBEXT1-root\\0" || total byte length || block size || tree digest).
Domain strings have literal NUL terminators.

The patch input has eight-byte magic PBEXT1 followed by two NULs, then
total length, index, intra-leaf offset, patch length, old leaf length,
proof length; then exact old leaf bytes, replacement bytes and 32-byte
siblings top-down. Derive directions/tree shape exclusively from index
and total. Accept only equal-length, nonempty, one-leaf overwrite;
cross-leaf edits can use sequential proofs against independently advanced
roots, **not an atomic multi-leaf transaction** here. Reject extra/missing
proof nodes, incorrect lengths/indices/root/siblings, out-of-bound
requests. Result is 32-byte new root plus exact replacement leaf bytes.
The caller supplies the independently retained trusted prior root; an
attacker-provided root plus proof is not an authority. Unchanged bytes
are authenticated logically by the prior root, but physical corruption
outside the selected leaf is not checked by patch. Full scrub/export
must re-read and recompute, as the cold corruption test demonstrates.

## Measured native experiment

Blood 0.0.26, Clang 19, release CLI SHA256
7d51657685e11c61a7881e3006b88773dcce055aedc59fe590fef472c9ab7156.
Existing 16 MiB benchmark seed SHA256
7308d10c21d77e99446deae2aec2b7a174b7bb38587916c0a94051a2b8c12993.
The fixture uses Python random.Random(20261228).randbytes(16777216);
five exact 4,096-byte XOR revisions at the existing benchmark offsets.
Python independently rebuilt the tree from full raw bytes, compared
native full roots and patch roots, reconstructed all updated raw bytes
from native leaf output and compared to full expected bytes. 156 checks
passed in each of two runs, including 100 randomized edits, empty and
short/non-power-of-two trees, sequential cross-leaf edit, invalid
framing/proofs/old bytes/roots, stale proof, and unrelated cold corruption.

Same native CLI, same final edit, 31 randomized serial warm pairs per
run (taskset CPU 1, then CPU 2). Complete full-file root computation
versus authenticated patch **with old proof/extent already prepared**.
Full path reads 16,777,216 input bytes. Patch reads 69,944 (65,536 old
bytes + 4,096 patch + 256 sibling bytes + 56 header), 99.58% less, and
emits the new 65,536-byte leaf plus root. Full median 33.79 ms, patch
2.94 ms, paired median speedup 11.84x, 31/31 wins. Independent repeat:
31.85 vs 2.44 ms, paired median 13.90x, 31/31 wins. Raw measurements,
including outliers, in result.json and repeat.json. Timing includes
native CLI launch and reading/writing the above request/response, excludes
initial enrollment/proof generation, constructing the full new file,
directory traversal, durable storage, and integrity scans of cold extents.
No end-to-end commit, restore, Git speed, or production performance claim.

## Reproduce

Install the native toolchain, run blood build --release -o pebble-extent
in this directory. If the existing seed file isn't available, generate
the exact deterministic fixture:

    python -c 'import random;open("seed.bin","wb").write(random.Random(20261228).randbytes(16777216))'
    PEBBLE_SEED=seed.bin taskset -c 1 python check.py

The script uses temporary files and checks exact outputs; no production
repository participates. Set a different permitted CPU to replicate
independently. Verify the seed SHA in reports.

## Next design gates

A durable managed-asset service must enroll and freeze an explicit
generation, retain protected authenticated roots (including file identity
and policy), store leaf/persistent tree records, and require optimistic CAS
of the generation with crash-safe publication and exact replay. A watcher
or timestamp cannot authorize a claimed edit. Unmanaged editing must
fall back to full capture/validation. Batch multi-extent transaction and
append/truncate/insert support require separate canonical semantics and
tests. Raw export and Git bridge reconstruct and hash every byte; cold
scrub must catch unselected corruption. Until those gates pass, this code
remains isolated and no native v2 strict validator is weakened.
