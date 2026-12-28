# Native read-only status and show (Linux experimental parity slice)

Pinned original Go behavior `b27e8fbd38d37e4f79c57dc45133321165f36f6e`:
`cmd/pebble/{main.go,revisions.go}`,
`internal/repository/{index.go,worktree.go,inspection.go,paths.go}`,
`internal/ignore/{ignore.go,wildmatch.go}`. No repository data is
written, and no real user repository was used in verification. Uses the
shared verified format-2 physical/semantic reader (raw packed and loose
tested; other physical reader-supported forms not independently qualified
in this CLI). Current code is deliberately bounded and not a performance
claim.

After adding `inspection` to the root common workspace:
```sh
blood check pebble_inspection
blood lint pebble_inspection
blood test pebble_inspection --engine native
(cd inspection && blood build --release -o pebble-inspect)
python inspection/test_integration.py --go-pebble /path/to/pinned/pebble
```
The integration harness uses existing native `repo-foundation/pebble-repo`,
`add-workflow/pebble-native-add`, `commit-intent/pebble-commitintent`,
`pack-append/pebble-packappend`, `commit-writer/pebble-commitwriter`,
and `packed-ref-writer/pebble-packedref` to construct actual native
disposable histories. No Go mutation creates those histories; Go is
the independent reader/oracle, plus a separate disposable loose fixture.

## Commands

```sh
pebble-inspect status <repository-root> [--staged|--unstaged]
pebble-inspect show <repository-root> [revision] [-- root-relative-file]
```

Status reproduces actual Go output for HEAD/index and index/worktree
XY codes, sorted by path. Untracked is `??`; staged-deleted and
recreated working leaf yields both the staged D row and separate
untracked row. Preserve Go's exact `On branch ...`, globally clean
message and filtering behavior (filtered-empty status with global
changes only prints branch header). Staged changes compare immutable
tree entry manifest IDs and mode. Working changes compare raw SHA256/
length and regular/executable/literal symlink mode, rather than
making assumptions about chunk policy or rewriting files. POSIX
retains tracked directory-link hint as Go does. Tracked paths remain
tracked even in excluded directories and missing/file-blocked
ancestors are represented as absent leaves.

Descriptor-relative nofollow discovery, raw dirent reads, exact spellings
and case alias checks; protected .pebble and .git metadata never traversed.
Per-directory .gitignore then .pebbleignore, BOM/CRLF, unescaped trailing
spaces/comments, escaped literals/separators, relative anchored slash
patterns, basename, directory-only, !negation, whole-component **,
*, ?, bracket classes/ranges/reversed ranges and named POSIX classes.
Prune excluded parents (descendant negation cannot reopen them);
tracked entries remain checked separately. Iterative globstar DP matches
literal recursive reference; no exponential recursion. Ignore reads
bounded and ordinary non-symlink only. Worktree capture checks stable
file/directory identity/stamps and hashes bytes with bounded read buffer;
symlink targets read literally without dereference. Unsafe or unknown
paths/special files fail closed.

Status respects the existing Go-compatible worktree guard by opening
it read-only, checking named vs held inode, nonblocking exclusive flock
and releasing on close. **Never creates the guard**, even when unborn;
if absent, check still absent before returning. Check entire effective
index/HEAD/marker state and root/meta directory pins before returning.
This does not guarantee a hostile concurrent filesystem snapshot
(especially uncooperative writers or no-guard initial state). As Go
status does, refuses pending worktree recovery and legacy lock states.

Show with a literal path resolves HEAD, branch/tag or exact commit
typed ID/parent grammar through shared verified refs/revision code,
checks portable case/prefix snapshot names, materializes raw file
bytes from verified manifest/pages/chunks in order, including empty/
binary/executable/symlink/dangling content. Checks exact total, page
partition, chunk lengths, typed address and whole-file SHA256 before
emitting. Never reads worktree path content or follows stored links.
Show revision without path prints commit identity/date, fractional
nanoseconds, explicit timezone and optional committer, then first-parent
patch (empty tree if initial commit). Reproduces Go's complete text
side patch with line counts, CRLF/no-newline marker and binary size/
SHA256 + unequal offset-run regions, modes and labels. This is the Go
Pebble patch shape, not Git's edit script. Show can read valid committed
data even with pending worktree recovery, as Go does. No path selection
relative to caller subdirectory; explicit repository-root relative file
only.

Bounds: maximum 10,000 discovered working leaves, directory bound
100,000 entries, walk depth 128, each ignore file <=1MiB and each
layer <=10,000 rules / 4,096 pattern bytes; UTF8 worktree names only
(invalid raw filename fails closed). Repository paths use existing
portable naming constraints. Show per-file 64MiB and total patch
output 128MiB; ordinary printable Unicode path quote display
and common nonprinting escapes supported, not every rare Unicode
strconv.IsPrint category or all Go extreme timestamp years qualified.
This first reader reuses existing verified API and caches repeated
8MiB chunk data; per-unique-object calls may reopen/verify packs.
Future shared pinned object-reader session should remove repeated
scans before claiming speed or large-file parity. Missing features:
full independent diff command and status path filtering as desired,
automatic add ignore selection integration, cross-platform behavior,
hostile race and production corruption audit.

## Evidence

**51/51 integration checks**, 5/5 native definitions, 64 native seeds
and 1000 VM differential globstar fuzz cases, zero lint. Byte-for-byte
comparison of actual Go output for native initialization, two native
commits with explicit nontrivial timestamp offsets/fractional nanoseconds
and multiline message, native branch/tag refs, clean/initial/complex
all/staged/unstaged status including staged deletion plus untracked
recreation, tracked ignored modifications, nested ignore rules,
directory transitions, executable and symlink modes, raw binary,
Unicode/empty/dangling literal bytes, explicit full/short revision
and parent forms, entire commit patch (including binary delta and
no-newline text), and actual Go loose repository. Corrupt pack,
unsafe FIFO/symlink ignore, case alias, pending recovery and
existing locked guard rejected; show remains read-only during
recovery; unborn status does not create guard. Harness checks file
content, modes, inode identity, directories and links before/after
each Blood read. No real user repository changes; no measured
existing native binaries modified.
