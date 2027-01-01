# Fresh bulk-only header read-ahead: measured verdict
2027-01-01 UTC. Source 64eb5c25ab8b5e85afba976285b0fa24a99c4a03, guarded control 7fc40d5 and stock Git 2.56.1. Same fixed actual 569-file corpus at 77068da, 4,426,190 bytes; CPU2, six balanced matched triples per cohort, 108 real workflows, all passed exact staged/history/physical witnesses and independent checks. 38 hostile/recovery policy gates plus eight separately instrumented diagnostics passed. Candidate replaces only native ADD helper; hold, not promoted.

| Layout / selection | Op | Git median ms | Guarded median ms | Candidate median ms | Paired wall ratio | CPU ratio | Wins |
|---|---|---:|---:|---:|---:|---:|---:|
| flat / all | add | 156.6 | 496.8 | 457.3 | 0.901 | 0.902 | 4/6 |
| flat / all | commit | 34.4 | 139.3 | 119.4 | 0.844 | 0.860 | 5/6 |
| flat / all | total | 202.7 | 656.6 | 577.2 | 0.854 | 0.857 | 4/6 |
| nested / all | add | 199.1 | 699.0 | 712.8 | 0.993 | 1.013 | 3/6 |
| nested / all | commit | 41.0 | 143.2 | 123.6 | 0.812 | 0.823 | 4/6 |
| nested / all | total | 242.2 | 899.3 | 865.8 | 1.071 | 1.074 | 2/6 |
| flat / first | add | 181.6 | 480.5 | 532.4 | 1.306 | 1.300 | 1/6 |
| flat / first | commit | 9.1 | 101.9 | 111.3 | 1.181 | 1.160 | 1/6 |
| flat / first | total | 193.5 | 580.6 | 693.7 | 1.242 | 1.232 | 1/6 |
| nested / first | add | 165.7 | 676.0 | 643.6 | 0.988 | 0.996 | 3/6 |
| nested / first | commit | 26.4 | 110.9 | 119.0 | 1.046 | 1.054 | 3/6 |
| nested / first | total | 188.7 | 797.6 | 760.0 | 0.972 | 0.978 | 3/6 |
| flat / single | add | 4.9 | 45.7 | 49.8 | 1.319 | 1.309 | 1/6 |
| flat / single | commit | 30.6 | 26.9 | 25.7 | 0.809 | 0.829 | 4/6 |
| flat / single | total | 39.6 | 71.4 | 75.9 | 0.964 | 0.973 | 4/6 |
| nested / single | add | 8.1 | 66.1 | 81.5 | 1.227 | 1.233 | 2/6 |
| nested / single | commit | 31.2 | 29.6 | 24.7 | 0.869 | 0.868 | 5/6 |
| nested / single | total | 41.5 | 95.7 | 116.5 | 1.095 | 1.116 | 2/6 |

Actual untimed pack diagnostics:
| Selection | Op | Pack preads guarded → candidate | Pack bytes guarded → candidate | Total read bytes guarded → candidate | fsync guarded → candidate |
|---|---|---:|---:|---:|---:|
| all | add | 34,767 → 27,029 | 45,970,072 → 46,954,766 | 100,311,344 → 101,296,038 | 29 → 29 |
| all | commit | 26,827 → 26,827 | 28,668,734 → 28,668,734 | 34,972,946 → 34,972,946 | 37 → 37 |
| single | add | 10,823 → 10,823 | 1,464,539 → 1,464,539 | 6,231,337 → 6,231,337 | 29 → 29 |
| single | commit | 8,683 → 8,683 | 919,887 → 919,887 | 4,468,171 → 4,468,171 | 37 → 37 |

Flat all ADD improved paired .901, combined .854; nested all ADD .993 and combined 1.071. Flat first ADD 1.306; sparse ADD flat 1.319 and nested 1.227 despite the exact original sparse scanning behavior and identical non-ADD helpers. Variation in identical COMMIT helper timings reinforces run/host variation and possible code layout effects; no causal claim for sparse or COMMIT differences. For nested all ADD, pack preads reduced 22.3% (7,738) but pack bytes increased 2.14%, total read bytes +0.98%; neither sparse ADD nor COMMIT logical counts changed. 38 policy cases establish tested equivalence, not a proof for all inputs. The reduced calls did not reliably improve real wall time. No promotion, no universal parity claim, no storage format or user deployment change. Keep exact qualified guard.
