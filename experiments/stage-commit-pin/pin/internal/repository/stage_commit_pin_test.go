package repository

import (
	"bytes"
	"context"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestStageCommitPinStaleIndex(t *testing.T) {
	for _, operation := range []string{"stage", "commit"} {
		t.Run(operation, func(t *testing.T) {
			r, _, _ := revisionFixture(t)
			write(t, r.root, "file", []byte("staged"))
			if err := r.Stage([]string{"file"}); err != nil {
				t.Fatal(err)
			}
			write(t, r.root, "file", []byte("precious working bytes"))
			if err := r.store.UpdateHead(context.Background(), "heads/main", "heads/first"); err != nil {
				t.Fatal(err)
			}
			before := metadataSnapshot(t, r.root)
			var err error
			if operation == "stage" {
				err = r.Stage([]string{"file"})
			} else {
				_, err = r.Commit("must fail", fixtureIdentity, false)
			}
			if err == nil || !strings.Contains(err.Error(), "stale staging index") {
				t.Fatal("stale index accepted", err)
			}
			after := metadataSnapshot(t, r.root)
			if len(before) != len(after) {
				t.Fatal("metadata count changed")
			}
			for k, v := range before {
				if after[k] != v {
					t.Fatal("metadata changed", k)
				}
			}
			if b, e := os.ReadFile(filepath.Join(r.root, "file")); e != nil || string(b) != "precious working bytes" {
				t.Fatal("working content changed", e)
			}
		})
	}
}

func TestStageCommitPinRecheckedAtPublication(t *testing.T) {
	for _, operation := range []string{"stage", "commit"} {
		t.Run(operation, func(t *testing.T) {
			ctx := context.Background()
			r, first, head := revisionFixture(t)
			write(t, r.root, "file", []byte("staged A"))
			if err := r.Stage([]string{"file"}); err != nil {
				t.Fatal(err)
			}
			write(t, r.root, "file", []byte("working B"))
			p := filepath.Join(r.root, ".pebble", "index")
			before, err := os.ReadFile(p)
			if err != nil {
				t.Fatal(err)
			}
			fired := false
			point := "index-publish"
			if operation == "commit" {
				point = "commit-publish"
			}
			r.fault = func(stage, path string) error {
				if stage == point && !fired {
					fired = true
					return r.store.UpdateHead(ctx, "heads/main", "heads/first")
				}
				return nil
			}
			if operation == "stage" {
				err = r.Stage([]string{"file"})
			} else {
				_, err = r.Commit("must fail", fixtureIdentity, false)
			}
			if !fired || err == nil {
				t.Fatal("publication used stale pin", fired, err)
			}
			r.fault = nil
			// External HEAD update survives; neither the prior main branch
			// nor index is changed by the refused publication.
			if id, e := r.GetRef("heads/main"); e != nil || id != head {
				t.Fatal("main advanced", e)
			}
			if id, e := r.CurrentID(); e != nil || id != first {
				t.Fatal("external HEAD lost", e)
			}
			if after, e := os.ReadFile(p); e != nil || !bytes.Equal(before, after) {
				t.Fatal("index changed", e)
			}
			if b, e := os.ReadFile(filepath.Join(r.root, "file")); e != nil || string(b) != "working B" {
				t.Fatal("working content changed", e)
			}
		})
	}
}
