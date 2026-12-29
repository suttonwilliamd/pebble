# Experimental retention inventory (native Linux, read-only)

Base: source-equivalent e0b8adc4adb04fa536dfa7f8494fd296e662d343 (remote tree 313c172083f658aa18f814de6a1995d41c8281c5); tested dependency snapshot from local staged source tree 3f55eea745877f8f7ab742e3eea99555857ee57c. Standalone package, not public router or default cleanup. No user data. No new mutation calls, file creation, fsync, rename, unlink, or release operation. Existing guard files are opened read-only and exclusively flocked in worktree then writer order, never created.

`pebble-retention-inventory preview <repo> --advisory-no-gc <external-0700-intent-dir> ...`

Enumerates retention names descriptor-relative; refuses malformed, unexpected or nonprivate/multilink pin files. Requires one distinct supplied external directory/receipt for every repository pin; validates exact canonical PBADD material from a full sealed intent or reconstructed compact PBCMADD frame, including physical identity, original length, digest and trailer, receipt/pin cross binding, sidecar/index/tree, sorted typed recipe addresses and lengths, every exact raw pack object, selected object set and historical staged tree. Does not require a historical receipt to match the current staged index. An expected pending swap refuses. This is not a portable migration mechanism, a global discovery of directories, or proof that lost external intents do not exist.

Reconstructs and verifies canonical raw pack/index/catalog physical bytes from every record in the bounded packed namespace, checks immutable duplicates, marker and object capabilities, excludes mixed loose/compressed stores, missing derived metadata, existing recovery journals or legacy locks. Reuses semantic graph verifier for all current refs/index roots plus every pin tree/base and computes physical typed transitive closure. All capture recipe records belong to the verified tree closure because exact capture-set reconstruction is checked. Reports pin/tree/base IDs and counts of distinct physical objects, regular refs/index reachable objects, total proven retention closure, additional pin-only objects and outside-proven-roots. A count outside the proved roots is not a sound GC eligibility decision. Unreferenced envelopes are validated physically, but no claim that every unreachable object graph is semantically complete. The preview always reports **deletable=0 gate=blocked_legacy_advisory_v1**; a repository with zero pins still has no GC authority. It rechecks anchored root/meta/objects/refs, current guard inode, marker/HEAD/index and ref catalog, pack namespace/files, retention namespace/files and supplied receipt/bundle identities around the read; cooperative writers follow the guards. No promise against malicious same-UID filesystem edits in the final sub-instruction interval; proof is a bounded snapshot, not an authorization token.

Limits: existing raw-pack verifier limits 128 packs / 64 MiB total packed data, 8192 records/64 MiB per intent recipe, 128 supplied dirs, 128 MiB retained proof bytes, existing graph object/edge budgets. Missing guards, symlinks, unsafe paths, nonprivate external dirs, hardlinked evidence, stale or malformed physical data, mismatched/missing receipts, new retention names and concurrent replacements fail closed. Linux x86-64 native only qualified.

## Qualification

Blood 0.0.26: check, 1/1 native unit test, zero lint, release build. Run actual test using a qualified native public helper bundle, exact seal/compact executables, and original pinned Go binary:

```sh
blood check
blood test pebble_retentioninventory --engine native
blood lint
blood build --release pebble.retentioninventory.main -o retention-inventory/pebble-retention-inventory
python3 retention-inventory/test_integration.py \
  --helper retention-inventory/pebble-retention-inventory \
  --bundle /path/to/qualified-native-helper-bundle \
  --seal /path/to/pebble-retentionreceipt \
  --compact /path/to/pebble-retentioncompact \
  --go /path/to/original-pebble
```

Standalone package needs sibling format, ingest (transitive), staging workspace members. All 27/27 actual disposable checks passed. Large 16 MiB native new-policy asset fixture: two exact compacted receipts, one committed and one abandoned staged revision. Test deliberately restores the previously neutral index bytes (only within its generated fixture) to demonstrate an additional pin-only closure: **212 distinct physical records, 208 live-ref/index reachable, four additional protected by retention, zero outside and zero eligible**. Subsequent generated unsealed abandoned stage has nonzero outside-proven-roots but remains zero eligible. SHA/content, inode, dev, mode, mtime and ctime of all generated repo/worktree/external files and directories are preserved during each preview (access times intentionally excluded). Missing/altered proof, pack, guard and receipt, namespace and receipt race, writer contention, explicit opt-in, old Go marker read/write refusal tested. No timing claim.
