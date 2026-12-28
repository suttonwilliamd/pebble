# Native read-only diff and human log parity (Linux experimental)

Pinned actual Go source: `b27e8fbd38d37e4f79c57dc45133321165f36f6e`,
`cmd/pebble/revisions.go`, `internal/repository/{inspection,revision,index,worktree,paths}.go`
and storev2/index. No repository file, guard, marker, pack, index, HEAD,
ref or working file is created or modified by these commands. No user
repositories used; only disposable synthetic histories. This is a
separate read-only module to preserve the previous frozen inspection
package and existing measured root binaries.

After adding `diff-log` to the root Blood common workspace:
```sh
blood check pebble_diff_log
blood lint pebble_diff_log
blood test pebble_diff_log --engine native
(cd diff-log && blood build --release -o pebble-diff-log)
python diff-log/test_integration.py --go-pebble /path/to/pinned/pebble
```
The harness uses already built native repo-foundation, add-workflow,
commit-intent, pack-append, commit-writer, and packed-ref-writer
binaries to create actual native histories; also uses stock Git and the
pinned Go importer for a separate merge history fixture. No native merge
creation/import claim. Full shared workspace source-only copy with this
package and frozen inspection dependency checks successfully (no Host
root conflict).

## Commands

```sh
pebble-diff-log diff <repo> [--staged] [rev [rev]] [-- root-relative-path...]
pebble-diff-log log <repo> [rev]
```

Exact Go diff modes:
- no revision: current verified index → tracked working files;
- --staged: HEAD tree (empty if unborn) → verified index, or explicit
  one revision → index;
- one revision: explicit revision → working files tracked in **either
  that revision or index** (index directory-link mode hint wins);
- two revisions: explicit immutable trees, no staging/index read.
- File or subtree selectors after --, including "."; each selector
  must match either actual side, not an unrelated untracked leaf.
  Inputs explicitly repository-root relative rather than implicit cwd
  subdirectory or absolute path. No guessing path arguments.

The tracked-only working scan never descends unrelated untracked files,
does not load ignore rules, includes tracked files even if ignored,
and does not report untracked recreation of staged-deleted file when
that path is no longer in index, unless explicitly comparing a prior
revision where tracked. File/directory transitions, blocked parent,
literal symlink target, executable bits and directory-link hint are
preserved. No follow of external link target. Selected tracked leaf
stat/size/hash stability checked, bytes read only for actual changed
entries (shared format-2 semantic/physical validation via inspection
materialize), final scan verifies all selected tracked inputs are
still stable and repo root is unchanged. Metadata pin check before
return for index-dependent modes compares effective HEAD/base/tree,
marker and prior index hash/state. Complete prospective diff generated
before stdout: failure emits no success bytes. This is read-only
change detection, not a lock/lease or hostile concurrent snapshot.

Diff intentionally does NOT acquire/create worktree.guard. Valid pending
recovery journal or lock does not itself prevent Go diff reads. Reuse
the exact canonical staging index codec and verify all old Tree/Base/Next
closure, capability and prepared commit tree + sole optional Base parent;
stale/ambiguous/corrupt index fails closed for index modes. Immutable
revision pair and log remain readable with unrelated invalid index as
Go does. Direct repository input and all selected path opens use anchored
Linux nofollow descriptors; exact alias checks refuse unsafe path or
tracked FIFO. Unrelated untracked FIFO is never read.

Patch output is actual Go Pebble whole-side text format (not Git's
edit-script), with full old/new lines, exact CRLF/no-newline marker,
line counts, quoted names/labels and entry mode lines, or binary
old/new size+SHA256 and maximal unequal offset run regions including
unmatched tail. Text classification uses exact valid UTF8 and no NUL.
Raw bytes and manifest checksums verified by shared reader. File mode
or content equality skips patch same as Go even if manifest chunk
policy differs.

Human log uses existing verified ordered-parent DFS first-parent-first,
dedups commits, prints exact Go commit typed ID/author/email, local
civil timestamp with optional fractional nanos and original offset,
message and optional committer. Supports HEAD, full ID, unambiguous
short/exact branch/tag and existing ~n/^n parent selection; unborn
default prints "No commits yet", explicit unborn HEAD fails. No
implicit tag peeling/abbreviations/reflog/range syntax.

Bounds: shared verified graph limits, selected tracked leaf limit
10,000, 100k directory entries, per-materialized file 64MiB,
patch/log total 128MiB, portable UTF8 names. Unrelated undecodable raw
directory name may fail safely rather than silently drop aliases.
Ordinary printable Unicode path quote display and common nonprinting
escapes supported; rare Unicode Go strconv.IsPrint categories and
extreme timestamp years outside civil date range not fully qualified.
No changes to frozen inspection date/quote behavior, repeated pack scan
performance not optimized; future verified shared read session should
remove repeated scans before claiming speed. Tested raw-packed native
and actual Go loose and imported histories. No Windows/hostile races/
power loss/production audit claims.

## Verification

**78/78** exact old Go output comparisons against actual native-created
two-commit ordered history and separate stock Git merge imported by
actual Go. Covers initial/unborn, staged/unstaged/default/one revision/
two revision pair and reversed pair, selectors, staged deletion recreation
scope, ignored tracked modifications, unrelated untracked/special file
exclusion, file/dir transitions, text/no-newline/CRLF, raw binary unequal
regions/tail, modes and links. Full human log negative timestamp seconds,
zero/negative-zero offset, positive offset, fractional nanos and multiline
message, refs/typed IDs and parent suffixes including ^0/~0. Imported
merge log ordered traversal, first/second parent, ambiguous branch/tag,
invalid parent and explicit merge-parent diffs. Pending recovery and
locked worktree read-only parity; corrupt index fails default/staged
but explicit revision pair and log work; corrupt pack/no success output,
tracked FIFO/alias rejected. Actual Go loose diff/log also pass.
Harness compares file content, modes, directory/symlink state and
inode identity before/after each Blood read. No real user repo touched.

Final qualification: four native definitions passed, including 64 native
seeded cases and 1,000 VM binary-run differential fuzz cases; zero lint.
