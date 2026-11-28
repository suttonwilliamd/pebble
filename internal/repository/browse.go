package repository

import (
	"context"
	"fmt"
	"io"
	"strings"

	"github.com/suttonwilliamd/pebble/internal/storev2"
)

// Read-only browsing surface for the local web viewer. Nothing here acquires a
// writer guard, reads the working tree or index, resumes recovery, or accepts a
// filesystem path: callers address committed content by commit ID and by the
// manifest IDs found in that commit's verified tree.

// OpenExact opens exactly path as a format-2 repository root. Unlike Open it
// performs no ancestor discovery, so a viewer can never widen its selection.
func OpenExact(path string) (*Repository, error) {
	root, err := workingRoot(path)
	if err != nil {
		return nil, err
	}
	s, err := storev2.Open(root)
	if err != nil {
		return nil, fmt.Errorf("cannot open repository (legacy/unmarked repositories require explicit migration): %w", err)
	}
	r := &Repository{root: root, store: s}
	if _, err = r.GetHead(); err != nil {
		return nil, err
	}
	return r, nil
}

// BrowseState returns symbolic HEAD and the verified branch and tag catalog,
// sorted by name. An unborn repository has no entries. Verification covers the
// complete object graph of every ref, so callers should not repeat it per read.
func (r *Repository) BrowseState(ctx context.Context) (string, []Ref, error) {
	head, err := r.store.Head(ctx)
	if err != nil {
		return "", nil, err
	}
	refs, err := r.store.ListRefs(ctx)
	if err != nil {
		return "", nil, err
	}
	out := make([]Ref, 0, len(refs))
	for name, id := range refs {
		out = append(out, Ref{name, id})
	}
	kept := out[:0]
	for _, ref := range out {
		if strings.HasPrefix(ref.Name, "heads/") || strings.HasPrefix(ref.Name, "tags/") {
			kept = append(kept, ref)
		}
	}
	sortRefs(kept)
	return head, kept, nil
}

// BrowseStamp is the store's cheap, unverified change hint for HEAD and refs.
func (r *Repository) BrowseStamp() (string, error) { return r.store.RefStamp() }

// CommitEntries returns the validated flat tree of one commit.
func (r *Repository) CommitEntries(ctx context.Context, id storev2.ID) ([]storev2.TreeEntry, error) {
	if err := ctx.Err(); err != nil {
		return nil, err
	}
	if id.Kind != storev2.Commit {
		return nil, fmt.Errorf("not a commit ID")
	}
	return r.tree(id)
}

// FileInfo returns the verified length and whole-file SHA-256 of a tree entry.
func (r *Repository) FileInfo(ctx context.Context, e storev2.TreeEntry) (uint64, [32]byte, error) {
	return r.store.FileInfo(ctx, e.Manifest)
}

// CopyEntry streams the verified stored bytes of a tree entry (a link entry's
// bytes are its literal target). Output is provisional until a nil error.
func (r *Repository) CopyEntry(ctx context.Context, e storev2.TreeEntry, w io.Writer) error {
	return r.store.CopyFile(ctx, e.Manifest, w)
}

// ValidTreePath reports whether name could be a path stored in a tree. It does
// not consult the filesystem.
func ValidTreePath(name string) error { return validPath(name) }
