# Blood native CI: independent, reproducible qualification

This workflow is proposed for the Blood branch. It does not change the existing
Go CI workflow, its full Go build/vet/tests/race/fuzz and Docker lanes, or branch
protection. In particular, Blood contains real .go and .c oracle sources and
archives can break recursive Go package discovery. Do not use a broad
blood-port/ or experiments/ Go exclusion; the validated nested module boundary
for incomplete archived source fragments is the correct fix.

## Trusted toolchain

- Linux x86-64-v3, Ubuntu 24.04 runner, Clang 19. Ubuntu's published runner
  inventory currently includes Clang 16–18, so explicitly install the
  official noble-updates clang-19 package and log actual installed version.
  This is a pinned major, not a bit-reproducible frozen entire OS/linker image;
  changes to Ubuntu's patch package can still matter.
- Blood immutable v0.0.26 release, Linux x86_64 archive SHA256
  48d8559540831112ae35d5699db990eec5176566eee8e3ac29505fd34e62c1e6.
  Matches this project's previously measured isolated toolchain provenance:
  blood 0.0.26 (#9278c48e, store vintage #33f2e756).
- Official release source tag resolves to
  5e39bf1df33b6f948a10ad29dc8060682bf0233d. Exact pinned installer bytes
  SHA256 274a4dcb8b763c0f565110f77aa764f26b1d46dd071cbed569ecf195ede8adb3.
  Installer syntax and documented --archive/--checksums/--no-default flags
  checked locally. CI downloads both via HTTPS, hashes independently before
  execution, then uses installer archive safety checks. Not curl | sh;
  no fetching a mutable latest installer. The trusted release hash is in
  workflow source, not downloaded at runtime as sole verification.
- Fresh private toolchain/cache in RUNNER_TEMP, direct pinned executable
  path, toolchain auto-download disabled, local dependencies and offline
  compiler mode. No cache reuse of verdicts, no secrets, no package updates,
  no deployment or mutable Git refs. Checkout has read-only contents scope
  and does not persist credentials. No pull_request_target.
- AVX2 and BMI2 capability checked; missing CPU/compiler/archive is a real
  setup failure, not a substitute compiler or fake test pass.

Sources:
[immutable release and assets](https://github.com/anomalyco/blood/releases/tag/v0.0.26),
[published asset digest](https://github.com/anomalyco/blood/releases/expanded_assets/v0.0.26),
[pinned installer](https://raw.githubusercontent.com/anomalyco/blood/5e39bf1df33b6f948a10ad29dc8060682bf0233d/tools/install/install.sh),
[pinned platform requirements](https://github.com/anomalyco/blood/blob/v0.0.26/README.md),
[Ubuntu runner image](https://github.com/actions/runner-images/blob/main/images/ubuntu/Ubuntu2404-Readme.md),
[Ubuntu Clang 19 package](https://packages.ubuntu.com/noble-updates/clang-19).

## What this lane actually tests

The exact inspected branch was f1683f448a642800d12c340a6eb839ec503ac3a8
(tree 778a9e5aab35d29df402417de7b61f7e4e2abbb2). Its existing Go ci.yml
matches the Go performance branch's tested snapshot (blob
60a53522b42160a5f46e9b68c1b2f9809350f56f).

Workspace manifest inventory is validated before compiler install:
28 member packages, 22 test-containing packages, 57 native test
definitions, 24 declared executable roots. Any unknown/missing executable
root or unexpected drop below the test-count floor fails. New test packages
are discovered from their member source. The parser deliberately accepts
the current simple manifest and test declaration syntax; future syntax must
update this small checker and be tested, not silently guessed.

Actual full-workspace check, all identified native test packages (not VM
substitution), lint, and explicit release builds of every executable root.
Blood 0.0.26 lint exits zero for advice-only and nonzero for warnings;
the existing reconciliation 80-byte Copy Entry advisory remains recorded,
not suppressed. Actual fresh qualification exposed Blood 0.0.26 service-wiring refusal
when building ingest as a standalone main in the full workspace (because
another package depends on it). Four executable roots are also dependencies:
ingest, staging, stage-transport, inspection. The manifest inventory now
requires precisely those roots to build within their exact transitive
dependency closures. It checks every dependency path names a known member
and refuses a changed root/closure mismatch rather than guessing. The
script creates temporary identical source copies and compares every file
before compiling each standalone root. No source modification, alternate
language or hidden substitute. Full workspace check/test still run.
Native test output must report every inventoried definition executed and
passed, none skipped/refused/failed. Report reduced builds honestly rather
than claiming each executable root builds in a full workspace.

The lane includes the existing frozen codec golden fixture, disposable
repo init and durable publication integration scripts, explicit installed
public CLI bundle and --help execution. It does not run the long synthetic
performance benchmarks or every external old-Go differential fixture.
Next incremental CI task: use an independently pinned old Go checkout
(b27e8fbd38d37e4f79c57dc45133321165f36f6e) for public CLI and guarded checkout
recovery fixtures, with exact helper sources; reconciliation's current
fixture specifically needs the patched isolated Go reference, not an
ordinary old Go CLI. Planner's independent Go oracle requires its own
explicit test helper. These suites remain separately locally qualified;
this first CI lane does not imply their remote pass. No production safety
claim, Windows or macOS native Blood qualification.

## Scope and required-check policy

Push and PR trigger on Blood tree changes, excluding Markdown-only docs
except testdata; workflow changes trigger too. Scripts, package manifests,
locks, fixture files, C/Go helper code and unknown files in Blood tree are
included. Markdown outside testdata is not currently executable input.
No concurrency cancellation, continue-on-error, fake summary, or cache
verdict replacement. Any invoked failing build/test/lint/setup stops red.
A manual run is available on a suitable ref once GitHub permits dispatch
(workflow_dispatch must exist on the default branch); do not run on a ref
without Blood workspace. Existing Go workflow remains unconditional.

GitHub path-filter skipped workflows may leave required checks pending,
and large diffs use a limited list of changed files. Therefore this
path-filtered experimental check should not be made required until a
separate always-run, full-diff applicability gate is implemented. For
large/ambiguous diffs touching Blood, manually run the exact relevant
branch/commit; skipped workflow is not a pass. See
[GitHub trigger/filters](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/trigger-a-workflow)
and [workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax).
If future branch rules require this gate, use full Git history/diff checked
locally with conservative run-on-unknown, explicitly distinguished not-
applicable outcome, and fail on relevant canceled/skipped/missing job.
Do not use the path-filtered check as a blanket success status.

## Local repeat

With previously installed verified Blood 0.0.26 and Clang 19:

    export BLOOD_TOOLCHAIN=local BLOOD_TOOLCHAIN_AUTO=0 BLOOD_CALLS=off
    export BLOOD_OFFLINE=1 BLOOD_NO_VERDICT_CACHE=1
    export BLOOD_CC="$(command -v clang-19)"
    python3 blood-port/ci/check-layout.py
    bash blood-port/ci/qualify-native.sh

Run in an isolated source checkout because release binaries are built
beside existing source paths required by existing bundle fixture scripts.
Local qualification now passed the **exact final qualification script** on
a fresh isolated copy of f1683f4 and a clean cache using the verified
Blood 0.0.26 compiler and local Debian Clang 19.1.7 (rather than GitHub's
Ubuntu patch build). The initial run demonstrated the non-root service
wiring failure at ingest; the generalized four-closure replacement was
then rerun from a new clean source/cache and exited 0. Actual evidence:
integrated check; 57 picked/executed/passed, 0 failed/skipped/refused;
expected lint advice; all 24 explicit native executable builds including
four byte-identical reduced closures; codec 164/164 scoped fixtures;
init 37/37 and durability 42/42 native fixture cases; public 11-helper
bundle install and --help. Cross-Go tests in these smoke scripts were
explicitly skipped (as planned), not counted. See qualification-local.txt
for portable evidence and original raw log SHA256. The subsequent
captured-status change was qualified separately by the integration owner
with full native check, all 57 tests and individual actual helper
qualification; it is not included in this exact f1683f4 full-script run.

The GitHub hosted runner itself has not yet executed this proposed workflow;
its actual download, apt installation and complete job still need remote
verification. The exact pinned official installer was verified separately
for source bytes, syntax and documented options, not reinstalled here.
No native benchmark timings or cross-platform qualification claimed.

The explicit experimental retention-compact and read-only retirement-inspect roots are included in the dynamic workspace/build/test inventory. Neither is installed in the default public helper bundle or invoked by existing add/commit/restore. Their external fault/Go/reference-oracle suites use explicitly disposable fixtures and are integrated qualification steps, not production retention/GC authorization.

Latest isolated integration with the two explicit experimental roots: 32 members, 28 executable roots, 27 test-containing packages, 70 actual definitions passed; full offline local qualification script and all declared release roots completed with no failures. The existing public bundle remains exactly eleven source-identical executables; experimental helper tests are separately executed on disposable repositories. This is a local qualification, not a hosted CI verdict.

The explicit experimental `integrity-codec` IV01 root is data-only and not
installed in the default public bundle. The native qualification script runs
its independent Python binary vector and full Patricia reconstruction oracle
(1,204 checks) against the newly built executable. No repository format,
authority, AOD mode or production integration is activated.

The Git export planner emits only a verified deterministic plan; no live Git write, import or publication. The authority-anchor is a cooperative fixture-only external-token prototype, not a production trust anchor. The IV01 executable uses the verified reduced dependency closure as it is now also a library dependency of IV02. RR01C is explicit retired archive duplicate-only compaction; no automatic cleanup or deletion of unique preimages. All are separate from the public launcher.
