// Build this inside a disposable copy of the pinned original Go module.
// This fixture-only oracle calls actual storev2.CreateCommit with fixed
// identity and timestamp; unlike the pure Blood planner it stores the object.
package main

import (
	"context"
	"fmt"
	"github.com/suttonwilliamd/pebble/internal/storev2"
	"os"
	"strconv"
)

func must[T any](v T, err error) T {
	if err != nil {
		panic(err)
	}
	return v
}
func main() {
	if len(os.Args) != 12 {
		panic("args: root tree base author email committer committer_email seconds nanos offset message")
	}
	s := must(storev2.Open(os.Args[1]))
	tree := must(storev2.ParseID(os.Args[2]))
	var parents []storev2.ID
	if os.Args[3] != "-" {
		parents = []storev2.ID{must(storev2.ParseID(os.Args[3]))}
	}
	seconds := must(strconv.ParseInt(os.Args[8], 10, 64))
	nanos := must(strconv.ParseUint(os.Args[9], 10, 32))
	c := storev2.CommitData{Tree: tree, Parents: parents, Author: os.Args[4], Email: os.Args[5], Committer: os.Args[6], CommitterEmail: os.Args[7], Seconds: seconds, Nanoseconds: uint32(nanos), Offset: os.Args[10], Message: os.Args[11]}
	ctx := context.Background()
	id := must(s.CreateCommit(ctx, c))
	if err := s.Copy(ctx, id, os.Stdout); err != nil {
		panic(err)
	}
	fmt.Fprintln(os.Stderr, id.String())
}
