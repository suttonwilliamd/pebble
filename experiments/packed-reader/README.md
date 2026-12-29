# Packed-reader operation-local verification experiments

The first measured patch is retained only as historical experimental evidence.
The second adds explicit read-only fsck reference verification and keeps ordinary
GetRef/ListRefs on their strict path. Its independently qualified production
patch and tests are active in the Go experimental source, without changes to
publication/durability barriers or wire format. Reports compare matched measured
workloads, not universal speed claims. The second report includes one censored
large strict-control run, not an exact completion time or speedup.

This archive contains reports and source-only reproduction artifacts, no active
Go module/package, generated fixture, executable, or user repository data.
