# Actual Pebble vs Git CLI benchmark (reproducible)

## Build and run

Pebble source commit: `b27e8fbd38d37e4f79c57dc45133321165f36f6e`; Go 1.24.4 linux/amd64; compiler command:

```sh
go build -trimpath -buildvcs=false -o /path/to/pebble ./cmd/pebble
python3 benchmark.py --pebble /path/to/pebble --out /new/empty/run-directory --size-mib 16 --revisions 4 --trials 3
```

Git baseline: Git 2.56.1. Git global/system config omitted (`GIT_CONFIG_GLOBAL=/dev/null`, `GIT_CONFIG_NOSYSTEM=1`) and both tools use matching identities; Git stock defaults (including compression and automatic maintenance) and Pebble stock format v2 defaults. No private repositories, real user files, or remote services accessed. All data generated deterministically in new disposable workspaces. No artificial delay, clock overrides, or CPU pinning. Alternate execution order, process startup included, no file-cache eviction. This is a same-host local CLI study, not a universal speed or real-world studio efficiency claim.

Dataset: one seeded pseudo-random 16 MiB binary (intentionally incompressible) plus 64 source-like Python files. Initial commit and 4 subsequent commits: each modifies 4 KiB in place at a distinct offset in the binary and appends one line to a source file. Each trial verifies raw SHA-256 contents for both changed files at every historical revision using the CLI's actual show command; then dirties the final binary, restores it, checks its bytes and invokes fsck. The Git trial additionally runs default `git gc` and reverifies binary history. The metadata size excludes working files and counts logical file bytes and allocated filesystem blocks, including directory allocation. Git packed and unpacked results reported separately. Pebble's Store API has packs but format2 CLI doesn't provide pack/gc at this revision.

Interpretation: per-trial initialization and initial add/commit measurements; edit add and commit medians over all four edits *and* trials. Medians computed across trials for restore/status/fsck and final storage. The initial history is deliberately favorable to chunk reuse—not a broad representative dataset. Data can be compressed/rewritten in real editors, invalidating reuse assumptions. Git's packed history is essential context. Filesystem allocation is not the same as logical payload bytes. No remote-transfer speed, enterprise workflow performance, or damage resistance claim follows from these tests.

## Source-backed investigation targets (not profiling attribution)

At the pinned commit, the code contains these repeated durability/verification operations:
- In `internal/storev2/ingest.go`, `IngestFile` calls `putPayload` for each chunk. `Store.Put` in `store.go` checks existing objects, then still stages/republishes identical bytes; `finish` synchronizes each staged file.
- `WriteIndex` in `internal/storev2/index.go` verifies the closure for tree/base/next; `UpdateRef` in `refs.go` verifies new/old closure and ancestry. Both call `graph.makeDurable` before publishing.
- `graph.makeDurable` reaffirms closure objects not known durable to the current handle. The per-handle in-memory cache in `store.go` prevents repetition only during that handle's lifetime. Cold handles use `reaffirm`, which validates, stages and republishes object bytes.

These operations implement intentional crash-consistency constraints. Their cumulative cost is a candidate for measured profiling and a safe transaction/pack/persistent verified-generation redesign—not a reason to remove fsync, digest validation or recovery. Profile separately to quantify these code paths; cannot infer percentages from source alone.

## Results

See `report.json` for the completed trial-level timings, correctness, method, and storage figures. A partial report has fewer samples than configured; only publish it with explicit sample count, and publish the final three paired trials when available.

