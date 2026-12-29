# Pebble Blood PCS01B: real guarded packed observations

Experimental data and qualification for exact PCS01B read-only source integration on native baseline acde3b8c (RET02 + UX02 + PCS01A). Exact default Blood source tree fa836363aac7d4136775758d0296308c341df265; exact explicit large-chunk tree 5d6606fafcc22c46567d6d96d1440014cfa3b719. Each 153 Blood files / 318 source-doc-CI files. Exact combined delta SHA256 3eaf3902d90e20d6c9e3858848cd360251e708380544cdc3e2b6df467c8b6a94; only six paths changed. Full preimage/postimage SHA256 and Git blob SHA1s in result.json. No UX02 routing, prior PCS01A frontier, normal ADD/commit, strict fsck or Go code changes.

## What is actually implemented

The standalone integrity-codec can now inspect an actual, bounded, raw packed v2 repository under existing exclusive worktree then writer guards. It captures exact raw packs, indexes, complete catalog, marker/HEAD/index/ref bytes and physical identity; pays existing strict full graph fsck under those guards; rechecks actual bytes, identities and namespace; releases guards with checked result. It computes physical IV01 Segment/Range witnesses and inventory roots for all six object kinds from captured immutable bytes only. Its separately projected semantic object map covers chunks and chunk pages, including actual ordered repeated edges and lengths. The raw pack SHA including footer and body filename digest remain distinct.

The output PBPO is a historical read-only observation with checksum, not an authoritative persistent epoch, writer permission, or guarantee of current live state. The native command does **not** accept a previous root or perform a native append verification. The independent test harness compares successive actual native operations, revalidating retained old physical packs and independently rebuilding their exact prior map roots. This is a bridge toward protected proof-carrying snapshots, not a production trusted cache. There is no marker activation, legacy-reader refusal, GC or default policy change. Existing v2 readers/writers and strict full fsck stay independent. No performance timing/speed claim: full strict history and physical checks are still paid each observation. Native bounds are deliberately narrow: raw packed-only, complete derived index/catalog, <=64MiB pack+index+ref bytes, <=64 packs and 4096 objects; loose, duplicate, compressed, pin, journal, temporary, unsupported namespace and ambiguous recovery states fail closed.

## Actual native qualification

Fresh Blood 0.0.26 native CI succeeded: 94/94 definitions, 33 fresh release roots, codec164, IV01 oracle1204, init37, durability42; lint advice only. Fresh opt-in large ADD compilation and16/16 native definitions pass. Exactly one executable changed versus acde baseline: standalone integrity-codec from 20c2501dd3e81f0d337d7fffe95b00c4d91b663741476947c9de9d91a13b6ebb to 5e8432491ec3ee882b698f311a4b75a5a152194b8d77334d54678096537f09b7; byte-identical to independently qualified PCS01B component. All other32 release outputs and both 11-helper public bundles byte-identical to previously qualified corresponding policy.

- Actual default and explicit large packed observation tests: 24 groups each. Native init/add/commit, edit/add, later work B while commit stores intended staged A, actual append-only pack transitions, exact previous-root rederivation from physically retained old bytes, native and frozen Go strict fsck, actual prepared commit refusal and explicit existing native recovery followed by new capture. The default observed initial250→254 staged→255 committed objects; a commit-only pack increases physical segment inventory while chunk/page projected root stays unchanged. Raw per-record offset, whole digest, exact PBINDX and PBCATL, range membership and root/receipt bytes matched independent full Patricia reconstruction.
- 15 extra actual cases: same-byte pack/index/catalog/HEAD/format/ref/guard/root identity races after strict checks; namespace addition and pack rebound after repin; linked/symlink/alias/orphan-index refusals; historical boundary proved by performing actual independent native ADD+commit after checked observer guard release—observer returns byte-identical OLD observation, later capture sees new state. No source modifications on observation. Original five injected failure and SIGKILL cuts in each policy leave no valid partial result, primary recovery unchanged.
- PCS01A conditional singleton frontier regression 1009 positive,27 negative, including 1000 random, exact full recomputations and max chunk boundaries; eight additional actual page/count/refusal boundaries, four separate strict v2 graph correspondence checks. Off-path disk corruption is detected by independent strict graph, not claimed by conditional prior-root proof.
- All 20 inherited primary native/Go regression suites, root/catalog/journal and strict cache/image fallbacks; untimed actual 1MiB default/large/Go two-revision preflight and396 historical file hashes; exact storage opt-ins seal47/compact50/ADD19+9/RR34/38/43/48 and same-repo opt-in coexistence; both RET02 associated race sets (22+4 each policy), diff/log78, reconciliation12+83+4, restore preview36 exact read/refusal parity. Authorized external export positive path was blocked identically by executor ancestor marker; not bypassed, no positive acceptance claim.
- UX02 unchanged actual public helper bundle, reverified test-local fixture source pin: 21 unit, broad canonical raw135 entries / pages64/64/7, UTF8 and exact4096-byte path, ordered parents, malformed/corrupt packed refusal; 200 actual native/HTTP/local Chromium browser checks at 1440 and390 with zero console errors/non-loopback requests/overflow. No public service or real-repository access.

