# Intent retention preview and design oracle

This is a portable, isolated, read-only Linux Python prototype for the
retention design in DESIGN.md. It is NOT the native Blood implementation,
an authenticated receipt protocol, a generic fsck, or permission to compact.
It emits no receipt and never deletes, truncates, rewrites, creates, repacks,
GCs, or repairs any repository/intent/archive entry. Filesystem access time
may naturally change from reads. Operate on disposable synthetic repositories
until a future native, guarded implementation is qualified.

```sh
python intent-retention/report.py --repo ./disposable-repo \
  --intent ./external-add-intent --intent ./external-commit-intent
python intent-retention/test_report.py \
  --init repo-foundation/pebble-repo \
  --add multi-add/pebble-multiadd \
  --commit commit-workflow/pebble-native-commit
```

No filesystem search outside explicitly supplied paths. No parent traversals
or followed symlink components. Existing raw pack-only staging-enabled
format 2 repositories, <=64 MiB pack payload inventory, <=128 packs,
<=100k typed records, <=8192 per add bundle and <=64 MiB batch. Read-only
shared nonblocking worktree/write guards, existing files only; no lock
creation. Reject active worktree journal/legacy locks, unsafe files and
malformed raw pack namespace; exact checksums, derived index/catalog,
typed address and wire equality. Exact bundle root/meta inode binding,
outer and sidecar/batch checksums, expected selection tree/capture proof
and full selected set closure, symbolic HEAD/current ref/current index
observations. Rechecked named inode/namespace pins. This deliberately
does NOT reproduce every native canonical semantic verifier or durability
barrier; a positive review candidate is still only a preliminary design
review, never evidence to execute compaction. Future native implementation
must use existing full verifiers under guarded receipt/retention transaction.

Report pending/stale/superseded/malformed/wrong-bound inputs separately.
An exact currently installed add with physically equal all payloads can
show arithmetic potential duplicate payload bytes. Later live edits are
not recaptured. Hardlinked bundle files are not compaction review candidates.
The already-small recognized commit intent is counted but always retain-only.
Explicit recognized intent apparent bytes sum descriptions (duplicate
paths therefore sum again), while allocated-byte estimate deduplicates
device+inode across recognized intent files. Extra directory artifacts
are counted as entries but not claimed as recognized intent size.
Raw pack bytes exclude indexes/catalog and are not total repo metadata.
Retired archive immediate ordinary/symlink members inventoried by stat,
never followed and never eligible for cleanup. Nested/unrecognized archive
member layout refuses rather than recursively traversing.

## Verified evidence

- 16/16 small disposable actual native fixture tests: exact installed
  and later unstaged edit, no intentional snapshot changes, duplicate
  allocated accounting, hardlinks, directory/file symlinks, in-repo intent,
  wrong binding, tampered intent, prior pending/missing store, superseded
  stage, current vs previous add, committed add/retain-only commit bundle,
  retired dirty preimage/symlink stat-only archive, shared guard contention,
  active recovery and corrupt physical pack refusal without repair.
- Real existing disposable 16 MiB +64 small files +ignore fixture:
  4,252 sorted records; 17,228,616-byte exact installed external bundle,
  17,231,872 allocated bytes; 17,046,087 payload bytes arithmetic removal
  potential, 174,344-byte exact recipe and 8,097-byte original sidecar,
  plus future receipt framing/retention overhead. All 4,252 physical
  immutable wire bytes verified equal to saved bundle. No bytes reclaimed.
- Separate disposable committed fixture had exact 320-byte external
  PBCOMMIT, 4,096 allocated bytes; retain only.
- No performance comparisons made, no cleanup implemented, no actual
  user repositories accessed.
