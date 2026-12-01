//go:build !windows && !linux

package measure

import "syscall"

// ioCounters reads getrusage block input and output operations. Byte counts
// are not available from rusage and are reported as zero.
func ioCounters() (Counters, error) {
	var u syscall.Rusage
	if err := syscall.Getrusage(syscall.RUSAGE_SELF, &u); err != nil {
		return Counters{}, err
	}
	return Counters{Source: "getrusage block operations (no byte counts)", ReadOps: uint64(u.Inblock), WriteOps: uint64(u.Oublock)}, nil
}
