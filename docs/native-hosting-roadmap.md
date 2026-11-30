# Roadmap: Pebble-native hosting

Goal: a GitHub alternative built on Pebble itself. Git is never a runtime
dependency, storage backend or wire protocol of the product. (Git may version
this implementation's source until Pebble can host itself.)

Each milestone ships something usable, and each one depends on the one before.
Milestones 1 and 1b are implemented; nothing after them is.

## 1. Local read-only browser — done

`pebble web <repository>`: files, history, revisions, comparisons, branches;
loopback only. See [pebble-web.md](pebble-web.md).

It already fixes the rules later milestones must keep: content is addressed
only by revision and tree path, only commits reachable from a ref are served,
repository content is never active in the browser, and reading never writes.

## 1b. Local issues — done (GitHub issues #18–#21)

`pebble web --write <repository>`: local write mode with server-side checks
(loopback, no proxies, same-origin form token); the default stays read-only, so
a public demo always rejects writes. Durable numbered issues in
`.pebble/issues`, independent of history; edit, close, reopen and Open/Closed
filters; links to verified commits that open their diff. No accounts.

Before issues can be shared, milestone 2 has to sync them, or they stay
per-machine.

## 2. Format-2 sync

Today `push`/`fetch` speak only the legacy v1 format. Hosting needs a native
format-2 transfer first.

1. Object negotiation over the existing typed IDs: the receiver states which
   ref tips it has, the sender streams the missing closure. A portable bundle
   format (verified closure plus refs) is the natural starting point.
2. Verify on receipt, publish refs last, using the existing compare-and-swap ref
   update so a push is fast-forward-only unless explicitly allowed.
3. `pebble clone`, `fetch` and `push` between two local directories, then over
   one authenticated HTTP endpoint.
4. Resumable transfer for large binaries (chunk-level restart).

Exit: two machines exchange a real repository both ways, interrupted transfers
resume, and a failed push leaves the remote unchanged.

## 3. Private single-owner host

One always-on `pebbled` holding many repositories for one owner.

1. Repository registry: create, list, archive; one directory per repository.
2. Serve the milestone-1 browser for every repository behind a login.
3. Authentication: owner password plus revocable per-device tokens for the CLI.
   TLS required off loopback; refuse to start on a public address without it.
4. Backup and restore of the whole host, including issues, from a portable
   verified archive.

Exit: the owner pushes from a laptop, browses from a phone, and restores the
host from a backup onto a clean machine.

## 4. Accounts and access control

1. Users and organisations; per-repository roles: read, write, admin.
2. Enforcement in one place for both web and sync, deny by default. Reads are
   checked against ref reachability, as the viewer does now, so a hidden branch
   cannot leak through a guessed object ID.
3. Branch rules: protected branches, who may update or create them.
4. Audit log of ref updates and permission changes; the ref-history capability
   is the source of truth for who moved what.
5. Session hardening for a multi-user site: CSRF protection for the first write
   actions, rate limits, token scopes.

Exit: two users with different roles get correct, tested allow/deny results on
every web route and sync operation.

## 5. Collaborative review

1. Merge. Pebble has no merge yet; reviews need a three-way merge for text and
   an explicit pick-one-side result for binaries, with conflicts recorded.
2. Review requests: a base branch, a head branch, a title and description,
   stored as Pebble data alongside the repository so they sync and back up.
3. Line comments anchored to commit ID + path + line, which survive new pushes
   because commits are immutable; threads, resolve, approve or request changes.
4. Merging a review through the host, subject to milestone-4 branch rules.
5. Notifications (in-app first, then email).

Exit: a change is proposed, discussed line by line, updated, approved and merged
entirely inside Pebble, with the history preserved.

## Later, in rough order

Issues and labels; search across code and history; rendered Markdown and images
(sandboxed); syntax highlighting; similarity-based rename detection; web edits; CI hooks;
federation or mirroring between hosts.

## Risks to settle early

- **Verification cost.** Reading refs verifies the whole object graph (about
  one second for Pebble's own source tree). A host needs incremental verification before
  it serves many or large repositories.
- **Flat trees.** A tree lists every file (limit 10,000). Large repositories
  need nested trees or paging before hosting them.
- **Power-loss and symlink qualification** are still open in the storage layer
  and must close before the host is anyone's only copy.
