# WG-11: opt-in local Git interchange for managed Pebble

This **experimental Linux bridge** uses the actual Blood-native
`pebble-managed` transaction engine from WG-10 for all managed file bytes,
history and full scrub. Python orchestrates a local Git executable and
preserves exact Git object metadata; it is **not** a native Blood Git parser,
a normal Pebble v2 feature, or a Git remote/working-tree replacement.

## Supported contract

- One explicitly selected SHA-1 Git commit and its entire linear ancestry
  (up to 32 revisions, no shallow history or merges).
- Up to 128 fixed canonical ASCII regular-file paths, 64 MiB total snapshot,
  fixed file lengths; regular Git modes 100644 and 100755 preserved in
  the external manifest, including mode-only changes. No symlink,
  submodule, rename, add/delete, resize, path or case alias.
- Each revision may replace one contiguous span of at most 512 KiB
  per path; total serialized patch ≤4 MiB. No-op metadata-only commits
  are represented by an unchanged byte of a nonempty file. All-empty
  metadata-only revisions explicitly refuse.
- 128 MiB total unique historical blob bytes, 128 MiB serialized input
  requests, 8 MiB manifest; the native engine has its own finite catalog
  limits. An unsupported valid Git history is not silently truncated.
- One selected ancestry only: no remote settings, tags/other refs,
  working-tree or index state. Output is a new bare repository with
  the identical original commit tip as `refs/heads/main`. Git commit
  objects are retained byte for byte (author, committer, timestamps,
  messages, extra headers), exact raw trees and regular modes.
  Signatures are not newly validated; their raw bytes are preserved.
- No in-place conversion, network fetch, deletion on failure, or
  existing output overwrite. Exclusive fresh paths outside existing
  repositories. The source is read-only; do not run with concurrent
  writers, untrusted executable, or hostile same-UID processes.
  A failed native mutation/export may leave a **new** partial disposable
  destination; never use such a destination as a migration or backup.
- Manifest includes metadata only (not the blobs). The caller **must**
  retain its printed SHA256 and final native generation token outside
  the managed repo. The manifest is not a signature. Export requires
  the exact manifest digest, exact native HEAD and full pinned ancestry.
  Later native changes require an explicit immutable manifest extension;
  see [WG-12 descendant publication](DESCENDANTS.md). An old manifest
  still cannot silently export an advanced managed workspace.

## Build and run in a fresh disposable directory

Build the sibling WG-10 pilot using pinned Blood 0.0.26 and Clang 19
([instructions](../blood-managed-cli-pilot/README.md)). In this directory,
use Python 3.11+ and a modern local Git with SHA-1 support:

```sh
NATIVE=/absolute/path/to/pebble-managed
NATIVE_SHA=$(sha256sum "$NATIVE" | cut -d' ' -f1)
python3 bridge.py --native "$NATIVE" --native-sha256 "$NATIVE_SHA" \
  import /absolute/source-git EXACT_COMMIT_SHA1 \
  /absolute/new-managed /absolute/new-history.json
# Retain the printed MANIFEST_SHA256 and native pin independently.
python3 bridge.py --native "$NATIVE" --native-sha256 "$NATIVE_SHA" \
  export /absolute/new-managed /absolute/new-history.json MANIFEST_SHA256 \
  /absolute/new-bare-git
git --git-dir=/absolute/new-bare-git fsck --full --strict
```

Preflight reads raw Git commit/tree/blob objects by exact IDs, validates
SHA-1 hashes independently, checks canonical path/mode shape, computes
all bounded requests and runs read-only strict Git fsck before initializing
the managed destination. Git replacements, optional locks, global/system
config, hooks, fsmonitor and remote transport are disabled. Native
enrollment/patch returns a generation for each original commit. Before
publishing the external manifest and again before creating an export,
the bridge checks the exact native HEAD, ordered ancestry, full scrub,
every file inventory and every pinned history byte against SHA256 and
Git blob identity. Export writes exact original Git blobs reconstructed
from native storage, then original tree/commit bytes; strict Git fsck
and final ref identity must pass. This is a scoped compatibility pilot,
not a performance comparison.

## Qualification

```sh
python3 check_bridge.py "$NATIVE" /absolute/new-disposable-test-dir \
  /absolute/report.json --oracle-dir ../blood-managed-cli-pilot
```

The test builds real packed Git history with a 16 MiB deterministic binary,
nested fixed-size source, empty file, executable mode transition,
four edits and a metadata-only revision and a dirty uncommitted source worktree.
The source repository and managed repository byte/mode snapshots are
checked for no changes during read-only export. It verifies all historical
commit/tree/blob raw bytes, original object IDs, raw file bytes and Git
strict fsck, plus the independent managed physical oracle. Refusal cases
include unsupported merges, submodule, symlink, path ambiguity, changes
to sizes/path set, oversized span, corruption, manifest hash and metadata
tampering, stale managed HEAD, and existing/unsafe destinations.
See measured test report; no production or default routing change.
