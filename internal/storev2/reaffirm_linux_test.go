//go:build linux

package storev2

import (
	"bytes"
	"context"
	"errors"
	"os"
	"path/filepath"
	"testing"
)

func coldClosure(t *testing.T) (*Store, ID) {
	t.Helper()
	byName, _ := corpus(t)
	warm := newStore(t)
	putGoldens(t, warm, byName, "commit-root")
	root := goldenID(t, byName["commit-root"])
	cold, err := Open(warm.root)
	if err != nil {
		t.Fatal(err)
	}
	return cold, root
}
func TestLinuxReaffirmEveryBarrierFailsClosed(t *testing.T) {
	for _, point := range []string{"file-sync", "close", "before-publish", "namespace-sync", "after-publish"} {
		t.Run(point, func(t *testing.T) {
			s, id := coldClosure(t)
			ctx := context.Background()
			fault := errors.New("closure barrier denied")
			s.fault = func(stage, path string) error {
				if stage == point && filepath.Ext(path) == ".obj" {
					return fault
				}
				return nil
			}
			err := s.UpdateRef(ctx, "heads/main", nil, id)
			if !errors.Is(err, fault) {
				t.Fatal("missing actual closure fault", err)
			}
			if (point == "namespace-sync" || point == "after-publish") && !errors.Is(err, ErrPublicationUncertain) {
				t.Fatal("missing unknown durability outcome", err)
			}
			assertAbsent(t, s.refPath("heads/main"))
			s.fault = nil
			if err = s.UpdateRef(ctx, "heads/main", nil, id); err != nil {
				t.Fatal("retry should reestablish barrier", err)
			}
			assertRef(t, s, "heads/main", id)
		})
	}
}
func TestLinuxReaffirmRetainsVerifiedInode(t *testing.T) {
	s, id := coldClosure(t)
	before, err := os.Lstat(s.objectPath(id))
	if err != nil {
		t.Fatal(err)
	}
	if err = s.UpdateRef(context.Background(), "heads/main", nil, id); err != nil {
		t.Fatal(err)
	}
	after, err := os.Lstat(s.objectPath(id))
	if err != nil {
		t.Fatal(err)
	}
	if !os.SameFile(before, after) {
		t.Fatal("cold verification replaced immutable object inode")
	}
	assertRef(t, s, "heads/main", id)
}
func TestLinuxReaffirmDetectsSubstitutedLeaf(t *testing.T) {
	for _, point := range []string{"file-sync", "before-publish", "namespace-sync", "after-publish"} {
		t.Run(point, func(t *testing.T) {
			s, id := coldClosure(t)
			path := s.objectPath(id)
			saved := filepath.Join(filepath.Dir(path), tempPrefix+"saved-object")
			changed := false
			s.fault = func(stage, actual string) error {
				if stage != point || actual != path || changed {
					return nil
				}
				changed = true
				data, e := os.ReadFile(path)
				if e != nil {
					return e
				}
				if e = os.Rename(path, saved); e != nil {
					return e
				}
				return os.WriteFile(path, data, 0600) // same valid bytes, different inode
			}
			if err := s.UpdateRef(context.Background(), "heads/main", nil, id); err == nil {
				t.Fatal("acknowledged substituted inode")
			}
			if !changed {
				t.Fatal("substitution hook was not reached")
			}
			assertAbsent(t, s.refPath("heads/main"))
			if err := os.Remove(path); err != nil {
				t.Fatal(err)
			}
			if err := os.Rename(saved, path); err != nil {
				t.Fatal(err)
			}
			s.fault = nil
			if err := s.UpdateRef(context.Background(), "heads/main", nil, id); err != nil {
				t.Fatal("retry after restoring original", err)
			}
		})
	}
}
func TestLinuxReaffirmDetectsChangedBytes(t *testing.T) {
	s, id := coldClosure(t)
	path := s.objectPath(id)
	changed := false
	s.fault = func(stage, actual string) error {
		if stage != "before-publish" || actual != path || changed {
			return nil
		}
		changed = true
		f, e := os.OpenFile(path, os.O_WRONLY, 0600)
		if e != nil {
			return e
		}
		_, e = f.WriteAt([]byte{'X'}, 0)
		return errors.Join(e, f.Close())
	}
	if err := s.UpdateRef(context.Background(), "heads/main", nil, id); err == nil {
		t.Fatal("acknowledged changed bytes")
	}
	if !changed {
		t.Fatal("mutation hook was not reached")
	}
	assertAbsent(t, s.refPath("heads/main"))
	s.fault = nil
	if err := s.UpdateRef(context.Background(), "heads/main", nil, id); err == nil {
		t.Fatal("corrupt object was hidden on retry")
	}
}

func TestLinuxIdenticalPutStillValidatesSourceAndBarriers(t *testing.T) {
	s, id := coldClosure(t)
	ctx := context.Background()
	path := s.objectPath(id)
	original, err := os.ReadFile(path)
	if err != nil {
		t.Fatal(err)
	}
	before, err := os.Lstat(path)
	if err != nil {
		t.Fatal(err)
	}
	for _, bad := range [][]byte{original[:len(original)-1], append(bytes.Clone(original), 0), append([]byte{'X'}, original[1:]...)} {
		if err = s.Put(ctx, id, bytes.NewReader(bad)); err == nil {
			t.Fatal("invalid incoming envelope accepted")
		}
	}
	for _, point := range []string{"file-sync", "close", "before-publish", "namespace-sync", "after-publish"} {
		fault := errors.New("duplicate durability failure")
		s.fault = func(stage, actual string) error {
			if stage == point && actual == path {
				return fault
			}
			return nil
		}
		if err = s.Put(ctx, id, bytes.NewReader(original)); !errors.Is(err, fault) {
			t.Fatal("duplicate skipped fresh barrier", point, err)
		}
		if (point == "namespace-sync" || point == "after-publish") && !errors.Is(err, ErrPublicationUncertain) {
			t.Fatal("uncertain barrier not reported", point, err)
		}
		s.fault = nil
		if err = s.Put(ctx, id, bytes.NewReader(original)); err != nil {
			t.Fatal("duplicate retry failed", point, err)
		}
	}
	after, err := os.Lstat(path)
	if err != nil {
		t.Fatal(err)
	}
	actual, err := os.ReadFile(path)
	if err != nil {
		t.Fatal(err)
	}
	if !os.SameFile(before, after) || !bytes.Equal(original, actual) {
		t.Fatal("immutable object unexpectedly replaced")
	}
}
