# Pebble managed experimental CLI pilot (WG-10)

Separate opt-in Blood-native Linux command-line pilot for explicitly managed
large assets. Not the ordinary Pebble V2 CLI, not the Go implementation,
not a working-tree replacement or general Git-compatible repository.
The pilot uses the bounded authenticated transaction-segment engine.
No real repository migration, default activation, GC or implicit deletion.

## Build and try in a disposable workspace

Requires Blood 0.0.26 and Clang 19 on Linux; from this directory:

```sh
blood check --offline --all-errors
blood build --release --offline -o pebble-managed
./pebble-managed --help
```

Create new disposable absolute paths (the parent directory must exist, and
may not be inside Git, normal Pebble or another managed repository).
Use ordinary local input files; symlinks and non-regular/multiply linked
input files are refused.

```sh
mkdir /tmp/pebble-managed-demo
printf 'hello world' > /tmp/pebble-managed-demo/input.txt
printf 'PEBBLE' > /tmp/pebble-managed-demo/edit.bin
./pebble-managed init /tmp/pebble-managed-demo/repo
./pebble-managed enroll-files /tmp/pebble-managed-demo/repo source.txt /tmp/pebble-managed-demo/input.txt
```

Enrollment prints **generation token**, map hash and a byte counter. Retain
the first token independently outside the managed directory (the caller's
expected generation). Substitute it literally for `OLD_PIN` below.
A patch specifies exact asset label, zero-based decimal byte offset, and
replacement file. It is length-preserving; it does not insert bytes.
The example replaces the six bytes at offset 5 with six bytes.

```sh
./pebble-managed status /tmp/pebble-managed-demo/repo OLD_PIN
./pebble-managed patch-files /tmp/pebble-managed-demo/repo OLD_PIN source.txt 5 /tmp/pebble-managed-demo/edit.bin
```

Retain the new token as `NEW_PIN`. Try:

```sh
./pebble-managed log /tmp/pebble-managed-demo/repo NEW_PIN
./pebble-managed diff-pinned /tmp/pebble-managed-demo/repo OLD_PIN NEW_PIN
./pebble-managed export-pinned /tmp/pebble-managed-demo/repo NEW_PIN source.txt
./pebble-managed scrub /tmp/pebble-managed-demo/repo NEW_PIN
```

Status/log report authenticated **managed metadata**, not live worktree
contents or proof every cold data record exists. Export reconstructs exact
historical raw bytes (binary stdout). Diff emits precise changed ranges.
Scrub verifies the complete pinned ancestor segment chain, all physical
segment commitments, initial guide/pack, every node representation and raw
historical tree closure. Pinned reads require retained ancestry on published
HEAD; missing future segment payload does not supply data to an older pin.
For lost acknowledgment retry same patch input and old pin exactly; it must
resolve to the existing generation, conflicting stale inputs refuse. Inputs
can be multiple explicit label/file pairs or label/offset/file triples in
one atomic operation; the pilot sorts canonical labels and refuses aliases,
duplicates, traversal, unknown paths and out-of-bounds replacement. Expert
commands enroll-request and patch-request accept canonical PBMEN1/PBMUP1
request files without exposing fixture fault injection hooks.

## Boundaries

Linux-only private owner/cooperative writers; no hostile same-UID race or
physical power-loss certification. Up to 128 generations and initial assets,
128 MiB total initial data, 4 MiB serialized patch batch, 512 KiB per path,
bounded catalog/pending resources, explicit refusal at limits. No primary
working-tree autodetection, add/delete/rename/mode changes after enrollment,
symlinks, merge, remote collaboration, user author/time metadata or arbitrary
Git interchange. No in-place migrations. A distinct pilot marker and
unsupported .pebble/format sentinel prevent ordinary v2 read/init from
treating it as a v2 repository. Existing paths are never overwritten by
init; a failed initialization may retain an owned temporary sibling for
inspection. Do not use valuable repositories or assume unsupported features.

## Qualification

Locally built native release SHA256
`58a6c2a4e99e4c8d79d8290688d3b10f4d509f4715c89e1135b0d86401d78832`
(Blood 0.0.26 / Clang 19). Two fresh independent end-to-end invocations of
check_pilot.py passed 12 groups and produced byte-identical reports.
The test uses actual entrypoint commands, safe new absolute directory
creation and ancestor detection (empty Git placeholder not treated as
a repository), exact selected ordinary input, canonical unordered batch
serialization, raw format options, stale/idempotent pin behavior,
cross-leaf atomic patches, all historic raw exports, refusal of invalid
input and unsupported operations. The real six-snapshot 2x16 MiB plus
source fixture checks 18 historical raw file outputs and exact independent
canonical segment/gen/guide/map bytes. Both actual ordinary Blood v2
launcher and pinned Go reference refused pilot root init/status/fsck/log
(or discover) without changing any files, both before/after enrollment.
No power-loss or production qualification.

A path-filtered hosted Linux pilot workflow builds the pinned Blood
toolchain, unchanged v2 bundle and Go reference, then runs the same
independent end-to-end test. Hosted result separate from the local pass.
No default bundle/installer routing change. The next milestone
WG-11 is a bounded lossless Git interchange pilot into a fresh disposable
repository, explicitly refusing unsupported history modes/paths/merges.
