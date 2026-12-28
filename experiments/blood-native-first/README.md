# Bounded native Blood vs original Go vs Git workflow experiment

**Qualified benchmark completed.** See REPORT.md for results. All repository input is generated from fixed synthetic seed in fresh disposable output directories. This is a multi-phase native Blood prototype with a small Python transport-frame adapter, not yet a one-executable VCS, and the full ordinary Go/Git CLIs are scope comparators, not a pure language speed comparison.

## Dataset and fairness

Default 1 MiB incompressible deterministic asset (seed 20261228), 64 generated source-like files, plus an identical preexisting and explicitly selected .pebbleignore config file in all three worktrees (prevents Pebble init's generated config from becoming an extra unstaged file in explicit-leaf mode). Initial selection therefore 66 exact regular-file paths. Four localized 4096-byte edits and one appended source line per revision (same offsets/byte transformation as prior 16 MiB harness, scaled to this smaller size), initial + four commits. On subsequent revisions all tools stage the same two modified paths.

Stock pinned Go source b27e8fbd38d37e4f79c57dc45133321165f36f6e and Blood use same original ROCK parameters 512/8192/window48; do not substitute the Go enlarged-chunk candidate. The 1 MiB fixture has conservative no-dedup upper bound below the 4096-record transport limit, actual read-only native transport preflight on an independent generated repository before timed trials, and per-stage exact batch/bundle counts and typed addresses checked after timings. No object prepublication, hand-installed marker, staged index or prepared commit outside timers for timed repositories. 2 MiB optional explicit input with actual preflight (never silently fall back on cap failure). This bounded experiment does not replace the existing larger 16 MiB preview.

Three fresh trials with fixed-seed randomized ordering of Blood/Go/Git each trial, startup included, no filesystem cache eviction or CPU pinning. Data generation and working edits are outside timer. All actual **native** add phases are in its measured total: external intent directory creation, native staging capability logic, file capture and bundle creation/durability, pack publication, guarded index. Native staged commit timing includes explicit identity/time arguments, fresh intent plan wire generation through native executable, Python typed-ID/hash + one-record PBBATCH framing and file write, native pack append (actual file/namespace barriers), guarded native prepared-index/ref CAS/neutral cleanup. Python file is synchronous publication input, not a claimed external durability boundary. Full commit timer includes all process startup/adapter overhead; subphase breakdown does not replace total. Go and Git use ordinary staged-only add/commit commands. Same author/email/message, UTC; deterministic explicit Blood timestamp, Go/Git real wall-clock, so commit IDs not compared across implementations.

Record final repository metadata size and Blood external add intent bundles / commit batch storage separately; neither repository nor recovery artifacts are silently claimed absent. No timing for restore, status, remote, ignore/discovery, merge or GC. Old Go status/fsck is untimed interoperability evidence for both Go/Blood repos. Blood reader validates its native history IDs and head graph. Historical old Go reader retrieves both modified files in every revision; Git does the same with its reader. Independently verify full noncommit canonical PB2 object addresses + wire digests from Go loose objects and Blood raw packed records and compare all pairs. The untouched 63 source-like inputs and configuration checked in each final working tree; all five asset/source historical hashes verified. Old reader pack path may be slow; keep it strictly outside all timer runs. Only if all checks pass does report set verified=true and produce qualified summaries. On failure raw timings preserved, error nonzero, no qualified speed claims.

## Run after integrated approval, not before

Use exact integrated verified binaries (paths below are default workspace layout, update if integration splits frontend/API packages). Record binary SHA256 automatically; hashes must be stable across timing and verification. Git and Go actual CLI versions/source must be verified by root outside this script. The root exclusively reserves shared host during the timed phase.

```sh
N=/path/to/benchmark-directory
B=/path/to/blood-port
G=/path/to/pinned/original/pebble
OUT="$N/runs/native-1m"
BLOOD_SHA="<exact integrated source commit supplied by root>"
ARGS=(--go "$G" --git "$(command -v git)" \
 --blood-init "$B/repo-foundation/pebble-repo" \
 --blood-add "$B/add-workflow/pebble-native-add" \
 --blood-transport "$B/stage-transport/pebble-stage-transport" \
 --blood-intent "$B/commit-intent/pebble-commitintent" \
 --blood-packappend "$B/pack-append/pebble-packappend" \
 --blood-commit "$B/commit-writer/pebble-commitwriter" \
 --blood-reader "$B/format/pv2-codec" --blood-source-commit "$BLOOD_SHA" --out "$OUT")
python3 "$N/benchmark_native.py" --describe
# ONLY once integrated source is qualified and exclusive timing approved:
python3 "$N/benchmark_native.py" --run --approved-timing --timing-only "${ARGS[@]}"
# The machine's exclusive timing window is now free. No timed operations below:
python3 "$N/benchmark_native.py" --verify-existing "${ARGS[@]}"
```

Alternatively omit --timing-only to run verification after all timings within one invocation; verification samples never enter medians. In either mode, qualification is mandatory before interpreting results. --describe writes nothing and invokes no native process.

Preparation and integrated qualification passed. All release trials and historical verification completed using disposable fixtures; no existing repository was changed.
