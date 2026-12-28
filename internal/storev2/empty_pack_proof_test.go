package storev2

import (
	"context"
	"errors"
	"os"
	"path/filepath"
	"testing"
)

func TestEmptyPackProofRechecksNamespaceAndCatalog(t *testing.T) {
	ctx := context.Background()
	t.Run("new malformed entry", func(t *testing.T) {
		s := newStore(t)
		empty, err := s.beginEmptyPackProof(ctx)
		if err != nil || empty == nil {
			t.Fatal(empty, err)
		}
		if err = os.WriteFile(filepath.Join(s.meta, "pack-malformed"), []byte("bad"), 0600); err != nil {
			t.Fatal(err)
		}
		if err = s.finishEmptyPackProof(ctx, empty); err == nil {
			t.Fatal("malformed pack missed during final scan")
		}
	})
	t.Run("corrupt catalog", func(t *testing.T) {
		s := newStore(t)
		empty, err := s.beginEmptyPackProof(ctx)
		if err != nil || empty == nil {
			t.Fatal(empty, err)
		}
		if err = os.WriteFile(s.packPath("catalog", ""), []byte("bad"), 0600); err != nil {
			t.Fatal(err)
		}
		if err = s.finishEmptyPackProof(ctx, empty); err == nil {
			t.Fatal("corrupt new catalog accepted")
		}
	})
	t.Run("valid empty catalog changed", func(t *testing.T) {
		s := newStore(t)
		empty, err := s.beginEmptyPackProof(ctx)
		if err != nil || empty == nil {
			t.Fatal(empty, err)
		}
		prefix := make([]byte, 12)
		copy(prefix, catalogMagic)
		path := s.packPath("catalog", "")
		if err = os.WriteFile(path, checkedBytes(prefix), 0600); err != nil {
			t.Fatal(err)
		}
		if err = s.finishEmptyPackProof(ctx, empty); !errors.Is(err, ErrConflict) {
			t.Fatal("catalog addition missed", err)
		}
		empty, err = s.beginEmptyPackProof(ctx)
		if err != nil || empty == nil {
			t.Fatal(empty, err)
		}
		if err = os.Remove(path); err != nil {
			t.Fatal(err)
		}
		if err = s.finishEmptyPackProof(ctx, empty); !errors.Is(err, ErrConflict) {
			t.Fatal("catalog removal missed", err)
		}
	})
	t.Run("real immutable pack", func(t *testing.T) {
		s := newStore(t)
		byName, _ := corpus(t)
		putGoldens(t, s, byName, "chunk-a")
		empty, err := s.beginEmptyPackProof(ctx)
		if err != nil || empty == nil {
			t.Fatal(empty, err)
		}
		id := goldenID(t, byName["chunk-a"])
		if _, err = s.Pack(ctx, []ID{id}); err != nil {
			t.Fatal(err)
		}
		if err = s.finishEmptyPackProof(ctx, empty); !errors.Is(err, ErrConflict) {
			t.Fatal("new pack did not force retry", err)
		}
		empty, err = s.beginEmptyPackProof(ctx)
		if err != nil || empty != nil {
			t.Fatal("packed lookup improperly fast-pathed", empty, err)
		}
		if err = s.Verify(ctx, id); err != nil {
			t.Fatal("regular pack validation retry failed", err)
		}
	})
}
func TestEmptyPackProofDoesNotSurviveGraph(t *testing.T) {
	ctx := context.Background()
	s := newStore(t)
	byName, _ := corpus(t)
	putGoldens(t, s, byName, "commit-root", "chunk-a")
	root := goldenID(t, byName["commit-root"])
	buffer := make([]byte, 32<<10)
	g := s.graph(ctx, buffer)
	if err := g.verify(root); err != nil {
		t.Fatal(err)
	}
	if g.ctx != ctx || g.emptyPackProof == nil {
		t.Fatal("proof leaked into outer context")
	}
	chunk := goldenID(t, byName["chunk-a"])
	if _, err := s.Pack(ctx, []ID{chunk}); err != nil {
		t.Fatal(err)
	}
	if err := g.verify(root); !errors.Is(err, ErrConflict) {
		t.Fatal("reused proof across new pack", err)
	}
	if err := s.Verify(ctx, root); err != nil {
		t.Fatal("new graph should validate published pack", err)
	}
}

func TestNonemptyPackProofRefusesDisappearedPack(t *testing.T) {
	ctx := context.Background()
	s := newStore(t)
	byName, _ := corpus(t)
	putGoldens(t, s, byName, "chunk-a")
	chunk := goldenID(t, byName["chunk-a"])
	name, err := s.Pack(ctx, []ID{chunk})
	if err != nil {
		t.Fatal(err)
	}
	g := s.graph(ctx, make([]byte, 32<<10))
	if err = g.verify(chunk); err != nil {
		t.Fatal(err)
	}
	if g.emptyPackProof != nil {
		t.Fatal("nonempty inventory used fast path")
	}
	// Test-only deliberately remove a valid pack, its index and catalog.
	for _, path := range []string{s.packPath(name, ".pack"), s.packPath(name, ".idx"), s.packPath("catalog", "")} {
		if err = os.Remove(path); err != nil {
			t.Fatal(err)
		}
	}
	if err = g.verify(chunk); !errors.Is(err, ErrConflict) {
		t.Fatal("disappeared pack was silently accepted", err)
	}
	if err = s.Verify(ctx, chunk); err != nil {
		t.Fatal("fresh verified loose graph failed", err)
	}
}
