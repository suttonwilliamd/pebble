# Instrumented sixth revision: native repeat cost

Source f1683f448a642800d12c340a6eb839ec503ac3a8; actual unchanged release bundle from the paired 16 MiB experiment. One disposable copy of verified five-revision history, same fixture's sixth 4 KiB edit and source-line append; no changes to original fixture. Existing dynamic libc interposer counts actual calls preserving return/errno; hidden/direct syscalls may not be counted. Instrumented wall numbers are diagnostic only, not public release benchmark timings. Complete independently verified six-revision raw closure: 4,304 typed records, 396 historical file hash checks. No source edits.

| Diagnostic counter | Add | Commit |
|---|---:|---:|
| Instrumented wall s | 6.829 | 10.366 |
| User CPU s | 4.684 | 6.903 |
| System CPU s | 2.038 | 3.350 |
| Pack byte reads | 2,964,896,659 | 4,338,548,003 |
| Pack pread calls | 1,407,117 | 2,077,158 |
| Pack opens | 501,378 | 814,588 |
| Pack fstat | 1,002,725 | 1,629,153 |
| Failed absent loose opens | 500,774 | 813,888 |
| Fsync total calls | 96 | 73 |
| Fsync wrapper time s | .053340 | .049455 |

Combined ~7.30 GB reads and 1.316 million opens for a physical packed history of approximately 17.5 MB. Repeated canonical graph and pack scans, per-object pathname lookups and full historical manifest rehashing dominate; the approximately 103 ms total fsync wrapper time does not. This is not an attribution of all CPU costs to filesystem calls; repeated decoding, hashing, allocations and graph traversals also contribute. See raw per-call evidence.

Source inspection: `commit-workflow/main.blood` all_pins calls strict catalog (pv2.list_refs), which initiates a new physical pack scan and full historical graph proof each metadata phase. `staging.inspect` reads HEAD and independently verifies index tree/base/Next, and scans again to fetch record edges; commit and add call inspect multiple times. Stage writer deliberately recaptures selected worktree twice, with strict meta/pack/graph checks. These are required boundaries; don't silently remove them. Narrow candidates:

1. Apply already explored buffered physical pack scan and contiguous record read (exact canonical framing, whole-pack digests, per-object read, header, stamp and SHA checks unchanged) to current source and rerun full fault/recovery gates.
2. Introduce operation-local verified-store session strictly scoped within a single existing checkpoint. Open anchored directory descriptors, full physical checksum and collision/namespace proof at start and end; use one verified graph traversal over union of requested typed roots (HEAD + index tree/base/Next) and same per-object typed header/address/length checks. Fresh checkpoint still independent. Read ref metadata exactly, verify tag-name binding; preserve every guard, CAS, recheck, barrier and complete worktree capture. No persistent proof, no stamp-only substitution across mutation boundaries.
3. Consider explicit raw-only fast path on proven empty loose namespace: still recheck exact queried absence and raw namespace before/after; retain duplicate-corruption detection for general mixed stores. Evaluate separately with adversarial races, not merely normal parity.

Reproduce only with disposable fixture from qualified benchmark and exclusive timing. Interposer source and binary hash identified in preserved report. Example:

```sh
python profile_repeat.py --benchmark /path/to/qualified-benchmark \
 --out ./fresh-diagnostic --interposer /path/to/io_profile.so --approved-window
```

This report and its harness do not implement or claim speed improvements.
