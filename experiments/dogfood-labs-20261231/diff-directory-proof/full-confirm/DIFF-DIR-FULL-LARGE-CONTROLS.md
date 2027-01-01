# Full rebuilt candidate large ordinary ADD+COMMIT controls
2027-01-01 UTC. Exact full source fd6bf8e; qualified prior b27420b and stock Git. 54 actual public CLI workflow samples, six balanced rotating triples per fixture, same host CPU2. Native candidate/base identical selected staged and final typed fingerprints and pack bytes, exact resume, original source and unrelated dirty content unchanged; independent raw, strict native, and Go fsck. Git actual staged/file history parity and fsck. No cross-cohort or identical durability claim. 
   
| Workload | Baseline ms | Candidate ms | Git ms | Paired candidate/base combined | Paired ADD CPU | Paired COMMIT CPU |
|---|---:|---:|---:|---:|---:|---:|
| first16 | 2110.413 | 2258.296 | 902.736 | 0.9784 | 0.9340 | 0.9374 |
| edit16 | 2164.515 | 1973.088 | 821.033 | 0.8747 | 0.8507 | 1.1262 |
| long1 | 210.042 | 211.164 | 93.140 | 0.9847 | 1.0403 | 0.7264 |

All three actual combined paired ratios <=1 (roughly flat first/long1 and improved edit16), no robust harmful combined write regression. Git remains faster. Some individual read/commit metrics slower; preserve raw evidence. Recommend promotion only on guarded experimental branch, no default, main or real repository migration.
