# Experimental explicit named recovery report, no compaction

Source base 14d34ade1c6722162e7d833b8fe0049c99f8ef28 (tree
551cf2434e9ce428b64663dd1c8524def4d45a62), qualified typed source tree
d89aba52d3ae39f0c84f34a3499ee73cf77ddec5, blood-port subtree
0def35c82c014be81c1db57922134705848d5606. Three changed source files only,
isolated candidate, no active source/remote/default mutations. Blood 0.0.26
#9278c48e and Debian Clang19.1.7. Focused native typecheck passed, 6/6
native unit definitions, three release roots built (nested restore, public
launcher, standalone inspector). Other measured helper binaries byte
identical to qualified baseline. Candidate manifests included.

## Explicit contract

For the existing nested regular tracked replacement only:
```
pebble-blood restore ABS_REPO EXACT_REV assets/scene.bin --report-recovery
pebble-blood recover-nested ABS_REPO --report-recovery
pebble-retirement-inspect inspect ABS_REPO worktree-completed-<exact-name>
```
Default unflagged output remains exactly OK newline; single-copy opt-in
contract remains unchanged and mutually exclusive. Report preflight
rejects missing original, nonexisting target, untracked keep, hardlinked
original, xattrs, non-private metadata, root/alias and incompatible flags.
Start path does not write new records for refusal. Recovery accepts only
matching existing regular replacement active journal shape.

After the existing durable journal rename and metadata sync, invoke the
existing read-only archive inspector with same held descriptors/guards,
not a new transaction, no new receipt or compaction, no extra writes
beyond existing restore. Verify both old and before independently equal,
same original and exact archive namespace, output schema1 with
restore=complete,recovery=verified,archive and nested archive_report.
Standalone inspector matches this exact report. If postcompletion proof
fails, return exit4 with restore=complete,recovery=unverified and exact
archive name plus stderr reason; never claim rollback or replay restore.
A process kill before completion has no success ACK; exact active journal
can be recovered. A kill/fault after durable archive publication but before
ACK can leave a completed archive with no emitted handle; test locates
exactly one new archive in controlled fixture and verifies it. No automatic
general archive discovery or newest-selection claim; future explicit
inventory/export needed. Current standalone inspector is separate
qualified helper, not part of default 11-helper installation bundle;
direct byte recovery verification in test is not a user export CLI.

## Qualification and matched workflow

Actual 14/14 public cases passed: help, old/new plain ACK equality, report
+ independent inspector/digest, single-copy agreement, 7 incompatible/
unsupported refusals (snapshot exact), active SIGKILL/recover, postcompletion
no-ACK. Exact historical target, unrelated staged/dirty/untracked/ignored
preserved, named archive retains original and duplicate. No automatic
production cleanup.

Three fresh randomized same-contract pairs, 16MiB, five history, 64 source
files + config, true unrelated staged path, unrelated dirty path and ignored/
untracked, unique dirty original. 330 historical images, 66 staged images
(native) and exact index/HEAD before and after. Git path-limited stash
+ exact resolve + historical restore + exact stash show, vs candidate
report + independent inspector. Git stash retained; native two archived
preimages retained. Direct native archived-byte hash verification measured
separately (.0156-.0170 seconds), not a shipped export command.

| Actual workload (median n=3) | wall CLI | range | CLI operations |
|---|---:|---:|---:|
| Git preserved | 2.776904s | 2.671869–3.276383 | 4 |
| Pebble named keep-both candidate | 8.533340s | 8.423338–9.890387 | 2 |

Git is ~3.07x faster. Candidate solves explicit named discoverability, not
a demonstrated speed improvement. Previous opt-in single-copy median
8.951806s on separate cohort with overlap: cannot claim speed improvement
across cohorts. Candidate native restore+report median8.474416s, independent
inspector .058925s. Git preserved 100,751,651 logical retained bytes,
candidate metadata 51,315,781 + full external intents 85,907,724 =
137,223,505 logical bytes. Git loose baseline, no GC; native default add
intents not compacted. Different durability and recovery surfaces, no
universal parity or speed win.

## Causal diagnostic, not benchmark timing

Actual separately instrumented pair uses copies of the exact failed
preflight fixture (immutable physical packs and worktree bytes same).
Staged mode retains actual unrelated staged index; neutral counterfactual
changes only the copied fixture's index to known canonical neutral marker,
leaves staged physical objects as valid orphans (test counterfactual, not
real user change). Both independently verify 4299 typed records, 330
historical files, exact dirty original and target, unchanged per-lane index.
Existing libc phase shim counts returned bytes/calls, not physical disk I/O.
Diagnostic staged vs neutral: 9.804 vs 3.035s instrumented wall; pack
returned bytes 3,356,616,196 vs 1,005,801,023; pack opens 617,459 vs111,563;
fsync exact 20 each. After-retire phase .050 vs .044s, zero pack reads.
Source confirms s.physical fast path admits neutral index only; staged
snapshot independently verifies current/base/staged tree/catalog across
repeated pins. Main cost is repeated proof, not new ACK/inspector. No
optimization implemented or default integrity relaxation. See profile JSON
phase counters and profile.py with existing independently qualified shim.

Source, focused tests, both reports, raw profile, candidate binary manifests
and modified harness included. Baseline recovery harness separate frozen
artifact; no upstream changes.
