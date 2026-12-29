# Combined retained storage: opt-in large policy + compact adds + duplicate restore archive

Untimed fresh disposable synthetic native five-revision fixture, same seed
and exact qualified large-file writer policy as the previous matched
four-lane benchmark. This is a **new combined storage experiment**, not
a new timed benchmark or a claim all components are native: add, commit,
seal, compact and restore are native Blood; duplicate retired-backup
retirement uses the separately frozen explicit Python research sidecar.
No real repository, production/default adoption or upstream mutation.

Source base 5a1ecb5797f3b996aab6f6788a6b4bb9f5e7bb74, tree
aa6bf77ec5e880b368a6968db3a14380b70cacd4. Exact new policy patch
SHA256 fc0ea393095812f281660f0e907d530e47899d6e6feac61490ccc0d933a8c328.
Same qualified new-policy native add binary and byte-identical other
bundle helpers as previous matched benchmark; all used executable/script
hashes verified in harness and retained in raw result.

Fixture: 16,777,216-byte deterministic random asset (seed 20261228),
64 generated source-like files and identical explicit ignore (66 total),
initial commit plus four localized 4KiB edits/source line appends.
Every add's exact full external intent measured, explicitly sealed and
compacted under owner-only 0700 directory and no-GC prototype gate,
independently reconstructed original byte-for-byte, verified exact
unchanged worktree and nonretention metadata during compact operation,
then committed. Native subsequent compact resume reaffirms exact state.
After five commits, physical pack/index/catalog checks and independent
complete graph reconstruction verify every one of the 330 historical
file images and 437 distinct canonical records. All five old compact
intent original recipes independently reconstructed exactly after final
commit. No actual complete full-add payloads retained; old pin and receipt
evidence remains.

Then flip first asset byte XOR255, making a unique dirty 16 MiB preimage
distinct from all committed historical asset images. Actual native nested
HEAD restore returns exact final committed asset; native version-4
retired journal contains both whole dirty images. Explicit frozen
`compact_retired.py` duplicate-retirement research helper removes ONLY
the independent redundant backup; the actual displaced original dirty
inode remains with exact original bytes, inode, mode and mtime. Verify
exact recipe reconstruction of duplicate bytes/mode/mtime into separate
scratch (not in retained storage), all nonarchive repository metadata,
all working files, and all external receipt/compact/commit intent file
bytes + inodes unchanged across sidecar operation. Actual 437-object
physical map identical after sidecar, all 330 historical file hashes
rechecked, all five original intent recipes exactly reconstructed again.
Native public HEAD graph verification and native exact binary show passed.

## Actual retained file storage

These are decimal bytes of actual ordinary files retained; allocated
counts `st_blocks*512`. Repository metadata includes durable pins and
archive when present; external intents include five compact receipts and
ordinary commit intents. Do not include worktree asset bytes, separate
temporary reconstructions or toolchain binaries. Directory block
allocations in this fixture were reported as zero and are separately
recorded; no filesystem generalization.

| Phase | Repo apparent | External apparent | Total apparent | Total allocated files |
|---|---:|---:|---:|---:|
| Five compact native commits, before restore | 17,547,561 | 16,404 | **17,563,965** | 17,715,200 |
| After actual restore, before archive dedup | 51,103,886 | 16,404 | **51,120,290** | 51,277,824 |
| After safe duplicate-only archive retirement | 34,327,335 | 16,404 | **34,343,739** | 34,504,704 |

Actual per-add full intent sizes observed total 84,072,231 bytes,
five compact intent files 1,220 bytes total, all pin+receipt overhead
65,819 apparent bytes. Net apparent reduction in pre-restore retained
storage vs same-history full intent no pin/receipt arithmetic
counterfactual: 84,005,192 bytes. Before archive retirement retired
archive itself 33,556,325 apparent /33,562,624 allocated; after
16,779,774 apparent /16,789,504 allocated. Gross duplicate payload
removed 16,777,216 bytes, net with recipe overhead 16,776,551 apparent
/16,773,120 allocated. The unique 16 MiB dirty preimage still fully
retained, not mislabeled redundant. It is the remaining large
archive cost.

Same-history **counterfactual** with each actually observed full add intent
retained instead of new compact/pin/receipt, plus the actually observed
pre-dedup retired archive: 135,125,482 apparent bytes
(101,569,157 pre-restore full-intent counterfactual +33,556,325 archive);
actual combined retained total 34,343,739 after both explicit safe
research operations. Net apparent reduction 100,781,743 bytes (~74.6%).
This is arithmetic from actual observations, not a separately timed or
simultaneously retained baseline. Do not compare a dirty-preserving
archive to Git history storage as though retention guarantees were equal.
A future content-verified archival delta could be investigated for
unique dirty images, but **not** silently remove or replace their
retained original inode: requires separate design, exact reconstructible
bytes + dependency retention proof, backup policy and explicit user choice.

## Reproduce

With frozen sibling `retention-compact/verify_compact.py` (SHA256
926de92f5b1d4add918c9e2212109dcae84ad1dd9b56105f710b3b0fe659cd6a),
exact qualified large-policy native public bundle and explicitly built
seal/compact research helpers, and frozen retirement sidecar:

```sh
python retention-combined/test_combined.py \
  --bundle /path/to/exact-qualified-large-policy-native-bundle \
  --seal retention-receipt/pebble-retentionreceipt \
  --compact retention-compact/pebble-retentioncompact \
  --retirement /path/to/frozen/compact_retired.py \
  --report retention-combined/combined-storage-results.json
```

Harness verifies every relevant binary/script exact SHA256 before creating
a temporary disposable fixture; refuses different measured helpers.
Untimed. No automatic deletion of archives, no release of GC pins, no
production marker/capability change. Private cooperative namespace/guard
assumptions and limitations from both isolated compact prototypes apply.
Old Go pins are advisory until future retention-aware GC/capability
protocol; do not run compact prototypes on user data or take this as
permission to prune unique dirty preimages.
