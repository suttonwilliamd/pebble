# Pebble web: local repository browser and issues

`pebble web` serves a browser view of one Pebble format-2 repository. It reads
Pebble's own object store through Pebble's read APIs. Git is not involved at
runtime in any form: no Git repository, library, or subprocess.

It is read-only by default. Local write mode (`--write`) adds numbered issues
that can be filed, edited, closed, reopened and linked to commits, and restores
of working files that you preview and then confirm. Nothing else is ever
writable: history, branches and the staging index never change. See [native-hosting-roadmap.md](native-hosting-roadmap.md) for
where this is going. It is a local tool, not a hosting service.

## Start it

    pebble web <repository>            # read-only
    pebble web --write <repository>    # local write mode: issues

`<repository>` is required and must be the directory that contains `.pebble`
(no searching of parent directories). Then open the printed address:

    http://127.0.0.1:7417/

`--port N` chooses another port; `--port 0` picks a free one. There is no host
option: the listener is always IPv4 loopback. Stop it with Ctrl+C.

A shared or public deployment (for example a demo behind a tunnel) must run the
default read-only command. Read-only mode answers every write with `405` no
matter what the request carries.

## What you can do

| Page | Address | Shows |
|------|---------|-------|
| Files | `/` or `/tree?rev=R&path=DIR` | Directory listing at a revision, latest commit, README as plain text |
| File | `/file?rev=R&path=FILE` | Text with line anchors (`#L42`), size, SHA-256; binary and oversized files as metadata |
| Raw | `/raw?rev=R&path=FILE` | Exact stored bytes, as inline plain text (text files) or a download |
| Download | `/raw?rev=ID&path=FILE&download=1` | Always a download of the exact stored bytes, text or binary, with an `X-Pebble-SHA256` header; the file page links it pinned to the full commit ID |
| File history | `/history?rev=R&path=FILE` | Commits from R that added, changed, retyped or deleted the file, each with its diff, the file at that commit, and its download |
| History | `/log?rev=R` | Commits from a revision, newest first; pick a base and head to compare |
| Revision | `/commit?rev=R` | Commit metadata, issues that link it, and its changes from the first parent |
| Compare | `/compare?base=A&head=B` | Direct tree-to-tree comparison of two explicitly chosen revisions |
| Branches | `/refs` | Branches and tags |
| Search | `/search?q=TEXT&rev=R` | File paths in R's tree and commit messages (subject and body) reachable from R that contain TEXT, ignoring case; each result links to the file at R or to the commit. Also in the header of every page |
| Issues | `/issues?state=open` or `closed` | Issues in that state (Open by default), with counts |
| Issue | `/issues/N` | Title, description, state, linked commits with "View diff", and the timeline |

`R` is `HEAD`, a branch or tag name, a full `pv2:commit:sha256:…` ID, or one of
those followed by `~n` / `^n` — the same grammar as `pebble show`. Every address
is a plain link and can be bookmarked. Each page offers a permalink that pins
the exact commit ID instead of a moving branch name.

Comparisons show ordinary line diffs for text. For binary files they show only
what is actually known — each side's size, SHA-256 and entry type — and say so;
there is no attempt at a content diff. A removed and an added file with
identical bytes and type are reported as a **move** when that content occurs
exactly once on each side; when it occurs more often, those paths stay
additions and removals and are flagged as an **ambiguous move**. An edited and
renamed file is a deletion plus an addition. A changed line-ending style is
reported in words.

## Issues (local write mode)

- **New issue** files an issue under the next number: #1, #2, … Numbers are
  never reused. Titles are one line (up to 200 characters); descriptions are
  plain text (up to 32 KiB) and are shown as text, never as Markdown or HTML.
- **Edit**, **Close issue** and **Reopen issue** change it. The list has Open
  and Closed tabs.
- **Link commit** links a commit, typically the fix. Enter a branch or tag name,
  `HEAD`, or a full commit ID, or pick one of the suggested recent commits. Only
  a commit that a branch or tag reaches can be linked, and it is stored by its
  full ID. **View diff** opens that commit's page, which lists the issues that
  link it. A linked commit that stops being reachable is shown as such and not
  linked to. **Unlink** removes a link.
- Every change is recorded in the issue's timeline.
- Two tabs: a change made from a page loaded before another change is refused
  ("Issue changed") instead of overwriting it. Repeating a change that already
  happened, such as a double-click on Close, does nothing.
- There are no accounts. A new issue records the repository's configured
  Pebble identity (`pebble config user.name`), if any.

### Storage

Issues are stored in `<repository>/.pebble/issues/`, one JSON document per
issue (`1.json`, `2.json`, …). They are application data, separate from history:

- Writing an issue never touches committed files, objects, refs, `HEAD`, the
  index or the working tree. Tests compare every other byte, size and
  modification time under the repository before and after the whole issue
  lifecycle, and run `pebble fsck` afterwards.
