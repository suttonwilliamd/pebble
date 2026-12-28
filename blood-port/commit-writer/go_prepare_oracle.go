// Fixture-only pinned Go writer for cross-version prepared/consumed states.
// Build inside a disposable copy of the original module.
package main

import (
	"context"
	"github.com/suttonwilliamd/pebble/internal/storev2"
	"os"
)

func must[T any](v T, err error) T {
	if err != nil {
		panic(err)
	}
	return v
}
func mustErr(err error) {
	if err != nil {
		panic(err)
	}
}
func main() {
	if len(os.Args) != 7 {
		panic("args: root head base tree next prepared|consumed")
	}
	s := must(storev2.Open(os.Args[1]))
	var base storev2.ID
	if os.Args[3] != "-" {
		base = must(storev2.ParseID(os.Args[3]))
	}
	tree := must(storev2.ParseID(os.Args[4]))
	next := must(storev2.ParseID(os.Args[5]))
	ctx := context.Background()
	mustErr(s.WriteIndex(ctx, &storev2.IndexState{Head: os.Args[2], Base: base, Tree: tree, Next: next}))
	if os.Args[6] == "consumed" {
		var expected *storev2.ID
		if base != (storev2.ID{}) {
			expected = &base
		}
		mustErr(s.UpdateRef(ctx, os.Args[2], expected, next))
	} else if os.Args[6] != "prepared" {
		panic("mode")
	}
}
