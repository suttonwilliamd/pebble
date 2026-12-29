# Managed multi-file atomic snapshots (experimental)

Isolated native Blood prototype, based on previously qualified single-asset IV09b trees. Two or more large assets and source files now share one immutable path table and one atomic generation publication, instead of independently committing each file. Explicit known-range equal-length patches are the API; this is **not** a general unmanaged worktree change detector or production Pebble repository format.

## Protocol and guarantees

- Private disposable mode-0700 fixture, distinct PBMF-FIXTURE-v1 marker with 32-byte identity, no-follow ordinary single-link files, cooperative flock; caller independently retains expected generation. No hostile same-UID writer, protected external authority, Windows/NFS, or power-loss claim.
- Canonical PBMTREE1 path table: sorted counted entries of bounded ASCII relative path, u64 file length, exact extent root. Reject duplicate, case aliases, ancestor spelling aliases, file/descendant collisions and traversal. Labels are never used as OS paths. Up to 128 files and 128 MiB total; path and record bounds checked. Current regular-file contents only; no file mode, symlink, add/delete after enrollment, append, insert or truncate.
- PBMGEN1 plus NUL, 32-byte identity, previously retained generation, exact path-table hash and request digest; HEAD is its SHA256. Immutable IV09 64KiB extent nodes retain unmodified child addresses and cold files. PBMEN1 enrollment and PBMUP1 update requests are domain-separated, sorted, counted exact path and bytes; one bounded contiguous equal-length patch per selected path, total request <=4 MiB.
- Each new immutable record is staged exclusive, written, fsynced, checked close, then renamed no-replace; identical existing records verified and reaffirmed. One all-file map and one generation created before directory sync and atomic expected-HEAD rename, then directory sync before acknowledgment. No intermediate one-file HEAD. Exact lost-ack retry recomputes immediate successor and matches retained request; stale/conflicting tokens refuse. Failed orphan immutable objects are not collected.
- Selected export verifies every node/leaf for that file against explicitly pinned generation; strict scrub verifies every file of the selected table and emits only after complete verification. Cold unselected corruption can escape selective patch (explicitly tested). No full repository-wide orphan scrub or authority from timestamps/watchers.

## Actual correctness evidence

Blood 0.0.26 / Clang 19 Linux native release SHA256
`a005bb07b7ca457b1637f787130a42b3f684a8ca2b2b3d62895c02beecf4a0f2`.
Two independently created fixtures both passed 33 named groups. Independent Python oracle reconstructs canonical path table, generation and every extent node byte, verifies exact full raw export of all historical files; validates exact current token.
- 9 actual SIGKILL and 9 injected failure seams, including after one asset's subtree is changed, between files, map installation, nodes, manifest, directory sync and before/after HEAD rename. Each recovered exactly the complete old or new snapshot, exact retry produced one successor, idempotent replay and historical reads worked, conflicting stale request declined.
- Malformed, trailing, truncated, unknown file, out-of-range, duplicate, out-of-order, path aliases/collision/traversal refused; demanded corruption refused; unrelated cold corruption accepted by explicit selective contract but full scrub refused.
- Two distinct actual 16 MiB assets plus 4 KiB source; five edits each changing 4 KiB in both assets and one source byte in the same transaction. All six generations, 18 historical file hashes and canonical physical records verified in each run. Every confirmed edit authenticated 136,756 old node/leaf bytes (counter excludes other reads); each added 145,373 logical bytes. Total initial logical store 33,621,228 bytes, final 34,348,093 bytes (all six generations retained incl requests), growth 726,865 bytes, about 2.16% of initial. File logical lengths, not allocated device bytes.

No comparative latency measurements yet. A future comparison must distinguish this explicit managed patch API, externally pinned authority and cold-scrub semantics from Git's general live worktree and durability settings. No claim of Git superiority or production activation.
