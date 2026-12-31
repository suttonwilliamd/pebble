# Pebble Blood public native command bundle (experimental, Linux)

One user-facing Blood command, `pebble-blood`, routes to native Blood helper
executables installed **alongside it**. This initial packaging is explicitly
a multi-executable bundle, not yet a single independently deployable
binary. The launcher replaces its process using native exec, not shell,
Python, PATH lookup, text capture, or a Go fallback. Original binary
stdout/stderr, arguments, child exit status and signals are preserved.
UTF-8 CLI arguments required (invalid byte sequences explicitly rejected).
Use a trusted installation directory; helper binaries must be built from
this matching source tree. The extra launcher process image/exec startup
cost is not included in previous direct-helper performance timings; no
claim of equal bundle timings without measuring.

## Build and package

With Blood 0.0.26 and Clang compatible with the pinned workspace, build
the existing native roots per their READMEs, plus commit-workflow and
public-cli. A matching build needs these eleven executables:

```
public-cli/pebble-blood
repo-foundation/pebble-repo
add-workflow/pebble-native-add
commit-workflow/pebble-native-commit
inspection/pebble-inspect
diff-log/pebble-diff-log
format/pv2-codec
packed-ref-writer/pebble-packedref
single-restore/pebble-singlerestore
nested-restore/pebble-nestedrestore
guarded-checkout/pebble-guardedcheckout
```

```sh
blood check pebble_public
blood lint pebble_public
blood test pebble_public --engine native
(cd public-cli && blood build --release -o pebble-blood)
(cd commit-workflow && blood build --release -o pebble-native-commit)
(cd guarded-checkout && blood build --release -o pebble-guardedcheckout)
sh public-cli/install-bundle.sh /some/new/trusted/bundle-directory
```

The install helper merely copies prebuilt executables, does not fetch
software. It requires a new directory and never overwrites an existing
bundle. Python is only used for the disposable qualification harness.

## Command contract

Explicit repository path for every command except init/discover, which
use their current directory. Path selection is root-relative. Repository
paths/selection are subject to all underlying safe bounded helpers'
limitations. New commit metadata/time is deliberately explicit. Keep
intent folders outside worktree, use a distinct existing directory per
new add/commit and retain it for exact resume.

```text
pebble-blood init
pebble-blood discover
pebble-blood add <repo> <external-intent-dir> --file <leaf> [--file <leaf> | --delete <missing-tracked-leaf>]...
pebble-blood resume-add <repo> <same-external-intent-dir>
pebble-blood enable-staging <repo>
pebble-blood commit <repo> <external-intent-dir> <author> <email> <committer> <committer-email> <signed-seconds> <nanos> <offset> <message>
pebble-blood resume-commit <repo> <same-external-intent-dir>
pebble-blood resume-prepared <repo>
pebble-blood status <repo> [--staged|--unstaged]
pebble-blood show <repo> [revision] [-- file]
pebble-blood diff <repo> [--staged] [rev [rev]] [-- path...]
pebble-blood log <repo> [revision]
pebble-blood head <repo>
pebble-blood list-refs <repo>
pebble-blood history <repo> [revision]
pebble-blood resolve <repo> <revision>
pebble-blood get-ref <repo> <ref>
pebble-blood verify-graph <repo> <typed-object-id>
pebble-blood ref <repo> <name> <expected-id|-> <new-id>
pebble-blood restore <repo> <revision> <regular-leaf>
pebble-blood recover-root <repo>
pebble-blood recover-nested <repo>
pebble-blood checkout <repo> <existing-short-branch>
pebble-blood recover-checkout <repo>
```

Restore routes a root leaf to the already-qualified single-leaf helper
and a nested path to the existing-parent version. Root-level restore
supports the previously qualified regular or literal-link leaf; nested
restore requires a regular leaf with existing ordinary parents. Both
refuse unsafe originals, unsupported links/transitions, whole trees, or
missing parents. Explicit
recovery command must match journal operation; do not guess or run one
then another on a live repository. Checkout is a separate guarded operation:
switch to an existing short branch name only (not a tag, arbitrary
revision or detached HEAD), committed HEAD and verified staging-v1 index
required. It supports an identical committed tree without touching working
files, or up to 32 changed root-portable regular leaves present in both
trees, where every live original is clean; 64 MiB per leaf and 128 MiB
combined original/target byte bound. It preserves unrelated dirty
tracked and untracked content, refuses substantive staged changes,
additions/deletions, changed symlinks, nested or unsupported changes and
foreign live replacements. Only an exact matching Go v5 checkout journal
can be resumed with recover-checkout; existing recover-root and
recover-nested still handle specific v4 restore journals only. A generic
recover command is not supported, and no automatic fallback/reconciliation
is performed. See guarded-checkout/README.md for precise bounds. No
general checkout, merge, remote, full fsck, unqualified mutation,
implicit add-all, or general Git replacement claim. Unsupported commands fail with explicit message and
exit 2, missing installed helper exit 127. Native helper failure/status
is retained (notably uncertainty exit 3). For an interrupted add/commit,
use matching saved exact intent; never automatically recapture.

