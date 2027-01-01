# Recover the experimental Pebble dogfood workspace from GitHub
The current qualified starting point is branch blood-fast-dogfood-multibranch, exact commit b27420b753086f0518b98dd413bdb03b65936d49. No real repository conversion, default branch change or production guarantee. Start in a separate empty Linux workspace; keep your actual projects in Git. WSL is plausible but not tested. This guide records the component commands that successfully rebuilt after the Jan 1 cloud reset; source is recovered, output binary checksums can differ between hosts/build paths. Do not pool timings across hosts.

## 1. Get source and lab scripts
Clone the existing authorized GitHub repositories using your own Git credentials; never paste a token into a prompt or shell history.
```
git clone --branch blood-fast-dogfood-multibranch https://github.com/suttonwilliamd/pebble.git baseline
git -C baseline checkout --detach b27420b753086f0518b98dd413bdb03b65936d49
git clone --branch blood-fast-dogfood-labs https://github.com/suttonwilliamd/pebble.git labs
```
These are independent disposable checkouts. The current service-facing optional snapshot experiment and rejected variants have their own exact branches and raw reports; see DOGFOOD-START-20270101.md. Do not merge these blindly.

## 2. Rebuild the toolchain
On a compatible Debian 13 x86_64 Linux host with curl, bash, dpkg-deb, GNU coreutils, git, Python and system link tools, the adjacent bootstrap-debian-trixie.sh provides the exact official Blood 0.0.26 archive/installer hashes from repository CI plus the eight official Debian package URLs and hashes from the recovered host. The wrapper was actually rerun in a new empty local toolchain directory with only pinned verified downloads, then built all nine native helpers and passed the disposable smoke. All nine binary hashes matched the first recovered build byte-for-byte on this host. The wrapper is not a tested Ubuntu/Windows installer. It never uses sudo and refuses to overwrite existing toolchain directories. Official package mirrors remove old versions over time; refuse checksum differences rather than silently substitute versions.
```
bash labs/experiments/dogfood-labs-20261231/recovery/bootstrap-debian-trixie.sh "$PWD/toolchain"
source "$PWD/toolchain/environment.sh"
```
On Ubuntu 24.04 use the pinned CI instructions instead (blood-port .github workflow), not Debian 13 shared libraries. Dependencies and provider network/download allowances are prerequisites; no API or paid VPS access is required for native build tests.

## 3. Build and smoke
```
build_script="$PWD/labs/experiments/dogfood-labs-20261231/dogfood-start/build-qualified-dogfood-bundle.sh"
smoke_script="$PWD/labs/experiments/dogfood-labs-20261231/dogfood-start/dogfood-smoke-b27420b.sh"
bash "$build_script" "$PWD/baseline" "$PWD/new-bundle"
bash "$smoke_script" "$PWD/new-bundle"
```
The smoke makes its own disposable fixture. Baseline successfully rebuilt and passed after cloud reset; previous on-host SHA256 and current recovered SHA256 differ, so use fresh same-host paired controls. Full 598 real qualification was performed on the prior qualified source/build; a smoke rerun is not a new full certification. 
Independent untimed Go audit (optional for local benchmark reproduction) builds exact source with repository go.sum:
```
(cd baseline; go build -o ../go-audit ./cmd/pebble)
```
Original synthetic fixture and raw parser are in labs/experiments/ordinary-v2/2026-12-30-add-catalogue-cache; for large raw pack limits, see verify_raw_history_bootstrap.py in 2026-12-31-fast-dogfood-route. Use the benchmark harness associated with the exact experimental commit. Never claim an isolated microbenchmark, smoke, or a different corruption-detection policy constitutes a normal workload win.

## Standing limits
Native quickstart uses explicit selection and external mode-700 intent directories; only experimental Linux, no general merge/remotes, no migration, no automatic add-all. Keep full explicit audit available. Real user data is not a test fixture. Existing default semantics stay unchanged until approved and fully qualified.
