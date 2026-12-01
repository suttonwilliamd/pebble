package measure

import (
	"bufio"
	"os"
	"strconv"
	"strings"
)

// ioCounters reads /proc/self/io: read_bytes and write_bytes are bytes this
// process caused to be fetched from or sent to the storage layer; syscr and
// syscw are read and write system calls.
func ioCounters() (Counters, error) {
	f, err := os.Open("/proc/self/io")
	if err != nil {
		return Counters{}, err
	}
	defer f.Close()
	c := Counters{Source: "linux /proc/self/io (storage-layer bytes; syscall counts)"}
	scanner := bufio.NewScanner(f)
	for scanner.Scan() {
		name, value, ok := strings.Cut(scanner.Text(), ":")
		if !ok {
			continue
		}
		n, err := strconv.ParseUint(strings.TrimSpace(value), 10, 64)
		if err != nil {
			continue
		}
		switch name {
		case "read_bytes":
			c.ReadBytes = n
		case "write_bytes":
			c.WriteBytes = n
		case "syscr":
			c.ReadOps = n
		case "syscw":
			c.WriteOps = n
		}
	}
	return c, scanner.Err()
}
