package measure

import (
	"unsafe"

	"golang.org/x/sys/windows"
)

var getProcessIoCounters = windows.NewLazySystemDLL("kernel32.dll").NewProc("GetProcessIoCounters")

// ioCounters reads GetProcessIoCounters for this process. The transfer counts
// include all I/O the process issued (file, cached or not), not only device I/O.
func ioCounters() (Counters, error) {
	var c windows.IO_COUNTERS
	ok, _, err := getProcessIoCounters.Call(uintptr(windows.CurrentProcess()), uintptr(unsafe.Pointer(&c)))
	if ok == 0 {
		return Counters{}, err
	}
	return Counters{Source: "windows GetProcessIoCounters (all process I/O, including cached)", ReadBytes: c.ReadTransferCount, WriteBytes: c.WriteTransferCount, ReadOps: c.ReadOperationCount, WriteOps: c.WriteOperationCount}, nil
}
