# Verified read-only refs, HEAD and ordered-parent history

Experimental Linux Blood port slice, based on pinned Go
`b27e8fbd38d37e4f79c57dc45133321165f36f6e`:
`internal/storev2/{refs,queries}.go`, `internal/repository/{revision,repository}.go`
and `cmd/pebble/revisions.go`. No writes, locks, worktree reading, recovery,
migration, remote access, or user-repository mutations.

From the shared Blood workspace:

```sh
blood check pv2 pv2_cli
blood test pv2 --engine native
blood lint pv2 pv2_cli
(cd format-cli && blood build --release -o ../format/pv2-codec)
# The harness needs the actual pinned, unmodified Go CLI, stock git, and the
# synthetic pack fixture generator from PACK_README.
(cd format && go build -o go-pack-fixture go_pack_fixture.go)
python3 format/check_refs.py format/pv2-codec --go-pebble /path/to/pinned/go/pebble --report format/ref-results.json
blood test pv2 --engine native --seeds 64 -k 'ref typed address'
blood test pv2 --engine vm --fuzz 1000 -k 'ref typed address'
```

CLI machine-readable inspection (all results verified before first success
output; ordinary read-only errors exit nonzero):

```sh
./format/pv2-codec list-refs /path/to/disposable-repo
./format/pv2-codec get-ref /path/to/disposable-repo heads/main
./format/pv2-codec head /path/to/disposable-repo
./format/pv2-codec resolve /path/to/disposable-repo 'HEAD~1^2'
./format/pv2-codec history /path/to/disposable-repo [revision]
```

- `list-refs`: name and canonical typed ID, sorted by byte order, separated by
  a tab; every target graph and annotated-tag binding verified with one shared
  graph traversal/cache and one physical pack scan per operation.
- `get-ref`: exact verified `heads/...` or `tags/...` ref, without unrelated ref
  catalog search (as Go's direct ref lookup).
- `head`: symbolic branch and verified commit ID separated by tab; unborn
  `heads/main` in an entirely empty catalog returns `heads/main\tunborn`. Missing
  non-main or missing main in a nonempty catalog, corrupt underlying objects,
  detached HEAD, tags, noncanonical newline or path syntax are rejected.
- `resolve`: full typed commit ID, HEAD, exact refs, and unambiguous short
  branch/tag names. Git-like parent suffixes `~n` (first parent n times) and
  `^n` (nth ordered parent) default to 1, zero means identity and the
  100,000-step/parent-count bound is enforced. No guessed refs, abbreviations,
  ranges, reflogs, implicit annotated tag peeling, or non-commit targets.
- `history`: deterministic first-parent-first depth-first traversal of every
  ordered parent, each commit once, canonical commit ID per line. Default
  history on entirely unborn repository is empty (Go's human-facing message
  is "No commits yet"). Explicit unborn HEAD is rejected like Go.
  Public Blood `revision_history` returns `HistoryEntry` records with ID,
  ordered parent IDs and full native `Identity` fields including signed
  seconds bits, nanoseconds, exact offset, author and optional committer.

The ref filename is lowercase hex SHA-256 of the full ASCII name plus `.ref`;
local wire bytes are exact big-endian u32 name length, name bytes, 33-byte
typed target. Both length and filename binding are checked. Branch targets
must be commits, lightweight tags can point to any native object, and native
annotated tag object name must match the tag ref suffix. The raw directory
cursor enumerates bounded 32 KiB chunks, rejects symlinks, FIFOs and undecodable
ref filenames, and ignores only ordinary `.pebble-tmp-*` staged files.
Verified catalog rejects ASCII case-equivalent and file/descendant collisions
within namespaces; a branch and tag with the same unqualified name are
separate refs but ambiguous for short revision syntax.

The graph verifier shares one bounded closure cache across roots. Pack
readers retain the established physical integrity and duplicate validation,
including read-only derived index recovery; no refs are emitted until all
verification completes. History rereads verified commit records for full
metadata; it does not read any working file or follow literal linked targets.

## Evidence

The integration harness uses the real unmodified Go CLI to make a native
staged-commit repository and to import a **stock Git-created** five-commit
merge repository with both packed and loose Git data, branches, tags, binary
and Unicode data, executable metadata and literal symlink. It compares exact
actual ref bytes/typed IDs and the ordered `commit ...` lines from Go's
`log` for valid and invalid revision operands, and verifies packed-only copies
of the imported Pebble repository. The harness also uses independently pinned
native tag fixtures to check name binding and absence of tag peeling. It
tests malformed bytes, missing objects, case/prefix collisions, unsafe files,
symbolic HEAD and unborn semantics. Repository byte/path snapshots are
compared before and after every Blood inspection.

114/114 integration cases passed with the final native CLI, plus all 14
Blood-native test definitions and zero lint findings. Randomized typed-ref
roundtrip passed 64 native seeds and 1,000 VM fuzz cases. Existing 65/65 pack,
124/124 graph, and 164/164 codec integration checks still pass.
This is read-only parity for the currently supported data, not a new Git
import/export implementation or an assertion that Go import preserves
annotated tag metadata, signatures, extra Git headers, submodules or differing
author/committer timestamps. Human Go log date/message rendering is not yet
ported; ID history and structured data API are verified separately.

Remaining: CAS/ref update and writer barriers, transactional branch/HEAD
publication, crash recovery and worktree/staging workflows, complete inventory,
pack repair, cross-platform behavior, untrusted-repository hardening and
production crypto audit. Keep real repositories and Go baseline intact.
