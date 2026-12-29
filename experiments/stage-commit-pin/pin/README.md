# Archival source fragment, not a build target

This directory records the exact selected source files from the optional stage/commit pin experiment. It is not a complete Go module. The local module boundary deliberately excludes these partial files from recursive root Go package discovery. Existing archived source bytes, paths, and checksums remain unchanged.

To reproduce the experiment, apply the recorded patch to the complete five-patch source checkout as described in [the report](../REPORT.md), then use the documented comparison harness and explicitly built binaries. Do not build this incomplete fragment in isolation. The original checksum manifest also records the measured binary, which is intentionally not checked into Git.
