# Blood Pebble read-only worktree ingestion planner (Linux pre-alpha)
Pinned Go oracle: `b27e8fbd38d37e4f79c57dc45133321165f36f6e`, actual
`internal/repository/worktree.go`, `internal/storev2/ingest.go`,
`internal/storev2/manifest.go`, `internal/rock/chunker.go`.
This is the ingestion/planning primitive, **not** the Go `pebble add` command.
No repository marker, index, HEAD, refs, objects, packs, working file, or
ignore configuration is modified. No publication code is included.

From the shared Blood workspace root:
```sh
blood check pebble_ingest
blood test pebble_ingest --engine native
blood lint pebble_ingest
(cd ingest && blood build --release -o pebble-ingest-plan)
python ingest/check_ingest.py --go-pebble /absolute/path/to/pinned/go/pebble
```

`pebble-ingest-plan <root> [relative-file ...]` accepts a caller-provided
complete set of exact leaf paths (empty allowed), sorted canonically, and
returns a provisional **flat** tree as Go really encodes it. Stdout is TSV:
`tree <typed-ID>`, sorted `file <mode> <manifest-ID> <path>`, and
`object <typed-ID> <canonical wire byte count>` in creation order, once per
unique object. Paths containing controls are already forbidden by the
codec/worktree rules. No stdout on validation error. A provisional plan is
not a strong snapshot: a caller must discard it on any error, must never
publish without revalidation, and should re-check its entire selection
under a future worktree guard.

Regular leaf payloads are streamed through the previously tested, exact
optimized ROCK boundary (512/8192/48, max+1 lookahead); only a bounded chunk
buffer, one 1024-entry page, and bounded manifest are retained, alongside
the global typed-ID deduplication catalog (limited to 100,000 objects) and
bounded tree metadata (10,000 leaf limit, canonical metadata cap). Chunks,
manifest pages, manifest root and flat tree are constructed by the shared
frozen v2 codec; raw SHA256 is incrementally computed over ordered bytes.
Repeated chunks/pages remain ordered in manifests, even when deduplicated
as objects. Empty files receive the empty manifest; executable is any
POSIX execute bit; symlink objects are literal target bytes, never
dereferenced, Linux mode 2 even for directory links.

Linux descriptor-relative nofollow root/ancestor/leaf opening; raw
directory scan requires exact spelling, rejects observed case aliases;
leaf fstat identity/size/mode/mtime/ctime is checked before/after streaming.
Special device, FIFO, directory and invalid path selections fail closed.
Target NUL, backslash, Windows-style drive ambiguity, zero length/overlong
links rejected. Worktree paths reject Windows reserved names, forbidden
characters, trailing space and dot; ordinary Unicode names retained.
Unrelated invalid-UTF8 entries are ignored in exact-name checks (cannot be
selected by this str API). This is not an adversarial concurrent tree
snapshot. Root ancestors containing symlinks are rejected; outer root
parent and directory relocation are not finalized by a lease, and file
read stability does not guarantee a globally consistent selection.

The native integration harness makes actual fresh Go repos and independently
reads their staged-tree ID and recursively reachable raw object files,
checks every file address and mode, verifies SHA256(header+payload), exact
typed ID, and canonical wire size versus the Blood planner, compares file
and directory content before/after Blood, and tests rejected inputs.
No actual user repo or real data touched. Includes random, binary, empty,
duplicate content, Unicode names, mixed execute permissions, actual and
dangling directory symlinks, and >8MiB repeated chunks crossing a page.
Ignored and untracked paths are simply absent when the selection excludes
them; **the caller supplies selection**. This low-level API will plan an
explicitly supplied ignored path; Go add correctly refuses a newly ignored
path. Full ignore rules, tracked/untracked discovery, merges/deletion of
prior staging entries, repo filesystem capability gating, transactional
locking, and index commit are future orchestration. The compiler's Unicode
simple fold may differ from Go's Unicode version; parity is verified for
ordinary filenames, not every Unicode alias.

Result: 21/21 integration checks, 4/4 native definitions, 64 deterministic
native ROCK seeds and 1000 VM fuzz cases (differential/reference loop).
Fixture stage: 9 leaves, 53 distinct reachable objects byte identity by
typed SHA256. No malformed-path output escaped. No claim of speedup,
durability, production readiness, or full Go add parity. The plan does not
retain wire buffers: later durable batching should consume the canonical
object stream directly rather than adding a second unbounded in-memory
copy or trusting a stale ID list.
