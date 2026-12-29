# Rejected bounded pack-scan experiments (2026-12-29)

Both candidates reduce read syscalls but **do not improve latency**. Do not apply these patches to core. Benchmark preview remains unchanged. The root cause is repeated data processing, not simply a small syscall buffer.

Base exact core commit `39ecbb22f6285234f92ca82ef73335130e987ebf`, Blood 0.0.26 / Clang 19, Linux Dot cloud. Build each from the same source with `blood build --release --offline pv2cli.main -o ../format/pv2-codec` in blood-port/format-cli. Whole candidate uses one bounded read for <=32 MiB, retains old scanner for larger packs. Window candidate replaces scanner with bounded 256 KiB streaming window, hashing each byte once and parsing headers (including split headers) from the hashed bytes. Both retain checksum, count, bounds, exact order, footer/name, descriptor stamp, logical record reread, index fallback and duplicates.

All 65 existing packed-reader cases on each exact release returned byte-identical case reports. Another 17 boundary/corruption cases returned identical results across all three binaries: record headers split at or around 256 KiB, missing index, 30/35 MiB valid and corrupt packs. Baseline/candidate actual graph and full native fsck outputs matched, all fixture metadata identical before and after. No actual user repo used.

## Actual read-only verification
16 MiB five-edit native large-policy disposable history from previously published 4-way fixture, 437 stored objects and all refs. Separate groups of 15 balanced randomized serial pairs for each command, warm cache, process wall clock only. Exact binary and fixture hash, CPU/RSS samples and every trial in results.json.

| Variant | Graph base/candidate | Paired candidate/base | Faster pairs | fsck base/candidate | Paired candidate/base | Faster pairs |
|---|---:|---:|---:|---:|---:|---:|
| Whole | 248 / 299 ms | 1.243 | 4/15 | 301 / 358 ms | 1.199 | 3/15 |
| Window | 265 / 269 ms | 1.054 | 5/15 | 307 / 335 ms | 1.031 | 5/15 |

Separate actual libc interposer diagnostic, not timed: full fsck pack preads 5,750 -> 3,074 whole / 3,222 window. Both read exactly 136,400,844 pack bytes (8x store) and had 1,547 pack opens. Thus neither changes the major underlying read amplification. Retain baseline, pursue semantic proof reuse inside a single anchored transaction scope, preserving every exact mutation checkpoint. No Git comparative claim, no end-to-end timing claim, no default/format change.
