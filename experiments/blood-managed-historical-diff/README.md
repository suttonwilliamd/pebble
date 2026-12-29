# Selective authenticated historical byte-range diff (experimental)

Extends the isolated managed multi-file prototype from
`42a421a2914458c45fc8affa5aa2f1e834cad28e`, retaining its exact on-disk format,
update API and crash recovery. This is a read-only extension, not production
Pebble or an unmanaged worktree diff.

`managed-diff diff-pinned FIXTURE OLD_GENERATION NEW_GENERATION` verifies both
pinned generation addresses and their canonical path tables (same fixture ID,
path set and lengths). Walks only unequal extent-tree pairs, checks each
demanded old/new node address and shape, and reports exact contiguous byte
ranges (zero-based offsets, lengths, sorted by canonical path/offset).
Adjacent runs across leaf boundaries are coalesced; equal or reverted
snapshots return no changes. Output header is `DIFF <range_count>
<authenticated_node_bytes>`; subsequent lines are `<path> <offset> <length>`.
The output is bounded at 16,384 ranges across all files; overflow or malformed
or missing demanded data fails before emitting any result. No file writes,
refs or repository changes.

Equal addresses establish equal logical content, **not present physical
availability or integrity of cold nodes**. An unchanged subtree is not read.
Both endpoints are explicitly pinned by the caller, under the same cooperative
private fixture and fault assumptions as the prior prototype; no external
protected authority. Strict scrub still reads and checks every file, and the
cold-corruption negative test demonstrates the distinction. The CLI still
requires a valid current HEAD while reading historical tokens. No add/delete,
resize, rename, symlink or mode changes under this fixture contract.

## Verified results

Native Blood 0.0.26 / Clang 19 release SHA256
`40b01d45e6101a5cff593276213e34db4f9bb38cb56350f18ab3586cfda9377d`.
Two independent 21-group runs produced byte-identical JSON: all 16 ordered
small-generation comparisons (including no-op, both directions, crossing
a leaf boundary, and reversion), demanded/cold corruption, missing token,
range-bound refusal with no partial output, and all 36 ordered comparisons
between six actual multi-asset generations. Independent Python byte-range
oracle compares actual bytes in 4 KiB blocks without using the Merkle tree;
six full scrubs verify all historical raw files in each test. Prior 33-group
regression, including 9 real SIGKILL and 9 injected crash seams, passed
with byte-identical results to the pre-diff executable.

In the actual two 16 MiB asset + source fixture, every adjacent revision
reports exactly 3 changed ranges and authenticates 273,512 node bytes across
both endpoints; first-to-last authenticates 1,331,560 node bytes with 11
ranges. Equal-generation comparisons read zero extent-node bytes. These are
logical authenticated node-byte counters, **not** measured disk I/O, latency,
or a comparison against Git.

Reproduce with the previously documented deterministic seed:
```sh
blood build --release --offline -o managed-diff
python check_diff.py ./managed-diff --seed seed.bin --report result.json --work ./timing
```

Next benchmark actual initial snapshot bottleneck, measured in the preceding
managed-vs-Git benchmark: 3.774s vs 1.329s stock Git. Explore an opt-in
generation-bound immutable initial segment and canonical location index
with authenticated random reads, preserving strict full scrub and actual
crash/ack validation. No production format migration or weakening of
verification.
