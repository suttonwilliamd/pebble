package storev2

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/binary"
	"errors"
	"os"
	"reflect"
	"testing"
)

func rawManifestForTest(t *testing.T, s *Store, content []byte, pages []edge) ID {
	t.Helper()
	b := make([]byte, manifestPrefixBytes)
	binary.BigEndian.PutUint64(b[:8], uint64(len(content)))
	sum := sha256.Sum256(content)
	copy(b[8:40], sum[:])
	binary.BigEndian.PutUint32(b[40:44], uint32(len(pages)))
	for _, p := range pages {
		b = appendManifestLink(b, p.id, p.length)
	}
	return putManifestObject(t, s, Manifest, b)
}

func rawPageForTest(t *testing.T, s *Store, chunks []edge) ID {
	t.Helper()
	b := binary.BigEndian.AppendUint32(nil, uint32(len(chunks)))
	for _, c := range chunks {
		b = appendManifestLink(b, c.id, c.length)
	}
	return putManifestObject(t, s, ManifestPage, b)
}

func TestGraphStreamAccountingMatchesDFS(t *testing.T) {
	ctx := context.Background()
	s := newStore(t)
	a := putManifestObject(t, s, Chunk, []byte("abc"))
	b := putManifestObject(t, s, Chunk, []byte("XYZ!"))
	// Repeated chunks and repeated canonical full pages are intentional.
	// The tail is shared with the second manifest, and an empty manifest
	// exercises zero-page semantics.
	large := make([]edge, manifestPageEntries)
	for i := range large {
		large[i] = edge{id: a, length: 3}
	}
	p := rawPageForTest(t, s, large)
	tail := rawPageForTest(t, s, []edge{{id: a, length: 3}, {id: b, length: 4}})
	long := append(bytes.Repeat([]byte("abc"), 2*manifestPageEntries), []byte("abcXYZ!")...)
	total := uint64(3 * manifestPageEntries)
	m1 := rawManifestForTest(t, s, long, []edge{{id: p, length: total}, {id: p, length: total}, {id: tail, length: 7}})
	m2 := rawManifestForTest(t, s, []byte("abcXYZ!"), []edge{{id: tail, length: 7}})
	empty := rawManifestForTest(t, s, nil, nil)
	tree, err := s.CreateTree(ctx, []TreeEntry{{Path: "a", Manifest: m1}, {Path: "b", Manifest: m2}, {Path: "c", Manifest: empty}})
	if err != nil {
		t.Fatal(err)
	}
	root, err := s.CreateCommit(ctx, CommitData{Tree: tree, Author: "test", Email: "test@example.invalid", Offset: "+0000", Message: "graph"})
	if err != nil {
		t.Fatal(err)
	}
	for _, roots := range [][]ID{{root}, {a, tail, root}, {m2, root}, {empty, m1, m2, root}} {
		old := s.graph(ctx, make([]byte, 32<<10))
		old.depth = map[ID]int{}
		fused := s.graph(ctx, make([]byte, 32<<10))
		fused.depth = map[ID]int{}
		for _, id := range roots {
			// verifyGraph with bare context takes generic original DFS,
			// verify opens and rechecks the actual empty-pack proof.
			if err := old.verifyGraph(id); err != nil {
				t.Fatal("generic walk", err)
			}
			if err := fused.verify(id); err != nil {
				t.Fatal("fused walk", err)
			}
			if !reflect.DeepEqual(old.nodes, fused.nodes) || !reflect.DeepEqual(old.state, fused.state) || !reflect.DeepEqual(old.depth, fused.depth) || old.metadata != fused.metadata || old.edges != fused.edges || old.readBudget != fused.readBudget {
				t.Fatalf("graph accounting differs for %s: edges %d/%d metadata %d/%d budget %d/%d", id, old.edges, fused.edges, old.metadata, fused.metadata, old.readBudget, fused.readBudget)
			}
		}
	}
	assertManifestBytes(t, s, m1, long)
	// Original logical budget continues to govern despite fewer reads.
	g := s.graph(ctx, make([]byte, 32<<10))
	if err = g.verifyGraph(root); err != nil {
		t.Fatal(err)
	}
	used := MaxGraphReadBytes - g.readBudget
	for _, budget := range []uint64{used, used - 1} {
		generic := s.graph(ctx, make([]byte, 32<<10))
		generic.readBudget = budget
		fused := s.graph(ctx, make([]byte, 32<<10))
		fused.readBudget = budget
		a, b := generic.verifyGraph(root), fused.verify(root)
		if budget == used && (a != nil || b != nil) || budget < used && (!errors.Is(a, ErrGraphLimit) || !errors.Is(b, ErrGraphLimit)) {
			t.Fatal("budget policy differed", budget, a, b)
		}
	}
}

