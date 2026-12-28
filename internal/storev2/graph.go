package storev2

import (
	"context"
	"fmt"
)

// Local verification policy, not new wire limits. Fail closed rather than walk
// an unbounded graph or retain unbounded metadata from an untrusted transfer.
const (
	MaxGraphObjects   = 100000
	MaxGraphEdges     = 1000000
	MaxGraphMetadata  = 64 << 20
	MaxGraphDepth     = 4096
	MaxGraphReadBytes = uint64(1 << 40)
)

type graph struct {
	store      *Store
	ctx        context.Context
	buffer     []byte
	nodes      map[ID]*node
	state      map[ID]byte
	metadata   uint64
	edges      int
	readBudget uint64
	// Optional deepest-path audit for command-local forest coverage; no cache
	// survives the verification call.
	depth map[ID]int
	// This proof is only set after one graph-level zero-pack scan and
	// recheck; if a later root observes a new pack, retry the full graph.
	emptyPackProof *emptyPackNamespace
}

func (s *Store) graph(ctx context.Context, buffer []byte) *graph {
	return &graph{store: s, ctx: ctx, buffer: buffer, nodes: make(map[ID]*node), state: make(map[ID]byte), readBudget: MaxGraphReadBytes}
}

// Verify validates complete dependency closure, including reconstructed file
// lengths/checksums and every parent/tag target. It never creates or changes refs.
func (s *Store) Verify(ctx context.Context, root ID) error {
	if err := s.guard(); err != nil {
		return err
	}
	buffer := buffers.Get().(*[32 << 10]byte)
	defer buffers.Put(buffer)
	return s.graph(ctx, buffer[:]).verify(root)
}

// verify preserves fresh graph/content validation at every caller boundary.
// Only the empty physical-pack namespace scan is shared *within* one walk.
// Pack writers only add immutable complete packs, never delete them. If the
// namespace changes while reading, report conflict rather than validate an
// incomplete set of physical copies. Ref/index writers already hold the
// writer guard and still reaffirm physical packs separately before publication.
func (g *graph) verify(root ID) error {
	original := g.ctx
	if err := original.Err(); err != nil {
		return err
	}
	snapshot, err := g.store.beginEmptyPackProof(original)
	if err != nil {
		return corrupt(root, err)
	}
	if snapshot == nil {
		if g.emptyPackProof != nil {
			return fmt.Errorf("pack inventory changed during graph verification; retry: %w", ErrConflict)
		}
		return g.verifyGraph(root)
	}
	// A graph begun with real packs cannot now have an empty namespace:
	// existing pack writers never delete packs. Retry with a fresh graph.
	if len(g.nodes) != 0 && g.emptyPackProof == nil {
		return fmt.Errorf("pack inventory disappeared during graph verification; retry: %w", ErrConflict)
	}
	if g.emptyPackProof != nil && *g.emptyPackProof != *snapshot {
		return fmt.Errorf("pack catalog changed during graph verification; retry: %w", ErrConflict)
	}
	g.ctx = context.WithValue(original, emptyPackProofKey{}, g.store)
	defer func() { g.ctx = original }()
	if err = g.verifyGraph(root); err != nil {
		return err
	}
	if err = g.store.finishEmptyPackProof(original, snapshot); err != nil {
		return corrupt(root, err)
	}
	g.emptyPackProof = snapshot
	return nil
}
func (g *graph) verifyGraph(root ID) error {
	type frame struct {
		id   ID
		next int
	}
	stack := []frame{{id: root}}
	for len(stack) != 0 {
		if err := g.ctx.Err(); err != nil {
			return err
		}
		top := &stack[len(stack)-1]
		if g.state[top.id] == 2 {
			stack = stack[:len(stack)-1]
			continue
		}
		n := g.nodes[top.id]
		if n == nil {
			if len(g.nodes) >= MaxGraphObjects || len(stack) > MaxGraphDepth {
				return ErrGraphLimit
			}
			var err error
			n, err = g.store.load(g.ctx, top.id, nil, nil, g.buffer, &g.readBudget)
			if err != nil {
				return err
			}
			weight := uint64(128 + len(n.edges)*48)
			if n.kind != Chunk {
				weight += n.size
			}
			if weight > MaxGraphMetadata-g.metadata || len(n.edges) > MaxGraphEdges-g.edges {
				return ErrGraphLimit
			}
			g.metadata += weight
			g.edges += len(n.edges)
			g.nodes[top.id], g.state[top.id] = n, 1
		}
		if top.next < len(n.edges) {
			child := n.edges[top.next].id
			top.next++
			if g.state[child] == 1 {
				return corrupt(top.id, invalid("cycle"))
			}
			if g.state[child] == 0 {
				stack = append(stack, frame{id: child})
			}
			continue
		}
		if err := g.semantic(top.id, n); err != nil {
			return err
		}
		if g.depth != nil {
			depth := 1
			for _, child := range n.edges {
				if d := g.depth[child.id] + 1; d > depth {
					depth = d
				}
			}
			g.depth[top.id] = depth
		}
		g.state[top.id] = 2
		stack = stack[:len(stack)-1]
	}
	return nil
}

func (g *graph) semantic(id ID, n *node) error {
	if n.symlinks {
		if err := g.store.requireFilesystem(); err != nil {
			return err
		}
	}
	if n.committer {
		if err := g.store.requireStaging(); err != nil {
			return err
		}
	}
	switch n.kind {
	case Tree:
		for _, entry := range n.edges {
			if entry.mode < 2 {
				continue
			}
			manifest := g.nodes[entry.id]
			if manifest.total == 0 || manifest.total > 65535 {
				return corrupt(id, invalid("link-target"))
			}
			if err := g.store.copyManifest(g.ctx, entry.id, manifest, linkTargetWriter{}, g.buffer, &g.readBudget, g.nodes); err != nil {
				return corrupt(id, err)
			}
		}
	case ManifestPage:
		for _, e := range n.edges {
			if g.nodes[e.id].size != e.length {
				return corrupt(id, invalid("length"))
			}
		}
	case Manifest:
		return g.store.copyManifest(g.ctx, id, n, nil, g.buffer, &g.readBudget, g.nodes)
	}
	return nil
}

func (g *graph) ancestor(old, next ID) bool {
	pending := []ID{next}
	seen := make(map[ID]bool)
	for len(pending) != 0 {
		id := pending[len(pending)-1]
		pending = pending[:len(pending)-1]
		if id == old {
			return true
		}
		if seen[id] {
			continue
		}
		seen[id] = true
		n := g.nodes[id]
		if n == nil || n.kind != Commit {
			continue
		}
		for _, parent := range n.edges[1:] {
			pending = append(pending, parent.id)
		}
	}
	return false
}

func (g *graph) makeDurable() error {
	// Visible valid pack bytes are not a completed namespace barrier. Reaffirm
	// physical dependencies even when the same logical objects also exist loose.
	if err := g.store.reaffirmPacks(g.ctx, g.buffer); err != nil {
		return err
	}
	for id := range g.nodes {
		if err := g.ctx.Err(); err != nil {
			return err
		}
		if g.store.knownDurable(id) {
			continue
		}
		if err := g.store.reaffirm(g.ctx, id, g.buffer, &g.readBudget); err != nil {
			return err
		}
	}
	return nil
}
