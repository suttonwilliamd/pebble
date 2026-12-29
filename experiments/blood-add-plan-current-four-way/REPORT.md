# Four-way workflow after add inspection consolidation

Three fresh histories per lane, identical deterministic 16 MiB asset + 64 source files and configuration, five revisions, serial randomized execution. All 12 histories, 3,960 historical file hashes, actual full fsck and restored bytes verified; all three opt-in Blood/Go trials match 432 noncommit records by canonical address/payload digest. No skipped trials. Go is a frozen reference; opt-in large-file policy is not default. No explicit recovery compaction enabled.

Blood source: `e6ac1cb29db748900298525b7f43c19961281cc0`; remote tree `2d5afb5250beddf4232b330337841e416380e9bb`; exact source tree `6a5a0470cf00bba0ae38eff8adbb844568c316e0`; opt-in tree `43e4b3d6041d43cea0ee62cb8ddf41424b649f19`. Go: `5e32fde099115f7ed3b3e0471e2812c6f0ead01b`. git version 2.56.1. Full provenance, exact executable digests, raw timings, scope and trial verification in compact lossless result.json; preflight.json is the separately qualified initial check.

| Operation (median seconds) | Git | Go reference | Blood default | Blood opt-in |
|---|---:|---:|---:|---:|
| init | 0.010330 | 0.053339 | 0.039737 | 0.031367 |
| initial_add_commit | 0.826439 | 3.285171 | 3.103140 | 2.502282 |
| repeat_add_commit | 0.821822 | 2.325908 | 9.150100 | 5.344977 |
| repeat_add | 0.713364 | 1.019273 | 5.164521 | 3.447548 |
| repeat_commit | 0.098354 | 1.152073 | 3.518557 | 1.908435 |
| status_dirty | 0.075266 | 0.188674 | 0.632122 | 0.389505 |
| status_clean | 0.010066 | 0.321929 | 0.915960 | 0.447344 |
| restore | 0.045041 | 5.113289 | 3.029134 | 3.255715 |
| fsck | 0.411776 | 1.161401 | 0.442128 | 0.303832 |

| Retained metadata after restore (bytes) | Git | Go reference | Blood default | Blood opt-in |
|---|---:|---:|---:|---:|
| Repository + external intents | 83966919 | 17446375 | 137214053 | 135125447 |

Verification and recovery contracts differ. Storage counts all retained recovery payloads; explicit cleanup is not used here, and untimed Git GC is reported separately. No cross-run causal inference: the isolated matched add-inspection experiment independently measured 9.57% lower median latency (7.36 to 6.66s, six of seven independent pairs faster; three initial pairs faster), 20 exact histories verified. This fresh benchmark measures the complete current source, not a direct pre/post comparison. Git wins most workflow latency metrics; report wins and losses without conflating specialized managed asset experiments with regular CLI results.

Reproduce using scripts and exact policy source hashes included. Use the pinned executable/bundle requirements in the report; do not run on a real repository. Independent Python verifier is scoped to this fixture, not a general fsck implementation.
