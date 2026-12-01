# Pebble compared with Git and Git LFS

`pebble-bench` measures how much repository storage Pebble, Git and Git LFS
use, and how long each commit takes, for the same binary files and the same
history of edits. It is scriptable and deterministic: the datasets are
generated from fixed seeds, every run starts from empty disposable
repositories, and each report records the operating system, CPU count, Go,
Git and Git LFS versions.

    go run ./cmd/pebble-bench                              # small, medium and large; Pebble, Git and Git LFS
    go run ./cmd/pebble-bench -dataset medium -tools pebble,lfs -json results.json

Git and Git LFS are run as external tools (they are what is being compared
with); Pebble is measured through its own engine and never runs Git.

## Datasets

Each dataset is a first revision of high-entropy binaries followed by
revisions that each insert a short line of bytes a third of the way into one
existing binary, and every second revision also adds a new binary. Insertions
shift every later byte, so the newer version shares almost all of its content
with the older one but at different offsets: the case where storing whole
copies costs the most.

| Dataset | Files | Revisions |
|---|---|---|
| small | 20 binaries of 64 KiB | 5 |
| medium | 4 binaries of 4 MiB | 5 |
| large | 2 binaries of 16 MiB | 4 |

## What is measured

- **Repository storage**: the size of all files in the tool's metadata
  directory after the last revision — `.pebble` for Pebble, `.git` for Git, and
  `.git` including `.git/lfs/objects` for Git LFS. The working tree is not
  counted.
- **Git after `gc --aggressive`**: Git's size after packing with delta
  compression, the form a Git repository usually reaches over time.
- **Commit time**: wall-clock time to stage and commit one revision (median
  over the revisions). It includes each tool's durability work and is affected
  by other activity on the machine.

## Not measured yet: clone, push, pull and resumable transfer

Pebble's current repositories (format 2) have no network synchronization: there
is nothing to clone, push or pull, so no honest transfer comparison exists.
Native synchronization is milestone 2 of the
[hosting roadmap](native-hosting-roadmap.md); transfer and resume benchmarks
belong with it. (The older v1 format had experimental push and fetch; it is
not what users run today and is not benchmarked here.)

## Results

Recorded with `go run ./cmd/pebble-bench` on Windows 11 (x64, 24 CPUs, fixed
NTFS disk), Go 1.21.13, git version 2.55.0.windows.5 and git-lfs/3.7.1. One
run per dataset; Windows Defender and other background activity were not
controlled, so treat times as orders of magnitude. Storage sizes do not depend
on timing.

| Dataset | Tool | Repository storage | Git after `gc --aggressive` | Commit time per revision (median) |
|---|---|---:|---:|---:|
| small | pebble | 1.33 MiB | — | 9.954s |
| small | git | 1.57 MiB | 1.32 MiB | 244ms |
| small | git-lfs | 1.57 MiB | — | 3.181s |
| medium | pebble | 18.41 MiB | — | 2m13.456s |
| medium | git | 34.04 MiB | 18.04 MiB | 545ms |
| medium | git-lfs | 34.03 MiB | — | 3.504s |
| large | pebble | 36.61 MiB | — | 5m34.988s |
| large | git | 84.05 MiB | 36.04 MiB | 1.226s |
| large | git-lfs | 84.03 MiB | — | 3.388s |

File content across all revisions: small 6.31 MiB (1.28 MiB in the last
revision), medium 84.00 MiB (18.00 MiB), large 136.00 MiB (36.00 MiB).

### What this shows

- **Pebble stores edited binaries in about half the space of Git LFS.** Git
  LFS keeps every version of a tracked file whole, so each small insertion
  costs a full copy: 84 MiB for `large`. Pebble's content-defined chunks
  survive the shifted offsets, so it stores little more than the unique
  content: 36.6 MiB, 2.3× smaller (1.8× for `medium`). Git without packing
  behaves like LFS here.
- **Packed Git matches Pebble.** After `git gc --aggressive`, Git's delta
  compression reaches about the same size (36.0 MiB against Pebble's 36.6 MiB).
  Pebble's advantage over Git is that it needs no repacking to get there; it
  does not store less than a fully packed Git repository.
- **Pebble's commits are far slower.** Committing a revision of the `large`
  dataset takes minutes in Pebble and about a second in Git (a few seconds with
  LFS). See [measurements.md](measurements.md) for where Pebble's time goes.
