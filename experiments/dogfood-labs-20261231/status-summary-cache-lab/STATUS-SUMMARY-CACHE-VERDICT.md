# Explicit metadata-only STATUS plus external stat cache
2027-01-01 UTC. Source d5ccb5534cd04d2ba287e3cdef967950f01a0d05; recovered same-host exact qualified normal b27420b753086f0518b98dd413bdb03b65936d49. Explicit v2 read-only fast-status-summary-cache-lab requires --export-cache-v1 or --cache-v1, emits warning, combines staged child payload audit deferral and the existing external Linux stat hint cache. No normal status, ordinary cache, original summary, add/commit/recovery/fsck, main or default change. No migration/adoption. Trusts ordinary Linux file identity/timestamps; not equivalence under malicious filesystem metadata or unrelated staged payload corruption. Original summary (no cache) and normal cache tested independently. Export and 2.2-second quiescence excluded from timing.

50 actual healthy worktree workflows with 5 balanced rotations for each clean/mixed case on CPU2, exact porcelain entries (including staged and unstaged) and unchanged source/worktree; independent raw/native/optimized exact Go checks after each run. All 9 explicit policy groups passed twice, the second run also explicitly verifies that both combined cache and export reject v1. Normal and normal cached still reject staged child corruption; explicit summary and summary-cache defer it; full fsck rejects. Manifest/tree corruption, loose duplicate refused; preserved-mtime same-size edit detected via ctime; truncated cache falls back. Test-owned corrupted fixtures restored and independently verified. No full qualified 598 gate rerun for this opt-in lab.

| Workload | Normal ms | Normal cache ms | Summary ms | Summary cache ms | Stock Git ms | Combined/normal paired | Combined/summary paired |
|---|---:|---:|---:|---:|---:|---:|---:|
| 16 MiB clean | 27.878 | 11.462 | 30.193 | 14.778 | 2.818 | 0.4224 | 0.3955 |
| 16 MiB mixed | 180.979 | 191.918 | 30.696 | 13.392 | 3.341 | 0.0619 | 0.6425 |

Mixed status materially faster with combined opt-in policy; clean ordinary cache faster than combined by observed median. Git still faster. Not a general normal-path win. Explicit disposable Linux lab only; no default change. Before adoption require policy decision and full qualification.
