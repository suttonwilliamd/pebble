# Portable export provenance

Every file from the original frozen 28-file SHA-256 manifest is included. Source, tests, patches, diagnostic and uninstrumented measurement records are byte-for-byte unchanged. Only the machine-local absolute experiment root prefix in the two build logs was normalized to a relative `./` prefix. Original build log digests are preserved below for audit; the public checksum manifest covers the normalized logs and this note.

| File | Original SHA-256 | Public normalized SHA-256 |
|---|---|---|
| base-build.log | `c0de423a2ad8a1e49f0277845bdb99fb3812887adefa48c6625b4a552e9421b3` | `357330c6ffd307c21d79858c8112953ba353262447e8fd820829b62ecb16e12e` |
| candidate-build.log | `f192bc76d93a338f81ec4a7a491bfe7d42ea4535c27f277174039dcb2e12f02a` | `bcc555c17125566504b03b64ec0bb6aa13d4d7a750fed37c4c21fa337d703369` |
