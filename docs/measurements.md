# Measuring snapshot and checkout cost

`pebble-measure` records how long local snapshots (add + commit) and checkouts
take, and how much I/O they do, on repeatable workloads. It exists so that a
change to Pebble's storage or write order can be measured before and after,
and so that such a change can never trade correctness for speed unnoticed:
every run proves that the checked-out paths, bytes and tracked metadata are
exact. It compares Pebble with itself; for Pebble against Git and Git LFS see
[benchmarks.md](benchmarks.md).

## Run it

    go run ./cmd/pebble-measure                     # all workloads, 3 runs each
    go run ./cmd/pebble-measure -workload mixed -runs 5 -json before.json -label "before change"

Each run builds a fresh disposable repository (in the system temporary
directory, or `-dir`), deletes it afterwards, and measures five phases:

| Phase | What it does |
|---|---|
| `snapshot-first` | initialize, stage and commit the older revision |
| `snapshot-second` | edit the working tree to the newer revision, stage and commit |
| `checkout-older` | check out the branch at the older revision |
| `checkout-newer` | check out `main` again |
| `fsck` | verify every stored object and reference |

After each snapshot and each checkout the run **verifies exactness**: the
working tree has exactly the expected paths with exactly the expected bytes,
and HEAD's tracked entries are exactly those paths as regular files. Any
difference fails the run with the paths named; `TestVerifyRejectsAnyInexactCheckout`
proves the check catches changed bytes, missing files, extra files and wrong
tracked metadata.

## Workloads

All content is generated deterministically from fixed seeds (no randomness,
no clock), so the same workload is byte-identical on every run and machine.

| Workload | Older revision → newer revision |
|---|---|
| `mixed` | text, Unicode paths, identical copies, zero runs, PNG/JPEG/gzip/zip assets and 1 MiB binaries → a binary edited, a binary with an insertion, text appended, a file deleted, a file added |
| `many-small` | 200 text files of 1–4 KiB in 20 directories → 10% edited, 5% deleted, 10 added |
| `large-binary` | one 8 MiB high-entropy file → 44 bytes inserted at 3 MiB |
| `tiny` | three small files (for self-tests) |

## What the I/O numbers mean

They are the I/O of the measuring process during the phase, read from the
operating system:

- **Windows**: `GetProcessIoCounters` — all read and write transfers the
  process issued, including those served from or absorbed by the file cache.
- **Linux**: `/proc/self/io` — `read_bytes`/`write_bytes` (bytes that reached
  or came from the storage layer) and the read/write system-call counts.
- **macOS and others**: `getrusage` block input/output operations; no byte
  counts, and writes still held in the file cache are not counted, so small
  phases can show zero.

So compare numbers from the same platform only. Elapsed time is wall-clock and
includes `fsync`; other activity on the machine (antivirus, indexing, other
processes) affects it, which is why each workload runs several times and the
table reports the median with the minimum and maximum.

## Baseline

Recorded with `pebble-measure -runs 1` per workload on Windows 11 (x64, 24
CPUs, fixed NTFS disk), Go 1.21.13, at commit bbc4b40 plus this harness. One
run per workload, so the minimum, median and maximum coincide; Windows
Defender and other background activity were not controlled. Every snapshot and
checkout below was verified exact.

| Workload | Phase | Elapsed median (min–max) | Read | Written | Read ops | Write ops |
|---|---|---|---:|---:|---:|---:|
| mixed | snapshot-first | 21.29s (21.29s–21.29s) | 37.7 MiB | 5.2 MiB | 25284 | 2470 |
| mixed | snapshot-second | 23.6s (23.6s–23.6s) | 66.3 MiB | 5.2 MiB | 45652 | 2471 |
| mixed | checkout-older | 46.33s (46.33s–46.33s) | 406.8 MiB | 2.1 MiB | 167954 | 296 |
| mixed | checkout-newer | 41.35s (41.35s–41.35s) | 404.6 MiB | 2.1 MiB | 166207 | 295 |
| mixed | fsck | 6.66s (6.66s–6.66s) | 51.0 MiB | 0 B | 37318 | 0 |
| large-binary | snapshot-first | 47s (47s–47s) | 88.8 MiB | 8.1 MiB | 65200 | 4074 |
| large-binary | snapshot-second | 51.73s (51.73s–51.73s) | 201.7 MiB | 8.1 MiB | 150448 | 4071 |
| large-binary | checkout-older | 1m30.59s (1m30.59s–1m30.59s) | 981.0 MiB | 16.0 MiB | 463066 | 2157 |
| large-binary | checkout-newer | 1m30.44s (1m30.44s–1m30.44s) | 964.9 MiB | 16.0 MiB | 450865 | 2156 |
| large-binary | fsck | 34.26s (34.26s–34.26s) | 205.9 MiB | 0 B | 159355 | 0 |
| many-small | snapshot-first | 15.42s (15.42s–15.42s) | 5.4 MiB | 530.1 KiB | 15927 | 1250 |
| many-small | snapshot-second | 19.27s (19.27s–19.27s) | 11.1 MiB | 525.8 KiB | 31309 | 1251 |
| many-small | checkout-older | 11m21.52s (11m21.52s–11m21.52s) | 350.8 MiB | 272.0 KiB | 784042 | 95 |
| many-small | checkout-newer | 10m50.66s (10m50.66s–10m50.66s) | 351.1 MiB | 271.9 KiB | 783272 | 97 |
| many-small | fsck | 4.93s (4.93s–4.93s) | 10.2 MiB | 0 B | 27874 | 0 |

### What this shows

These are measurements, not optimizations; nothing in this change makes
Pebble faster.

- **Checkout dominates, and it is per-file.** Checking out 200 small files
  (about 500 KiB, of which only about 30 files change) takes about 11 minutes,
  roughly 3 seconds per file, against 15–19 seconds to snapshot the same
  files. An earlier attempt with 1,000 files had staged only about a third of
  its first checkout after 37 minutes, which is why `many-small` uses 200.
- **Checkout reads far more than it writes.** For `mixed` (about 6 MiB of
  files) a checkout reads about 405 MiB in about 167,000 read operations; for
  `large-binary` (8 MiB) about 970 MiB; for `many-small` about 350 MiB in about
  780,000 read operations. That is 70× to 700× the data actually checked out,
  so the time goes into repeated reading and verification rather than writing.
- **Snapshots are bounded by ingestion.** Writes match the data size (about
  5 MiB for `mixed`, 8 MiB for `large-binary`), and the second snapshot reads
  more than the first because it re-verifies the earlier history.

To evaluate an optimization, run the same workloads before and after with
`-json`, compare the medians, and rely on the built-in exactness checks: a
change that restores different paths, bytes or tracked metadata fails the run.
