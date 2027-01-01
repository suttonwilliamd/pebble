# Header scratch actual diagnostics: exact event counts unchanged
Eight actual untimed workflows: nested single and all edit, baseline and isolated candidate, separate libc metadata and pack wrappers. All exact graph/stage/history/recovery witnesses pass. Counts below for both lanes are exactly identical.

| Selection/helper | Opens | Pread | Read bytes | Fsync | Write bytes | Fstatat |
|---|---:|---:|---:|---:|---:|---:|
| Single ADD |1226|11647|6231337|29|154891|1540|
| Single COMMIT |1274|9515|4468171|37|1692|1503|
| All ADD |53880|35869|100311344|29|11458130|22096|
| All COMMIT |6574|27659|34972946|37|1692|5783|

Instrumentation counts actual wrapped libc calls, not all syscalls or physical I/O. The change reduces potential temporary allocations, not exact physical read obligations. Uninstrumented paired times mixed, nested first ADD +20.9% and flat all COMMIT +38.4% paired, not a useful broad optimization. Preserve source and evidence separately, no promotion.
