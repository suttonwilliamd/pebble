package main

import (
	"bufio"
	"crypto/sha256"
	"encoding/hex"
	"fmt"
	"github.com/suttonwilliamd/pebble/internal/rock"
	"io"
	"os"
	"strconv"
)

func run(args []string) error {
	if len(args) != 1 && len(args) != 4 {
		return fmt.Errorf("usage: rock-chunk <file> [min max window]")
	}
	policy := rock.DefaultFastCDC()
	if len(args) == 4 {
		vals := make([]int, 3)
		for i, s := range args[1:] {
			n, err := strconv.Atoi(s)
			if err != nil {
				return fmt.Errorf("invalid integer %q", s)
			}
			vals[i] = n
		}
		policy = rock.NewFastCDC(vals[0], vals[1], vals[2])
	}
	input, err := os.Open(args[0])
	if err != nil {
		return err
	}
	defer input.Close()
	reader, err := policy.NewChunkReader(input)
	if err != nil {
		return err
	}
	out := bufio.NewWriterSize(os.Stdout, 65536)
	var offset int64
	var line [128]byte
	for {
		chunk, err := reader.Next()
		if err == io.EOF {
			return out.Flush()
		}
		if err != nil {
			return err
		}
		digest := sha256.Sum256(chunk)
		b := strconv.AppendInt(line[:0], offset, 10)
		b = append(b, '\t')
		b = strconv.AppendInt(b, int64(len(chunk)), 10)
		b = append(b, '\t')
		start := len(b)
		b = b[:start+hex.EncodedLen(len(digest))]
		hex.Encode(b[start:], digest[:])
		b = append(b, '\n')
		if _, err := out.Write(b); err != nil {
			return err
		}
		offset += int64(len(chunk))
	}
}
func main() {
	if err := run(os.Args[1:]); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
