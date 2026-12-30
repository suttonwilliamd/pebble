# Historical-route isolation control (experimental, not adopted)

Baseline source: exact 344b5a8935a60900b82a7240d87e7c9b95ea8724 archive. Pinned Blood 0.0.26 / Clang 19.1.7. The public CLI gets one additional route predicate: nested restore with an exact canonical typed commit ID (valid lowercase hexadecimal digest, no symbolic or suffix syntax) executes the separately-qualified historical helper. Other arguments, including literal HEAD and all recovery, follow original code. This historical helper still internally admits only exact current-closure/neutral-index/single-ref/packed shape and falls back to independent strict proof otherwise. No active branch, production routing or repository changed.

The original pebble-nestedrestore remains exactly the same executable (SHA256 cc9bdec73f64143f40e82029fec0489f2fd6df810258104798db8ec530163ca6). Historical helper is byte-identical to the previously qualified candidate (SHA256 aee6c54a9893a460bab8187043ff84250f781642878c9c219f22b245cd0b87cd). Only public dispatcher bytes changed, and historical helper was added. This is a separate-executable control, not a proposal to ship an extra helper automatically.

## Correctness

- Complete source type-check and 3/3 route-native definitions pass.
- 37 targeted historical/HEAD/fallback/hostile-capture and actual process-kill/recovery checks pass. At named pauses, procfs actual process executable established literal HEAD and HEAD~1 ran original worker, exact historical ran separate helper, and baseline worker runs recovery from historical-helper-authored journals. Actual helper-created historical v4 journal recovered after SIGKILL at journal-published, retain-renamed, install-renamed and head-published through baseline native worker (direct old wrapper for one checkpoint, new wrapper routes to exact same baseline worker for others). Archived dirty byte exactness and verified Go fsck after recovery were checked. Original nested worker executable is identical; no mechanical HEAD proof change.
- All 44 uninstrumented matched operations and 8 separate diagnostic operations passed exact selected binary, unrelated dirty tracked/ignored/untracked files, metadata, two retained dirty preimages, and no active journal checks.

## Historical exact restore comparisons

| Workload | Wall base→route median | Child CPU base→route median | Diagnostic pack read bytes | fsync |
|---|---:|---:|---|---|
| 16 MiB, 5 revisions | 2.143623→.479433 s (4.47×) | 2.114504→.453473 s | 1,056,989,674→349,976,612 | 20→20 |
| 1 MiB, 20 revisions | .391969→.080731 s (4.86×) | .376622→.064569 s | 169,758,365→34,062,348 | 20→20 |

Both cohorts 3/3 paired wall and CPU wins, alternating order. Instrumentation is separate from actual timings. No equivalence of Pebble and Git recovery/durability claims. Candidate remains experimental.

## Mechanically identical HEAD control

Eight balanced alternating pairs each fixture. Original worker is byte-identical, and actual exec has been observed. Any measured variability is not a proof-algorithm gain.

| Workload | Wall base→route median | CPU base→route median | Paired median wall ratio | Paired median CPU ratio | Candidate faster pairs wall/CPU |
|---|---:|---:|---:|---:|---:|
| 16 MiB | .681662→.520213 s | .634191→.487787 s | .88336 | .87387 | 4/8, 5/8 |
| 1 MiB / 20 rev | .076591→.073111 s | .060750→.0580965 s | .99269 | .99734 | 4/8, 4/8 |

Diagnostic HEAD pack bytes identical (349,972,867 B and 34,058,498 B) and 20 fsyncs each. Large HEAD median differences with precisely identical actual worker demonstrate measurement noise, not a gain. Small HEAD controls show no measurable extra route cost.

## Isolated dispatch and packaging

36 balanced three-way cyclic controls on a missing synthetic repository guarantee no writes and identical failure code/stdout/stderr. Median direct worker/old dispatcher/new dispatcher startup + failed open wall: 1.316/2.218/2.063 ms; child CPU 1.024/1.957/1.819 ms. The wrapper adds roughly 0.75–0.90 ms to this deliberately minimal failing call; no damaging extra route cost is measurable, but this is not real successful restore latency.

Old bundle logical size 8,603,960 bytes; new 9,671,376 bytes, +1,067,416 bytes (~12.4%, extra helper 1,063,320 bytes, launcher +4,096). Maintainability and packaging costs are explicit. No shipping architecture or adoption verdict.

Evidence reports: route-paired16/report.json, route-paired1long/report.json, dispatch-control/report.json, targeted-route.json, check.log, route-test.log, build.log. Source-only route patch plus original frozen historical-helper patch from sibling ../historical-candidate/source.patch. All timings isolated from other agent builds and browser render. No forced cold cache or CPU pinning.
