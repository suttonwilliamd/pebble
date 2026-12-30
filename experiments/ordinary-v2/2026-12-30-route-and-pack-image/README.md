# Isolated HEAD-preserving historical route and authenticated pack image reuse

Two independent experiments, exact Blood baseline 344b5a8935a60900b82a7240d87e7c9b95ea8724. Neither changes active source, main, or releases. Synthetic fixtures and paired same-host controls; no claim of beating Git overall. Previous evidence f256725c9bb4eee67ed58b16701876a20346036d.

Historical-route experiment leaves HEAD and recovery worker byte-identical, routes only qualified historical typed commits to isolated helper. Historical 16MiB 2.144→0.479s (4.47x), 1MiB/20 history .392→.081s (4.86x); all three historical pairs faster, exact outputs and actual kill/recovery through original helper. 8 matched HEAD pairs per workload with unchanged pack reads and fsyncs. Additional helper adds ~1.067 MB packaging; no shipping architecture decision.

Authenticated bounded raw-pack reuse: 26 focused native and 32 actual hostile checks pass. 32MiB cap, ADD wall -8.1% default16 / +0.9% long1; commit +2.2% / -13.0%. Memory essentially unchanged. 4MiB ADD-only diagnostic misses dominant large pack; no broad adoption. Full source/patch, report, reproducibility scripts and diagnostics in respective source-only archives. Traces archive is raw synthetic text only; no executable, binary fixture or private input. No active code adoption.
