# TP-01: offline transfer plan prototype

This is a standalone native Blood read-only experiment, not a public Pebble command, transport protocol, partial-store reader, performance benchmark, or authorization model. It consumes two **disposable, quiescent, complete v2-format source/cache stores**. Cache may contain only an earlier, complete history (or an empty valid store). No network, repo/index/worktree/ref writes, branch resolution, promise publication, or cache mutation. Native source uses the unchanged copied Blood format library. Old Go oracle uses the source snapshot identified by the earlier benchmark as main commit b27e8fbd38d37e4f79c57dc45133321165f36f6e, independently reading real old-store graphs and file bytes.

## Run

Blood 0.0.26, local LLVM19, Linux only; Go 1.24.4. Set up your known local Blood/LLVM toolchain and local Go dependencies in advance; run entirely offline. From the integrated Blood workspace; make an independent disposable checkout of Go commit b27e8fbd38d37e4f79c57dc45133321165f36f6e and copy the included fixture into `internal/storev2/tp01_external_test.go` in that checkout:

```sh
blood check tp01
blood lint tp01
(cd planner && blood build --release -o tp01)
cp planner/testdata/tp01_external_test.go /path/to/disposable-pinned-go/internal/storev2/tp01_external_test.go
TP01_BIN="$PWD/planner/tp01" GOPROXY=off GOSUMDB=off go test -C /path/to/disposable-pinned-go ./internal/storev2 -run '^TestTP01NativeIndependent$' -v -count=1
./planner/tp01 /path/to/synthetic-source /path/to/synthetic-cache pv2:commit:sha256:<digest> assets/scene.bin src/test.txt
```

Do not point at actual repositories during qualification. The test constructs and destroys temporary fixtures, including deliberate corruption cases. The original tested binary SHA is in provenance; do not commit the binary. The independent Go test is under testdata to avoid Go recursive test discovery. No existing format package changes required. The project dependency path ../format must remain valid.

## Plan semantics

- Input must be a canonical typed commit ID and one or more exact case-sensitive target-tree file paths (no globs, directory recursion, content ranges, or branch names). Up to 10,000 paths. Invalid canonical path, duplicate path, missing path, and selected symlink are rejected. No host materialization takes place, so filesystem-specific filename/collision preflight is not implemented.
- **Mandatory whole source verification first**: existing strict graph verifier validates the pinned commit's entire transitive graph, all canonical objects and raw file checksums, including history and unselected chunks. This prototype cannot plan from a metadata-only remote source. Source corruption or missing data anywhere in that closure fails even when excluded. Source and cache must not be mutated concurrently; read-only POC has no generation pin.
- Metadata = every reachable commit/tree/manifest/page in the pinned history. Selected content = unique chunk IDs for the chosen paths in the pinned target tree. Metadata is deliberately conservative: not restricted to selected paths, and not full historical file content.
- Cache hits are canonical typed-content verification via existing native reader, including packed/loose validation for targeted objects. A genuinely missing required cache ID means it is a transfer candidate; a malformed or corrupt referenced cache copy fails rather than becoming a miss. Unrelated cache objects are not inventoried or validated, and excluded chunks are not queried in cache; this is not cache-wide fsck. Cache lookup may rescan packs and is a POC, not optimized.
- Canonical bytes = exact PB2 13-byte envelope plus payload; chunk payload bytes separately. This is **not network bytes** (no transport framing, compression, dedup negotiation, protocol, or time included). Full source graph count includes the deliberately excluded IDs. Required lists and excluded IDs/lengths form an exact partition of that graph.
- Metadata readiness and selected-file-content readiness are independent. Per-path readiness requires that file's manifest/pages/chunks be verified cached. Offline-ready combines metadata-ready and all selected-content-ready, but is a planning predicate only, not proof an ordinary full-store checkout may proceed. Excluded historical or unselected chunks remain unrequested. A target may have metadata-ready but not content-ready, or vice versa. No store promises are persisted. No partial-store publication or ref movement whatsoever.
- Deterministic TSV: canonical sorted exact paths, object IDs and excluded chunk IDs; fixed schema header, no timestamps, no paths to repositories. Canonical path grammar excludes control characters (including tabs/newlines). Object rows contain typed ID, exact envelope bytes, cached/missing. Excluded rows contain typed ID and envelope bytes. Fixed metadata row total-count,total-bytes,missing-count,missing-bytes,ready. Chunks row adds total and missing payload bytes. No partial output on validation failures (output sink I/O failure can of course truncate). No repo ID, signed plan identity, receipt persistence, network protocol, quota/authorization, or resume support yet.
- Existing graph validation bounds remain in force, plus maximum selected path count and selected traversal cap, and repeated manifest/chunk cache decisions are reused. No hostile concurrent source replacement, production crypto/security qualification, large-pack performance or cross-platform support claimed.

## Qualified evidence

See oracle-results.txt (Go old graph verifies all fixture graph nodes, exact closure lists/lengths, exclusions, readiness, and source bytes through CopyFile/FileInfo with independent canonical chunk IDs from old FastCDC. Every plan repeated with reversed input order). Deterministically seeded two-commit history: incompressible 64 KiB binary, insertion shift, two sparse byte edits, repeated binary and identical alias paths, text update, empty file. Three progressively cached complete stores plus empty valid store.

| Selected scenario | Unique metadata | Unique selected chunks | Missing metadata | Missing chunks | Missing canonical bytes |
|---|---:|---:|---:|---:|---:|
| Empty cache, 6 files | 19 | 23 | 19 | 23 | 92,804 |
| Old commit cached, 6 files | 19 | 23 | 9 | 4 | 16,506 |
| Old cached, shifted scene + repeated asset and alias | 19 | 19 | 9 | 1 | 7,202 |
| Old cached, sparse edited asset | 19 | 18 | 9 | 2 | 11,676 |
| Old cached, empty file | 19 | 0 | 9 | 0 | 2,399 |
| Fully cached, 6 files | 19 | 23 | 0 | 0 | 0 |

12 accepted scenarios including six randomized subsets and a packed-only cache copy (24 successful deterministic invocations). 14 rejected calls: eight invalid or nonexistent path inputs, duplicate, wrong kind, invalid cache root, corrupt selected cache, missing and corrupt source chunk even for empty-file-only selection. No partial stdout on rejection, file names/content/modes unchanged across successful/rejected non-injected planning. Packed fallback explicitly qualified after removal of a loose duplicate in the synthetic fixture; its resulting repo remains fully valid by old Go. Blood check/lint zero findings. These counts are evidence from this tiny corpus, **not** a transfer-speed claim, no Git/Git LFS comparison yet.

Next: TP-02 bounded framed local fault-injected quarantine and durable resume protocol, with independent reachability and exact raw file verification. Before publication design explicit partial-store capability and secure generation/authorization binding.
