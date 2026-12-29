package storev2

import (
	"context"
	"crypto/sha256"
	"fmt"
	"io"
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
	return s.withPackedReadSession(ctx, buffer[:], func(readCtx context.Context) error { return s.graph(readCtx, buffer[:]).verify(root) })
}

// verify preserves fresh graph/content validation at every caller boundary.
// Only the empty physical-pack namespace scan is shared *within* one walk.
// Pack writers only add immutable complete packs, never delete them. If the
// namespace changes while reading, report conflict rather than validate an
// incomplete set of physical copies. Ref/index writers already hold the
// writer guard and still reaffirm physical packs separately before publication.
func (g *graph) verify(root ID) error {
	original := g.ctx
	if proof, ok := original.Value(packedReadKey{}).(*packedReadSession); ok && proof.store == g.store {
		return g.verifyGraph(root)
	}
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
			var err error
			n, err = g.loadNode(top.id, len(stack), nil)
			if err != nil {
				return err
			}
		}
		// The manifest and its page/chunk children have strictly typed
		// edges; this bounded sub-walk is only used inside the current
		// empty-pack namespace proof. Existing packs keep the generic
		// traversal and all of its physical duplicate checks.
		if n.kind == Manifest && g.ctx.Value(emptyPackProofKey{}) == g.store && g.store != nil {
			if err := g.verifyManifestOnce(top.id, n, len(stack)); err != nil {
				return err
			}
			g.completeNode(top.id, n)
			stack = stack[:len(stack)-1]
			continue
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
		g.completeNode(top.id, n)
		stack = stack[:len(stack)-1]
	}
	return nil
}

// Load/account a single new logical object with the same per-graph resource
// policy as the DFS. Any accepted object is also recorded for makeDurable.
func (g *graph) loadNode(id ID, depth int, payload io.Writer) (*node, error) {
	if len(g.nodes) >= MaxGraphObjects || depth > MaxGraphDepth {
		return nil, ErrGraphLimit
	}
	n, err := g.store.load(g.ctx, id, nil, payload, g.buffer, &g.readBudget)
	if err != nil {
		return nil, err
	}
	weight := uint64(128 + len(n.edges)*48)
	if n.kind != Chunk {
		weight += n.size
	}
	if weight > MaxGraphMetadata-g.metadata || len(n.edges) > MaxGraphEdges-g.edges {
		return nil, ErrGraphLimit
	}
	g.metadata += weight
	g.edges += len(n.edges)
	g.nodes[id], g.state[id] = n, 1
	return n, nil
}

func (g *graph) completeNode(id ID, n *node) {
	if g.depth != nil {
		depth := 1
		for _, child := range n.edges {
			if d := g.depth[child.id] + 1; d > depth {
				depth = d
			}
		}
		g.depth[id] = depth
	}
	g.state[id] = 2
}

// verifyManifestOnce fuses the first DFS chunk read with the first occurrence
// of its bytes in reconstruction. On every occurrence (including repeated
// and previously seen chunks), load still verifies the full typed envelope,
// EOF, typed digest, and supplies those same verified bytes to the ordered
// whole-file digest. No payload bytes are stored or reused. Standalone page
// and chunk roots use the normal DFS. Manifest pages are cached only as
// previously verified metadata, exactly as copyManifest does. The original
// DFS logical read allowance is charged even for a fused first read, so graph
// and subsequent durability budgets cannot get larger. Namespace verification
// still finishes outside this walk; no proof crosses a fresh graph boundary.
func (g *graph) verifyManifestOnce(id ID, manifest *node, depth int) error {
	h := sha256.New()
	for i, e := range manifest.edges {
		if err := g.ctx.Err(); err != nil {
			return err
		}
		if g.state[e.id] == 1 {
			return corrupt(id, invalid("cycle"))
		}
		page := g.nodes[e.id]
		newPage := page == nil
		if newPage {
			var err error
			page, err = g.loadNode(e.id, depth+1, nil)
			if err != nil {
				return err
			}
		}
		if page.total != e.length {
			return corrupt(id, invalid("length"))
		}
		if i != len(manifest.edges)-1 && len(page.edges) != manifestPageEntries {
			return corrupt(id, invalid("partition"))
		}
		for _, chunk := range page.edges {
			if err := g.ctx.Err(); err != nil {
				return err
			}
			if g.state[chunk.id] == 1 {
				return corrupt(e.id, invalid("cycle"))
			}
			prior := g.nodes[chunk.id]
			var actual *node
			var err error
			if prior == nil {
				// A valid page gives the exact canonical payload size. Charge
				// the same second logical read before obtaining the fused read;
				// the actual typed load also charges its header and length.
				charge := chunk.length + HeaderSize
				if charge > g.readBudget {
					return ErrGraphLimit
				}
				g.readBudget -= charge
				actual, err = g.loadNode(chunk.id, depth+2, h)
				if err != nil {
					return err
				}
				g.completeNode(chunk.id, actual)
			} else {
				// Never serve bytes from a previous verification, even when
				// this same chunk occurs twice in one manifest.
				actual, err = g.store.load(g.ctx, chunk.id, nil, h, g.buffer, &g.readBudget)
				if err != nil {
					return err
				}
				if prior.size != chunk.length {
					return corrupt(e.id, invalid("length"))
				}
			}
			if actual.size != chunk.length {
				return corrupt(e.id, invalid("length"))
			}
		}
		if newPage {
			g.completeNode(e.id, page)
		}
	}
	var sum [sha256.Size]byte
	h.Sum(sum[:0])
	if sum != manifest.checksum {
		return corrupt(id, invalid("checksum"))
	}
	return g.ctx.Err()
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