func TestGraphStreamSemanticFailures(t *testing.T) {
	ctx := context.Background()
	s := newStore(t)
	chunk := putManifestObject(t, s, Chunk, []byte("abc"))
	page := rawPageForTest(t, s, []edge{{id: chunk, length: 3}})
	good := rawManifestForTest(t, s, []byte("abc"), []edge{{id: page, length: 3}})
	wrongLenPage := rawPageForTest(t, s, []edge{{id: chunk, length: 2}})
	for _, bad := range []ID{
		rawManifestForTest(t, s, []byte("XXX"), []edge{{id: page, length: 3}}),
		rawManifestForTest(t, s, []byte("ab"), []edge{{id: wrongLenPage, length: 2}}),
		rawManifestForTest(t, s, []byte("ab"), []edge{{id: page, length: 2}}),
		rawManifestForTest(t, s, []byte("abcabc"), []edge{{id: page, length: 3}, {id: page, length: 3}}),
		wrongLenPage,
	} {
		a := s.graph(ctx, make([]byte, 32<<10)).verifyGraph(bad)
		b := s.Verify(ctx, bad)
		if !errors.Is(a, ErrInvalidObject) || !errors.Is(b, ErrInvalidObject) {
			t.Fatal("semantic error missed", bad, a, b)
		}
	}
	// Depth and metadata/edge gates still apply to newly encountered children.
	for _, limit := range []string{"depth", "metadata", "edges", "read", "objects"} {
		g := s.graph(ctx, make([]byte, 32<<10))
		n, err := g.loadNode(good, 1, nil)
		if err != nil {
			t.Fatal(err)
		}
		depth := 1
		switch limit {
		case "depth":
			depth = MaxGraphDepth - 1
		case "metadata":
			g.metadata = MaxGraphMetadata
		case "edges":
			g.edges = MaxGraphEdges
		case "read":
			g.readBudget = 1
		case "objects":
			for i := uint64(0); len(g.nodes) < MaxGraphObjects; i++ {
				var fake ID
				fake.Kind = Tag
				binary.BigEndian.PutUint64(fake.Digest[:8], i)
				g.nodes[fake] = &node{kind: Tag}
			}
		}
		if err = g.verifyManifestOnce(good, n, depth); !errors.Is(err, ErrGraphLimit) {
			t.Fatal("missing limit", limit, err)
		}
	}
	if err := s.Verify(ctx, good); err != nil {
		t.Fatal(err)
	}
	// New graph must revalidate physical content even if it previously passed.
	canonical, err := os.ReadFile(s.objectPath(chunk))
	if err != nil {
		t.Fatal(err)
	}
	for _, damaged := range [][]byte{bytes.Clone(canonical[:len(canonical)-1]), append(bytes.Clone(canonical), 0), append(bytes.Clone(canonical[:len(canonical)-1]), canonical[len(canonical)-1]^1)} {
		if err = os.WriteFile(s.objectPath(chunk), damaged, 0600); err != nil {
			t.Fatal(err)
		}
		if err = s.Verify(ctx, good); err == nil {
			t.Fatal("fresh graph accepted malformed chunk")
		}
	}
	if err = os.Remove(s.objectPath(chunk)); err != nil {
		t.Fatal(err)
	}
	if err = s.Verify(ctx, good); err == nil {
		t.Fatal("fresh graph accepted missing chunk")
	}
	if err = os.WriteFile(s.objectPath(chunk), canonical, 0600); err != nil {
		t.Fatal(err)
	}
	if err = s.Verify(ctx, good); err != nil {
		t.Fatal(err)
	}
}

func TestGraphStreamKeepsPackedDuplicateVerification(t *testing.T) {
	ctx := context.Background()
	s := newStore(t)
	chunk := putManifestObject(t, s, Chunk, []byte("abc"))
	root := manifestFromRefs(t, s, []ChunkRef{{ID: chunk, Length: 3}, {ID: chunk, Length: 3}})
	name, err := s.Pack(ctx, []ID{chunk})
	if err != nil {
		t.Fatal(err)
	}
	g := s.graph(ctx, make([]byte, 32<<10))
	if err = g.verify(root); err != nil || g.emptyPackProof != nil {
		t.Fatal("packed graph", err)
	}
	p := s.packPath(name, ".pack")
	canonical, err := os.ReadFile(p)
	if err != nil {
		t.Fatal(err)
	}
	damaged := bytes.Clone(canonical)
	damaged[len(damaged)-33] ^= 1
	if err = os.WriteFile(p, damaged, 0600); err != nil {
		t.Fatal(err)
	}
	if err = s.Verify(ctx, root); err == nil {
		t.Fatal("good loose chunk masked corrupt packed duplicate")
	}
	if err = os.WriteFile(p, canonical, 0600); err != nil {
		t.Fatal(err)
	}
	if err = os.Remove(s.objectPath(chunk)); err != nil {
		t.Fatal(err)
	}
	if err = s.Verify(ctx, root); err != nil {
		t.Fatal("valid pack-only chunk rejected", err)
	}
}
