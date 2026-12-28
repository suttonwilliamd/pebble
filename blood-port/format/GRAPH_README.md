# PB-BLD-03: read-only loose object closure verification

Build on PB-BLD-01 canonical native object codec in the same package. This
milestone is a Linux-only read-only subset of the pinned Go `internal/storev2`
reader and graph verifier (commit b27e8fbd38d37e4f79c57dc45133321165f36f6e).
No actual user repository was used in tests.

## Reproduce

```sh
blood check
blood test
blood lint
blood build --release -o pv2-codec
go build -o go-fixture go_fixture.go
python3 check_graphs.py ./pv2-codec --go-fixture ./go-fixture --report graph-results.json
python3 check_goldens.py ./pv2-codec --report golden-results.json
```

Go is optional for the fixture harness; omit `--go-fixture` to run the other
cases. The independent fixture generator uses only the Go standard library to
construct a valid synthetic graph of seven unique objects (chunk/page/manifest,
tree, PB12 commit and tag). It does not use the Blood codec or modify a real
repository. The original Go contract fixture corpus remains unchanged.

Commands:

```sh
./pv2-codec verify-graph /path/to/disposable-repo pv2:commit:sha256:...
./pv2-codec copy-loose /path/to/disposable-repo pv2:chunk:sha256:... > copy.bin
```

`verify-graph` prints an `ok` row with number of unique objects, traversed
edges and number of verified bytes read. `copy-loose` verifies one object's
exact address and structure before it emits the envelope; **it does not
promise that dependencies exist**. On failure, both exit nonzero without
success output. Do not redirect output onto an input object.

## Implemented

- Open an exact explicit repository root (no discovery/migration); walk each
  path component from a held Linux directory descriptor with no symlink
  following. Anchor metadata and ordinary object/reference directories via
  no-follow directory descriptors. Open only computed typed object filename
  leaves, nonblocking/no-follow; require ordinary file using descriptor stat,
  bound size before read, and verify canonical envelope, kind and SHA256.
- Parse all four exact upstream capability markers (bare, filesystem, staging,
  filesystem+staging). Require appropriate capability for symbolic-link
  entries and PB12 committer extension when verifying graph semantics. No
  marker, ref, guard, file or directory is created/changed.
- Iterative postorder DFS over typed IDs, including every merge parent and tag
  target. Active/done states detect cycles and repeated shared objects.
  Graph-local limits match Go: 100,000 unique objects, 1 million edges,
  64 MiB metadata accounting, 4,096 stack depth, 1 TiB read budget. Node cache
  retains only metadata; chunk bodies are reread and verified when hashing
  reconstructed manifests. Individual wire buffers are bounded at 8 MiB+13
  (metadata 1 MiB+13); unlike Go's streaming chunk loader, the prototype
  temporarily buffers one complete object.
- Exact page membership lengths, manifest root length and canonical page
  partitions; actual reconstructed raw-file SHA-256; repeated pages/chunks
  counted in order; symbolic-link target is literal nonempty <=65,535 byte
  data without NUL, never traversed or materialized.
- Go validates packed copies even when a loose object exists. Because the
  Blood pack reader is not implemented, this milestone rejects any
  `pack-*` metadata entry (catalog, index, pack, even malformed) rather than
  ignoring or treating a pack as valid. It is not a full inventory/fsck;
  unreachable loose objects are not checked.

## Verified

The final graph suite passed **124/124** cases, including all 101 valid native
object fixture closures and all eight formerly graph-deferred failures
(length, partition, missing, whole-file checksum and literal link-target).
Independent Go-created graph passed; its bare-marker variant refused the
committer extension. Extra cases include corrupt root/child, missing actual
child, old marker, symlink object/objects/meta/root ancestor, FIFO object,
pack catalog, physical oversize, and 4,097-deep tag chain. Before/after
content/path snapshots of fixture repos match for all successful canonical
operations and the Go-generated graph. The 164/164 codec checks continue to
pass, all eight native Blood test definitions pass, and lint reports zero
findings. Real cryptographic cycles cannot feasibly be manufactured in valid
content-addressed fixtures; the active-state check is present, but no claim
is made that a real valid hash cycle was tested.

## Remaining limitations / next step

No actual packed-object handling, refs/CAS, writes, repairs, indexing, graph
publication, inventory, worktree, crash recovery, or migration. Linux only:
the explicit open flags are Linux-specific. The pinned directory handles
and no-follow leaf opens prohibit symlink traversal, but this prototype is
not a frozen transactional view of concurrently changing or maliciously
renamed repositories. Metadata entry listing uses the Blood stdlib's complete
directory list before checking its entry count; bound-before-allocation
directory enumeration remains a hardening task for untrusted massive
directories. The bundled Blood crypto is pre-alpha and unaudited. Do not
replace the existing Go repository reader or operate on untrusted production
repositories until filesystem/crypto, packed inventory, race/fault behavior,
and cross-platform compatibility have independent validation.

Next: shared platform/store foundation, exact packed reader, pinning and
bounded streaming reads, inventory and then guarded immutable writes.
