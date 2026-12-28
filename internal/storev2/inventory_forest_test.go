package storev2

import (
	"context"
	"os"
	"testing"
)

func TestVerifyInventoryForestStillChecksUnreachableSemantics(t *testing.T) {
	ctx := context.Background()
	s := newStore(t)
	byName, _ := corpus(t)
	putGoldens(t, s, byName, "commit-merge", "manifest-new")
	ids, err := s.Inventory(ctx)
	if err != nil {
		t.Fatal(err)
	}
	for _, id := range ids {
		if err = s.Verify(ctx, id); err != nil {
			t.Fatal(err)
		}
	}
	if err = s.VerifyInventory(ctx, ids); err != nil {
		t.Fatal(err)
	}
	// Valid typed address and valid manifest record, invalid raw checksum,
	// deliberately not referenced by a branch or other object.
	badPayload := append([]byte(nil), goldenBytes(t, byName["manifest-new"])[HeaderSize:]...)
	badPayload[8] ^= 1
	bad := putManifestObject(t, s, Manifest, badPayload)
	ids, err = s.Inventory(ctx)
	if err != nil {
		t.Fatal("physical inventory unexpectedly caught semantic-only damage", err)
	}
	if err = s.Verify(ctx, bad); err == nil {
		t.Fatal("original graph check accepted bad unreachable manifest")
	}
	if err = s.VerifyInventory(ctx, ids); err == nil {
		t.Fatal("forest skipped unreachable corrupt manifest")
	}
	if err = os.Remove(s.objectPath(bad)); err != nil {
		t.Fatal(err)
	} // disposable test only
	ids, err = s.Inventory(ctx)
	if err != nil {
		t.Fatal(err)
	}
	if err = s.VerifyInventory(ctx, ids); err != nil {
		t.Fatal(err)
	}
	// No persisted validation cache: damage a previously verified object.
	old := goldenID(t, byName["chunk-a"])
	if err = os.WriteFile(s.objectPath(old), []byte("corrupt"), 0600); err != nil {
		t.Fatal(err)
	}
	if err = s.VerifyInventory(ctx, ids); err == nil {
		t.Fatal("forest reused stale validation on a new call")
	}
}

func TestVerifyForestDepthAuditCountsCachedLongerPath(t *testing.T) {
	// A completed descendant can have depth equal to the original per-root
	// budget. A new parent's longest path must still be MaxGraphDepth+1, even
	// when the descendant node was already visited and not pushed on stack.
	var child, parent ID
	child.Kind, parent.Kind = Commit, Commit
	child.Digest[0] = 1
	parent.Digest[0] = 2
	g := &graph{ctx: context.Background(), nodes: map[ID]*node{child: {kind: Commit}, parent: {kind: Commit, edges: []edge{{id: child}}}}, state: map[ID]byte{child: 2}, depth: map[ID]int{child: MaxGraphDepth}}
	if err := g.verifyGraph(parent); err != nil {
		t.Fatal(err)
	}
	if g.depth[parent] != MaxGraphDepth+1 {
		t.Fatal("cached descendant bypassed length audit", g.depth[parent])
	}
}