- A committed snapshot cannot contain them: tree paths may not contain `.pebble`.
- There is no format change or migration. A repository without the directory
  simply has no issues; older Pebble versions ignore it.
- Each change is written to a temporary file, flushed, and published by an
  atomic write-through rename under a cross-process lock, so an interrupted
  write leaves the previous version and two `pebble web --write` processes can
  never assign the same number.
- Pebble does not yet back up, transfer or sync issues. Copy `.pebble/issues`
  separately if you need them backed up.

## Restore with a preview (local write mode)

In write mode, file pages have **Restore…** and directory pages have
**Restore this directory…** (**Restore all files…** at the top). They open
`/restore?rev=ID&path=PATH`, a preview of exactly what `pebble restore --source
ID -- PATH` would do, computed by the same selection code:

- **replace** — a tracked working file whose bytes differ (uncommitted edits
  are discarded); **create** — missing; **delete** — tracked but absent from the
  commit; **unchanged**; **blocked** — the restore would be refused, for example
  because an untracked file with different bytes is in the way (untracked files
  are never overwritten).
- Each path shows the working file's size and SHA-256 now and after, and the
  page shows the text diff (or, for binary files, sizes and hashes only).
- The preview writes nothing, not even repository metadata.

**Restore N files** confirms. The confirmation carries the commit's full ID and
a fingerprint of every working file the preview observed; if anything changed
since, nothing is restored and the updated preview is shown instead. After
restoring, Pebble previews again and reports success only when every listed
path matches the commit. HEAD, branches and the staging index do not move.

## Boundaries

- **Read-only by default.** Only `GET` and `HEAD` are accepted. The viewer takes
  no writer guard, never touches the index or working tree, and never resumes
  recovery. Tests snapshot every byte, name, size and modification time under
  the repository before and after exercising every route and require no change.
- **Writes are local, and only issues or confirmed restores.** In `--write` mode
  the server accepts a `POST` only to an issue form route or `/restore`, and
  only when all of these hold: the
  connection comes from loopback; there are no proxy or tunnel headers
  (`Forwarded`, `X-Forwarded-*`, `X-Real-IP`, `CF-Connecting-IP`,
  `True-Client-IP`, `Via`); `Host` is the listener's own address; `Origin` and
  `Sec-Fetch-Site`, when sent, are same-origin; the body is a URL-encoded form
  under 64 KiB; and it carries this process's random form token. A restart
  issues a new token, so a form left open from an earlier session is refused.
  `GET` never writes.
- **Loopback only.** Binds `127.0.0.1` and answers only requests whose `Host`
  is its own `127.0.0.1:port` or `localhost:port`, which blocks DNS rebinding
  and accidental proxying.
- **Committed content only.** Content is addressed by revision and tree path and
  looked up in verified tree objects. The viewer never opens a working-tree
  file or a `.pebble` metadata file by name, so untracked files, files outside
  the repository and administrative metadata are not reachable. Paths that are
  not valid tree paths (`..`, absolute, backslashes, `.pebble`, control
  characters) are rejected before any lookup.
- **Published history only.** A commit is served or linked only if a branch or
  tag reaches it. Unreferenced commits and non-commit object IDs are "not found".
- **No active content.** Pages contain no scripts. Repository and issue text is
  always HTML-escaped; invisible and bidirectional-override characters are
  drawn visibly. Raw content is sent as `text/plain` or as an opaque download
  with `nosniff` and a sandboxing Content-Security-Policy, never as HTML, SVG
  or any type a browser would execute. Markdown is not rendered.
- **Errors stay local.** Internal read errors are written to the terminal; the
  browser gets a generic message.

## Limits in this version

- Files over 1 MiB are not rendered or diffed inline (metadata and download only).
- A comparison expands at most 60 files / about 6,000 diff lines; the rest are
  listed with a link to that file's own diff.
- Very different texts (over 2,000 line edits) are shown as a whole-file
  replacement rather than a minimal diff.
- No syntax highlighting, Markdown or image rendering, search, blame, per-file
  history, or similarity-based rename detection (moves need identical bytes).
- Annotated tags are listed but not browsable.
- History is listed in `pebble log` order (depth-first, first parent first),
  50 per page, without a graph.
- The ref catalog is verified once and re-read when Pebble's ref metadata
  changes, so the first page after start or after a new commit pays one full
  graph verification (about one second on Pebble's own source tree, longer
  while the disk is busy). It is not repeated on a timer; restart the viewer or
  run `pebble fsck` to re-verify everything.
- Search is a plain case-insensitive substring match over paths and messages (up to 200 file and 100 commit results), not full-text search of file contents.
- Issues: no comments, labels, assignees, search or deletion; up to 50 linked
  commits and 1,000 timeline events per issue; issues are not backed up or
  synced by Pebble.
- One repository per process. No accounts, since it is loopback-only.
