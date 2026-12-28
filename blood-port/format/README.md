# Pebble v2 canonical object codec (Blood experiment)

Milestone PB-BLD-01. This is the first side-by-side foundation of the Blood rewrite,
not yet a repository manager or a replacement for Pebble's Go implementation.

**Source of truth:** Pebble mainline commit
`b27e8fbd38d37e4f79c57dc45133321165f36f6e`, particularly
`docs/contracts/v2.md`, `internal/storev2/{format,validate,metadata,manifest}.go`,
and the independent `internal/formatcontract` fixture contract. The unchanged
`testdata/v2.json` has SHA-256
`00b6dbee0d9ebe8b31dd6a8be8d830772b19b8fb01abb692f1ef496faaf5bb62`.

## Reproduce

Use Blood 0.0.26 and a supported native compiler toolchain (Clang 16+ on Linux).
From this directory:

```sh
blood check pv2 pv2_cli
blood test pv2
blood lint pv2 pv2_cli
(cd ../format-cli && blood build --release -o ../format/pv2-codec)
python3 check_goldens.py ./pv2-codec --report golden-results.json
blood test --engine native --seeds 64 -k 'chunk roundtrip'
blood test --engine vm --fuzz 1000 -k 'chunk roundtrip'
```

The fixture harness creates only temporary synthetic files. No actual Pebble
repository, stored object, remote, or user history is read or written.

## Implemented API

`codec.blood` defines:
- Exact fixed-width `PB2\0` header, known addressable kinds 1-6, 8 MiB chunk
  and 1 MiB metadata limits; no trailing/truncated bytes.
- Strict textual typed ID parsing, whole-envelope SHA-256, fresh payload-to-ID
  construction, and declared-ID verification.
- Typed `Record`, `Edge`, `Identity` for chunk, manifest-page, manifest,
  tree, commit, and tag. Structural decode and encode check all fields, links,
  ordering, bounded counts, aggregate lengths, text, path/ref grammar, parents,
  timestamps, PB10 symlink modes and PB12 optional committer.
- Signed-second bits are stored losslessly as u64 two's-complement bits; offset
  spelling is exact. No text normalization, parent sorting, or inferred identity.
- Re-encoding reconstructs the structured fields; it is not a raw input copy.
  Constructor encoding calls canonical payload validation before output.

The CLI reads bounded regular files only:

```sh
./pv2-codec id object-envelope.bin
./pv2-codec verify object-envelope.bin pv2:chunk:sha256:...
./pv2-codec roundtrip object-envelope.bin > reencoded.bin
./pv2-codec new-id chunk raw-file-payload.bin
./pv2-codec parse-id pv2:chunk:sha256:...
```

Nonzero results mean rejected input; `verify` is **address and schema** verification,
not dependency or publication verification. For roundtrip, use a separate output
file and discard any output if the process fails.

## Measured verification

All **164/164** scoped harness cases passed:
- 101 valid native-object goldens match exact encoding, exact pinned SHA-256 ID,
  strict declared-ID verification and fresh payload-to-ID constructor;
- 42 structural-invalid goldens rejected, plus two declared-address failures;
- eight graph-only invalid goldens explicitly **deferred**: their envelopes
  are syntactically valid, so they decode/re-encode exactly; do NOT consider them
  valid graphs;
- 11 supplementary checks for PB12 commit extensions and strict textual IDs.
- 31 protocol and six repository-marker vectors are excluded until their
  separate milestones; the golden corpus itself is untouched.

The independent PB01 fixture class for `tree-overlong-text` is `limit`, but
production Go `parsePayload` performs the minimum-size tree preflight first
and rejects `truncated`. This implementation deliberately follows production
error precedence; both reject the fixture. Corpus error categories are not a
production compatibility API.

Six Blood tests passed, zero lint findings, 64 native seeded and 1000 VM fuzz
cases passed for randomized chunk round-trip/address invariants. This is
reproducible evidence, not formal proof or a claim of secure production crypto.

## Deliberately not implemented here

The later read-only loose graph milestone is documented in [GRAPH_README.md](GRAPH_README.md);
its separate graph suite verifies previously deferred graph-only cases. Still deferred:
pack writes/repair (see the [read-only packed reader](PACK_README.md)), ref CAS
publication (see [read-only refs and history](REFS_README.md)), physical writes,
durable writer locks, worktree recovery,
staging, legacy migration, Git metadata preservation, network negotiation
and sync. These belong in separate dependent milestones and must pass the
remaining official goldens before use with actual repositories.
The bundled Blood crypto is pre-alpha and unaudited; keep this codec experimental
until independently verified for production integrity and security. Compatibility
with Windows/native path materialization has not been tested here.

Design improvements can be explored independently, but never silently change
v2 canonical bytes: a future format/algorithm needs explicit versioned fixtures
and a validated, copy-to-new-destination migration.
