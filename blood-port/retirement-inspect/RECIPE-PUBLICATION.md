# RR01B — explicitly publish a durable retirement receipt (no reclaim)

Native Blood primary development. On the existing actual archive metadata,
first run read-only `inspect`, then explicitly request publication with
the reported current expected digest:

```sh
pebble-retirement-inspect inspect /absolute/repo worktree-completed-<32-lowercase-hex>
pebble-retirement-inspect publish-recipe /absolute/repo worktree-completed-<32-lowercase-hex> --expect <expected_sha256>
```

The command publishes **only** the canonical v1 duplicate backup recipe
previously qualified by the Python sidecar. Both ordinary independent image
slots remain, including the original displaced dirty file inode. No unlink
or compaction in this native milestone; no active v4 worktree recovery code,
dispatcher, default route, object/ref/index/worktree mutation or automatic
cleanup. No storage savings claimed for publication alone.

## Fresh proof and immutable record

Uses the exact RR01A archive validation and existing native lock order. Under
held existing nonblocking exclusive worktree and writer locks, bind the
explicit expected SHA to the current anchored metadata/guard/archive
identities, canonical intent/ticket SHA, state, recipe SHA and original/
backup metadata. Accept the initial duplicate-present expected token on
exact retry after an immutable matching staged or published receipt, as well
as that current state's fresh token. The duplicate slots must still exist
under BEFORE/OLD and be independently validated; quarantined/compacted states
refuse publication. No ref/HEAD/index or live data reading.

Validate exact original and backup bytes/metadata and directory/guard pins
again, reaffirm both durable image slots with fsync, stage canonical
receipt in exclusive private fixed reserved filename
`duplicate-backup-recipe-stage-v1.json`, write all, fsync file, close,
fsync archive directory, re-read exact bytes, verify fresh pinned state and
publish via Linux renameat2(RENAME_NOREPLACE), never replacing an existing
destination. Fsync archive, verify newly visible receipt inode and exact
bytes, reaffirm it and fsync directory; recheck original, duplicate,
intent, ticket, guards and namespace before success output. Matching existing
receipt is re-read, fsynced, directory-synced and reaffirmed without replacing
its inode. The content hash is a checksum, not an authenticated signature.

An exact staged receipt may be resumed after fresh revalidation and fsync.
An incomplete/partial/malformed or foreign stage refuses with both original
and duplicate untouched; no cleanup/delete command is implemented. Resume
after process interruption at complete stage or published receipt is safe
under cooperating lock contract, not a power-loss simulation. Failure or
termination before receipt visibility never removes stored image data.
Foreign/ambiguous names and mismatched expected digest refuse without success
output. Native read-only preview adds recipe-staged state only; previous
states' JSON and expected digest remained byte-identical to the earlier
binary on same archive. No auto publication or deletion occurs by reading.

Documented fault points (stderr marker and stdin wait for `--pause=...`,
or injected refusal via `--fail=...`): before-stage, stage-created,
stage-written, stage-synced, before-rename, recipe-renamed, recipe-synced.
Explicit test options are not used in ordinary requests.

## Verified results

Actual native **38/38** publication tests plus **34/34** previous actual
read-only integration tests and **3/3** native unit definitions passed.
Native uncached check/release build passed. Lint produced two advice only:
existing local ID unmarked Copy and adjacent string roles in token builder
(qualified by old/new exact JSON differential); no errors.

One actual 16 MiB dirty image fixture: native receipt bytes **exactly**
match reference Python canonical serializer, both 16,777,216-byte original/
backup remain after publication, same original inode/mode/mtime/bytes and
all non-receipt snapshot records unchanged; initial/current expected digest
idempotent reaffirm, previous inspector JSON exactly equal before/after.
Qualified Python reference compact helper consumes the native receipt on
this disposable test only (native never removes any preimage).

Actual SIGKILL and injected fault at all seven checkpoints; exact completed
stage/published receipt resumes, an empty newly created stage safely refuses
and preserves both files. Stale/bad expected token, foreign receipt/stage,
ambiguous pair, active/legacy lock, corrupt original/backup/intent/ticket,
already compacted archive refuse with no mutation or stdout success.
Eight process-injected namespace races before stage/no-clobber/after rename
or sync refuse without clobber. Snapshots cover all ordinary file identity,
mode, size, link count, ownership, modification times and bytes, excluding
the explicitly changed receipt/stage/archive-dir metadata.

Scope: Linux x86_64 qualified, existing cooperative guard protocol and
private archive. No proof against malicious same-UID noncooperating writers
or arbitrary OS corruption. The retained original is never reclaimed; future
RR01C duplicate compaction is independently scoped and reviewed.

## Reproduce (actual disposable fixtures)

```sh
blood check pebble_retirementinspect
blood test pebble_retirementinspect --engine native
blood lint pebble_retirementinspect
blood build pebble.retirementinspect.main --release -o retirement-inspect/pebble-retirement-inspect
python3 retirement-inspect/test_publish_recipe.py \
  --helper retirement-inspect/pebble-retirement-inspect \
  --old-helper /path/to/qualified-rr01a-helper \
  --bundle /path/to/qualified-native-fixture-producer-bundle \
  --reference /path/to/qualified-retired-archive-reference-experiment \
  --out /new/disposable/qualification
```

The earlier `test_integration.py` was rerun unchanged against the new binary;
see inspection-regression.json and publication-qualification.json for exact
case evidence. The actual fixture producer is the separately qualified
5a1ecb large ROCK policy bundle emitting the same v4 archive format. Old
binary and source are from prior RR01A frozen qualification. No real
repository data was used or modified.
