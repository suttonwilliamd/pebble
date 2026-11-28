# Pebble web: local read-only repository browser

`pebble web` serves a browser view of one Pebble format-2 repository. It reads
Pebble's own object store through Pebble's read APIs. Git is not involved at
runtime in any form: no Git repository, library, or subprocess.

This is milestone 1 of the Pebble-native hosting work described in
[native-hosting-roadmap.md](native-hosting-roadmap.md). It is a local viewer, not
a hosting service.

## Start it

    pebble web <repository>

`<repository>` is required and must be the directory that contains `.pebble`
(no searching of parent directories). Then open the printed address:

    http://127.0.0.1:7417/

`--port N` chooses another port; `--port 0` picks a free one. There is no host
option: the listener is always IPv4 loopback. Stop it with Ctrl+C.

## What you can do

| Page | Address | Shows |
|------|---------|-------|
| Files | `/` or `/tree?rev=R&path=DIR` | Directory listing at a revision, latest commit, README as plain text |
| File | `/file?rev=R&path=FILE` | Text with line anchors (`#L42`), size, SHA-256; binary and oversized files as metadata |
| Raw | `/raw?rev=R&path=FILE` | Exact stored bytes, as plain text or a download |
| History | `/log?rev=R` | Commits from a revision, newest first; pick a base and head to compare |
| Revision | `/commit?rev=R` | Commit metadata and its changes from the first parent |
| Compare | `/compare?base=A&head=B` | Direct tree-to-tree comparison of two explicitly chosen revisions |
| Branches | `/refs` | Branches and tags |

`R` is `HEAD`, a branch or tag name, a full `pv2:commit:sha256:…` ID, or one of
those followed by `~n` / `^n` — the same grammar as `pebble show`. Every address
is a plain link and can be bookmarked. Each page offers a permalink that pins
the exact commit ID instead of a moving branch name.

Comparisons show ordinary line diffs for text. For binary files they show only
what is actually known — each side's size, SHA-256 and entry type — and say so;
there is no attempt at a content diff. Renames are not inferred: a moved file is
one deletion plus one addition. A changed line-ending style is reported in words.

## Boundaries

- **Read-only.** Only `GET` and `HEAD` are accepted. The viewer takes no writer
  guard, never touches the index or working tree, and never resumes recovery.
  Tests snapshot every byte, name, size and modification time under the
  repository before and after exercising every route and require no change.
- **Loopback only.** Binds `127.0.0.1` and answers only requests whose `Host`
  is its own `127.0.0.1:port` or `localhost:port`, which blocks DNS rebinding
  and accidental proxying.
- **Committed content only.** Content is addressed by revision and tree path and
  looked up in verified tree objects. The viewer never opens a working-tree
  file or a `.pebble` metadata file by name, so untracked files, files outside
  the repository and administrative metadata are not reachable. Paths that are
  not valid tree paths (`..`, absolute, backslashes, `.pebble`, control
  characters) are rejected before any lookup.
- **Published history only.** A commit is served only if a branch or tag
  reaches it. Unreferenced commits and non-commit object IDs are "not found".
- **No active content.** Pages contain no scripts. Repository text is always
  HTML-escaped; invisible and bidirectional-override characters are drawn
  visibly. Raw content is sent as `text/plain` or as an opaque download with
  `nosniff` and a sandboxing Content-Security-Policy, never as HTML, SVG or any
  type a browser would execute. Markdown is not rendered.
- **Errors stay local.** Internal read errors are written to the terminal; the
  browser gets a generic message.

## Limits in this version

- Files over 1 MiB are not rendered or diffed inline (metadata and download only).
- A comparison expands at most 60 files / about 6,000 diff lines; the rest are
  listed with a link to that file's own diff.
- Very different texts (over 2,000 line edits) are shown as a whole-file
  replacement rather than a minimal diff.
- No syntax highlighting, Markdown or image rendering, search, blame, per-file
  history, or rename detection.
- Annotated tags are listed but not browsable.
- History is listed in `pebble log` order (depth-first, first parent first),
  50 per page, without a graph.
- The ref catalog is verified once and re-read when Pebble's ref metadata
  changes, so the first page after start or after a new commit pays one full
  graph verification (about one second on the PB14 source repository, longer
  while the disk is busy). It is not repeated on a timer; restart the viewer or
  run `pebble fsck` to re-verify everything.
- One repository per process. No accounts, since it is loopback-only.
