# WG-12: Publish new native managed generations as Git descendants

The earlier roundtrip preserved a selected imported Git history exactly,
but could not publish edits made in native managed Pebble afterwards.
This extension uses the native Blood managed store and a local Python/Git
object adapter to construct a new immutable Git interchange manifest.
It preserves every original Git object and ID, then creates exactly one
new Git commit for each explicitly authorized new native generation.
It does not write a remote, modify the source, or install into ordinary
Pebble v2. The old manifest remains immutable.

## Use in a disposable workspace

1. Import a supported source Git history using the existing bridge;
   retain the printed external manifest SHA256 and native generation pin.
2. Apply one or more native `pebble-managed patch-files` operations with
   the exact prior pin. Retain each resulting pin independently.
3. Create a canonical JSON metadata file for all of the new generations
   in ascending ancestry order. Each row names the exact resulting pin,
   author and committer (name/email, UNIX timestamp and timezone),
   nonempty UTF-8 commit message ending in newline, and the **complete**
   regular mode map for the fixed asset set. The example is displayed
   pretty-printed for reading; canonicalize it with the command below.

```json
{
  "format": "pebble-managed-git-descendants-1",
  "rows": [
    {
      "pin": "REPLACE_WITH_EXACT_NEW_NATIVE_GENERATION",
      "author": {"name":"Example Author","email":"author@example.invalid","unix":1700000001,"timezone":"+0530"},
      "committer": {"name":"Example Author","email":"author@example.invalid","unix":1700000002,"timezone":"+0530"},
      "message": "Edit a binary asset\n",
      "modes": {"asset.bin":"100644","script.sh":"100755"}
    }
  ]
}
```

```sh
# Execute from the adapter directory; input/output are separate new files.
python3 -c 'import json,sys,bridge; print(bridge.canonical(json.load(open(sys.argv[1]))).decode(),end="")' \
  /absolute/metadata-readable.json > /absolute/metadata.json
META_SHA=$(sha256sum /absolute/metadata.json | cut -d' ' -f1)
NATIVE=/absolute/path/to/pebble-managed
NATIVE_SHA=$(sha256sum "$NATIVE" | cut -d' ' -f1)
python3 descendants.py --native "$NATIVE" --native-sha256 "$NATIVE_SHA" \
  /absolute/new-managed /absolute/original.json ORIGINAL_MANIFEST_SHA256 \
  EXPECTED_CURRENT_NATIVE_HEAD /absolute/metadata.json "$META_SHA" \
  /absolute/new-history.json
# Retain the printed NEW_MANIFEST_SHA256, native HEAD, and new Git tip.
python3 bridge.py --native "$NATIVE" --native-sha256 "$NATIVE_SHA" \
  export /absolute/new-managed /absolute/new-history.json NEW_MANIFEST_SHA256 \
  /absolute/new-export.git
git --git-dir=/absolute/new-export.git fsck --full --strict
```

A valid extension requires exactly the externally anchored old manifest,
the externally pinned current managed HEAD, and exact ordered metadata
for every newly published generation. Full native scrub checks the new
entire ancestor chain; the adapter rechecks every original historical
inventory and byte, every new snapshot and its object identity, and then
the complete combined manifest again before exclusive output creation.
All earlier Git records remain byte-identical in the immutable extension.
Canonical raw trees are reconstructed by walking the original tree
structure (retaining empty subtrees) and substituting only supported leaf
modes and native-derived blob IDs. Canonical raw commits have one parent,
explicit author/committer/timestamps, and exact supplied message bytes.
The separate export still reconstructs from native bytes into a *new* bare
Git repository and performs full strict fsck. The new manifest can be
extended again after additional native edits, under the same total bounds.
No automatic signing: original signature bytes remain unchanged, new
commits are unsigned. No author identity impersonation is intended; use
the appropriate actual identities.

The fixed canonical regular path and file-length contract remains.
Modes may change in the external manifest; the native store tracks file
data, not a live filesystem permission model. Metadata-only revisions
need an actual native generation, obtainable by replacing an unchanged
byte on a nonempty asset. Explicit input limits: 32 total revisions,
128 assets, 64 MiB snapshot, 128 MiB unique historical blob bytes,
8 MiB manifests; per-native patch constraints unchanged. New metadata
rows must provide full modes and exact pins. Dates use positive integer
UNIX timestamps and explicit ±HHMM offsets (up to 14 hours); identities
use bounded safe names and conventional emails. No Git SHA256,
merges, renames, add/delete, resize, symlinks, submodules, network
remote publication, concurrent/hostile-writer guarantees, or in-place
migration.

## Qualification

```sh
python3 check_descendants.py "$NATIVE" /absolute/new-disposable-test-dir \
  /absolute/result.json --oracle-dir ../blood-managed-cli-pilot
```

Independent Git `write-tree` / `commit-tree` creates the expected new
commits using actual edits in a separate Git fixture and independently
provided metadata. Every original/new raw Git commit/tree/blob is checked
against the new bare export, all historical bytes against actual native
exports and independent physical managed-oracle reconstruction. The test
also checks deterministic manifest creation, exact unchanged original
history/source/managed snapshots, stale pins/digests, missing/extra/reordered
metadata, invalid author/date/mode/path inputs, and existing destinations.
No unqualified performance claims.
