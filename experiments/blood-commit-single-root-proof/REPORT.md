# Strict single-prospective-root commit proof reuse

Basis: exact previous source tree `ccf4bb9cac31354995b2af33bdc0d423d644d37c`, current opt-in large-chunk add helper unchanged in both timing bundles. Candidate source tree `5f2ad0441cdadb26d8d32be5a46e8c0eeca71cd2`; only `blood-port/commit-workflow/main.blood` changed. Candidate release binary SHA256 `95d74620d8f2399dd4f74bf9c1faf1a19dfdeae14ed139363b3a67b13d238bb3`.

For the singular prospective branch whose canonical name and target equal the planned commit, the original individual proof and prospective refs proof have exactly the same `verify_roots` vector/limits; no tag binding applies. Perform the anchored prospective semantic proof once, before closure pins, and retain both original complete exact physical byte equality checkpoints. All other shapes (including extra branches/tags) keep both original semantic proofs. All mutation/recovery checkpoints, directory/lock/metadata/ref pins, physical duplicate validation, exact full pack/index/catalog readback, syncs and publication behavior remain unchanged. Already-complete replay unchanged. No across-command cache, no timestamp-only trust or default storage policy change. The same cooperating writer contract applies; no claim of hostile transient mutation detection.

## Qualified comparisons, same staged sixth-revision 16 MiB synthetic history

Separate independent fresh groups. Randomized serial paired actual full public commit time includes external intent creation, all checkpoints and durability. Fresh clone preparation and verification outside time. No Go or Git timing; not an end-to-end workflow comparison. All exact same commit ID and 32 file / 6 directory acknowledgement sync counts; 396 independent historical file hashes/trial, exact full repo metadata parity and full optimized frozen Go fsck SHA `8dad2c503dbc031c2a559fccf2ece840b376b8f8dba0570d23febf4b5c6ad899`. Initial old Go SHA `68f97817f40fd2c12359a6a8fbbcdaba6033720780a2ab382e8eb8fc71530f31` full fsck timed out at 180 seconds (not a pass); verified exact raw histories and latest frozen Go separately, without retiming. Confirmation also ran actual native full fsck on all 14 histories.

| Group | Baseline median | Candidate median | Median reduction | Faster matched pairs |
|---|---:|---:|---:|---:|
| Initial, 3 + 3 | 4.964001 s | 4.544437 s | 8.45% | 2/3 |
| Confirmation, 7 + 7 | 5.040602 s | 4.619165 s | 8.36% | 5/7 |

Confirmation median paired ratio 0.94124 (5.88% pairwise median decrease); CPU user median 3.876541 → 3.475123 s (10.36% decrease), median pairwise CPU ratio 0.94590. Ranges overlap; one initial and two confirmation pairs are slower, and host variation is real. Report modest reproducible directional improvement, not a statistical proof or a win over Git. RSS second group is confounded by Python fork-parent high-water scaling, not a standalone application memory claim. All 20 histories passed, 7,920 historical hash checks.

Separate actual libc interposition diagnostic on same staged template: pack read bytes 2,296,979,162 → 2,160,978,872 (5.92% less); pack preads 80,878 → 76,029 (6.00% fewer); pack opens 22,933 → 21,182 (7.64% fewer); pack fsyncs unchanged at 23, directory fsyncs unchanged at 10. Both diagnosed histories passed identical raw history, metadata and frozen Go fsck. Wrapped events are diagnostics, not block-device reads or timing. Actual retained proof is unchanged. The mechanism directly removes repeated semantic traversal while preserving every complete raw checkpoint.

Additional 28/28 focused actual regression and adversarial checks (normal/valid duplicates/multi-ref fallback, corruption, lock/namespace/identity rebind, actual mid-proof races, large store), 44/44 native public CLI checks. No live repository accessed. Reproduction uses exact current release bundles, local fixture/harness from prior restore-current-four-way report; scripts documented by `--help`, old compatibility helper is never a runtime dependency. All fixtures disposable.

Combined full native CI: all 85 definitions actually executed/passed, 37 workspace members, 33 release roots, all 32 other executable hashes byte-identical. Integrated commit helper hash exactly matches the tested release. Codec 164/164, IV01 1,204/1,204, init 37, durability 42.