Two test setup mistakes (a missing copied downstream script and missing prior Studio fixture JSON) were corrected by restoring exact earlier qualified harness/fixture, not modifying native source or weakening checks. All source/doc/CI/release/bundle manifests reverified after all tests. No actual user repository, master, production server, deployment or benchmark touched.

## Reproducibility and evidence

This directory contains result.json (source identities, exact file/blob hashes, counts, original and archive evidence hashes), deterministic evidence.tar.gz, and SHA256SUMS. Archive contains original path-free synthetic receipts, exact source/release/bundle manifests, original source-only delta, selected supporting evidence and portable supplementary test skeletons. Environment-private executor paths in legacy diagnostic reports, where present, are redacted and their original digests attested separately. No executable or actual fixture working repository archived. The source-only supplementary harnesses use environment-selected workspace/Go paths rather than original absolute executor paths; test behavior unchanged.

Run only from an isolated disposable checkout; do not point fixtures at any actual project.

    sha256sum -c SHA256SUMS
    mkdir -p evidence-extracted
    tar -xzf evidence.tar.gz -C evidence-extracted
    (cd evidence-extracted && sha256sum -c CONTENTS.sha256)

In a fresh native Blood toolchain checkout with explicitly pinned frozen Go and required supported fixture utilities, full native qualification:

    cd "$PCS_WORKSPACE/blood-port"
    export BLOOD_NO_VERDICT_CACHE=1
    export RUNNER_TEMP="$PCS_WORKSPACE/runner" TMPDIR="$PCS_WORKSPACE/runner"
    mkdir -p "$RUNNER_TEMP"
    bash ci/qualify-native.sh
    sh public-cli/install-bundle.sh "$PCS_WORKSPACE/bundle"

Before any actual test, compare fresh executables against recorded release and bundle manifests and source against source/doc/CI manifests (large overlay is separately exact; never relabel default as large). The actual read-only packed fixture and conditional proof harnesses are repository source:

    python3 integrity-codec/check_packed_observation.py --helper integrity-codec/pebble-integrity-codec --bundle "$PCS_WORKSPACE/bundle" --go "$PCS_FROZEN_GO" --report "$PCS_WORKSPACE/packed-report.json"
    python3 integrity-codec/check_frontier.py --blood integrity-codec/pebble-integrity-codec --cases 1000 --include-boundary --report "$PCS_WORKSPACE/frontier-report.json"
    python3 integrity-codec/check_oracle.py --blood integrity-codec/pebble-integrity-codec --out "$PCS_WORKSPACE/iv01-oracle"

Supplementary extracted test-harness scripts expect PCS_WORKSPACE and, for the extra capture, PCS_FROZEN_GO; create a private pcs-evidence output directory first. They use only synthetic fixtures and the just-built exact candidate. For strict correspondence build the actual format codec and record the exact 33-release manifest at qualification/default-all-release-sha256sums.txt. Existing public/checkout/storage/regression tools and UX02 fixture-only tests are unchanged; use their documented pinned bundle and synthetic fixture workflow. No full performance benchmark performed; all durations in any inherited diagnostic receipt are correctness-run artifacts, not a speed claim.