## Qualification

```sh
python3 public-cli/test_integration.py --go /path/to/pinned/go/pebble \
  --report public-cli/public-cli-results.json
python3 public-cli/test_checkout.py --go /path/to/pinned/go/pebble \
  --go-helper /path/to/go-restore-helper --report public-cli/checkout-results.json
```

Tests create a fresh temporary native bundle and disposable repositories.
The original 44 public CLI checks are retained against pinned Go b27e8fbd38d37e4f79c57dc45133321165f36f6e:
native init/add/commit stage A / working B, deterministic exact object ID,
second commit and parents, Go fsck, exact status/show/diff/log including
non-UTF8 binary file contents, ref and historical restore, no PATH shell
redirection/injection, unsupported command and missing helper, fault and
SIGKILL exact-intent recovery, stale intent, live competing add, malformed
external intent and non-UTF8 argument rejection. Guarded checkout adds 46/46 independent public bundle integration checks
and a route unit test. Both launcher native definitions pass, zero lint.
The guarded-checkout helper now qualifies bounded multi-file replacement
with 138/138 additional checks and exact indexed original-Go v5 recovery.
See guarded-checkout/README.md for scope and test-only helper build. No actual user's repository or
upstream source modified. Next consolidate existing helpers into
in-process library APIs plus one program root (without duplicate writer
implementation or nested service grants), expand command parity and
repeat crash/interop/performance qualification.

## Explicit experimental completed ADD intent retirement

For an explicitly owner-private 0700 external intent directory, and only when
using a disposable repository with no GC/pruning or unknown maintenance:

    pebble-blood add <repo> <private-0700-intent-dir> --retire-completed-no-gc --file <path>
    pebble-blood resume-add <repo> <private-0700-intent-dir> --retire-completed-no-gc

Normal ADD remains exact full PBADD with no compaction. The opt-in command
stages first, then seals and compacts the exact same source under fresh guarded
identity, graph, and physical-byte checks. A nonzero retirement-after-staged
error means ADD acknowledged its stage but retirement was deferred/uncertain;
explicit resume revalidates actual observed state, never applies a compact
receipt as a new ADD or recaptures changed bytes. Existing compact-only resume
requires the opt-in flag and exact installed stage. Stale, superseded or
ambiguous recovery refuses and retains evidence; no directory sweep.

Compact receipts depend on the repository's advisory retention pins and
exact physically bound object store and external directory. Old Go v2 readers
can inspect committed history, but cannot enforce these pins against future GC.
Old native ADD does not understand PBCMADD. Preserve full independent backups
for migration; this mode does not authorize GC, default retirement, marker
changes, pin release, arbitrary repository deletion, or retired worktree archive
cleanup. Include receipt, pin, compact, pending swap and any restore archive
bytes in retained storage; count full synchronous stage+retirement in latency.

## Explicit experimental completed nested restore retirement

 `pebble-blood restore <absolute-nonalias-repo> <revision> <nested/path> --retire=single-copy-v1`
 or `pebble-blood recover-nested <absolute-nonalias-repo> --retire=single-copy-v1`.

Default restore/recovery keeps both archived images and the original exit
contract. Opt-in retirement starts only after durable v4 journal completion,
preserves the single unique dirty original and validated compact receipt,
and removes only the independently equal duplicate under the existing held
guards. Exit 4 means completed restore with retirement deferred or uncertain;
review the named archive and retry the documented standalone expected-token
operation, not the completed restore. No automatic sweep, GC, root-level or
checkout option, or production qualification. Old Go does not interpret
the native compact receipt; preserve independent backups before migration.


## Explicit experimental named recovery report (keep both images)

Use `pebble-blood restore <absolute-nonalias-repo> <revision> <nested/path> --report-recovery`
or `pebble-blood recover-nested <absolute-nonalias-repo> --report-recovery`.
This opt-in supports an existing tracked regular replacement with a single-link
ordinary original, not arbitrary tree checkout or creation/deletion. Incompatible
with `--retire=single-copy-v1`. The existing plain command still emits exactly
`OK`; reporting does not initiate compaction, publish a receipt, or delete data.

After the existing durable journal completion, the helper validates the exact
completed archive under the already-held guards and emits schema-1 JSON
with `restore:complete`, `recovery:verified`, a named archive and its independent
preimage report. Both original and backup remain. Exit 4 in this mode means
restore is already complete but the recovery report is unverified. Inspect the
exact named archive; do not replay restore. A process interruption before the
acknowledgement may leave an active journal or a completed archive whose name
was not delivered. Use explicit recovery only for an active matching journal;
if completion happened without ACK, first establish the exact archive name by
explicit inventory/inspection. Never select the newest archive blindly.
No automatic archive inventory or preimage export CLI is implemented.

For a known exact archive, the separately built matching native helper
`pebble-retirement-inspect inspect <absolute-nonalias-repo> <archive-name>`
validates the completed archive read-only. The default public 11-helper
installation does not include this standalone executable; build/install it
explicitly from the same qualified source. The output is a verification report,
not an exported preimage. This remains an experimental Linux scoped feature.
