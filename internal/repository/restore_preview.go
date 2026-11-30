package repository

import (
	"context"
	"crypto/sha256"
	"errors"
	"fmt"
	"io"
	"os"
	"sort"

	"github.com/suttonwilliamd/pebble/internal/storev2"
)

// FileState is the observed identity of one working file.
type FileState struct {
	Size                uint64
	Sum                 [32]byte
	Executable, Symlink bool
}

// RestoreChange is what RestoreFromContext would do to one working path.
type RestoreChange struct {
	Path string
	// Action is replace (tracked, different bytes), create (absent), delete
	// (tracked but not in the source), unchanged, or blocked (restore would
	// refuse: an untracked file or a directory is in the way).
	Action  string
	Reason  string // for blocked
	Tracked bool
	Working *FileState         // nil when absent
	Target  *storev2.TreeEntry // nil when the source does not have the path
	// TargetSize and TargetSum describe Target's stored bytes.
	TargetSize uint64
	TargetSum  [32]byte
}

// RestorePreview is a read-only plan for RestoreFromContext(Source, Path).
type RestorePreview struct {
	Source  storev2.ID
	Path    string
	Changes []RestoreChange
	// Fingerprint covers the source, the selection and every observed
	// working state, so a confirmation can prove nothing changed since.
	Fingerprint string
}

// Changed reports whether applying the preview would change any file.
func (p RestorePreview) Changed() bool {
	for _, c := range p.Changes {
		if c.Action != "unchanged" {
			return true
		}
	}
	return false
}

// Blocked reports whether the restore would be refused.
func (p RestorePreview) Blocked() bool {
	for _, c := range p.Changes {
		if c.Action == "blocked" {
			return true
		}
	}
	return false
}

// PreviewRestore computes exactly what RestoreFromContext(revision, name)
// would change, using the same selection, without taking a writer guard or
// writing anything. revision is resolved once; the result names the commit.
func (r *Repository) PreviewRestore(ctx context.Context, revision, name string) (RestorePreview, error) {
	if name != "." {
		if err := validPath(name); err != nil {
			return RestorePreview{}, err
		}
	}
	if _, err := os.Lstat(r.journalPath()); !errors.Is(err, os.ErrNotExist) {
		return RestorePreview{}, errors.Join(fmt.Errorf("working tree recovery required; run pebble recover"), err)
	}
	state, _, err := r.index()
	if err != nil {
		return RestorePreview{}, err
	}
	_, id, err := r.current()
	if err != nil {
		return RestorePreview{}, err
	}
	source, err := r.ResolveRevision(ctx, revision)
	if err != nil {
		return RestorePreview{}, err
	}
	plan := worktreeIntent{Kind: "restore", RestorePath: name, BeforeID: id, AfterID: id, RestoreSource: &source, version: 4}
	if state != nil {
		tree := state.Tree
		plan.RestoreIndex = &tree
	}
	old, target, err := r.restoreSelection(&plan)
	if err != nil {
		return RestorePreview{}, err
	}
	tracked, wanted := map[string]bool{}, map[string]storev2.TreeEntry{}
	names := map[string]bool{}
	for _, e := range old {
		tracked[e.Path], names[e.Path] = true, true
	}
	for _, e := range target {
		wanted[e.Path], names[e.Path] = e, true
	}
	sorted := make([]string, 0, len(names))
	for n := range names {
		sorted = append(sorted, n)
	}
	sort.Strings(sorted)
	preview := RestorePreview{Source: source, Path: name}
	h := sha256.New()
	fmt.Fprintf(h, "restore %s %q\n", source, name)
	for _, path := range sorted {
		if err = ctx.Err(); err != nil {
			return RestorePreview{}, err
		}
		c := RestoreChange{Path: path, Tracked: tracked[path]}
		if e, ok := wanted[path]; ok {
			e := e
			c.Target = &e
			if c.TargetSize, c.TargetSum, err = r.store.FileInfo(ctx, e.Manifest); err != nil {
				return RestorePreview{}, err
			}
		}
		working, reason, err := r.observe(path)
		if err != nil {
			return RestorePreview{}, err
		}
		c.Working = working
		switch {
		case reason != "":
			c.Action, c.Reason = "blocked", reason
		case c.Target == nil && working == nil:
			c.Action = "unchanged"
		case c.Target == nil:
			c.Action = "delete"
		case working == nil:
			c.Action = "create"
		case working.Size == c.TargetSize && working.Sum == c.TargetSum && working.Symlink == c.Target.Symlink && (working.Executable == c.Target.Executable || !measuresExecutable && !working.Symlink):
			c.Action = "unchanged"
		case c.Tracked:
			c.Action = "replace"
		default:
			c.Action, c.Reason = "blocked", "an untracked file with different content is in the way; restore never overwrites untracked files"
		}
		if working != nil {
			fmt.Fprintf(h, "%q %s %d %x %t %t\n", path, c.Action, working.Size, working.Sum, working.Executable, working.Symlink)
		} else {
			fmt.Fprintf(h, "%q %s absent\n", path, c.Action)
		}
		preview.Changes = append(preview.Changes, c)
	}
	preview.Fingerprint = fmt.Sprintf("%x", h.Sum(nil))
	return preview, nil
}

// observe returns the working file's identity, nil when absent, or a reason
// the path cannot be restored in place.
func (r *Repository) observe(path string) (*FileState, string, error) {
	p, err := r.safePath(path)
	if errors.Is(err, errPathBlocked) || errors.Is(err, errPathAlias) {
		return nil, err.Error(), nil
	}
	if err != nil {
		return nil, "", err
	}
	info, err := os.Lstat(p)
	if errors.Is(err, os.ErrNotExist) {
		return nil, "", nil
	}
	if err != nil {
		return nil, "", err
	}
	if info.IsDir() {
		return nil, "a directory is in the way", nil
	}
	f, err := r.hashFile(path)
	if err != nil {
		return nil, "", err
	}
	return &FileState{Size: f.size, Sum: f.sum, Executable: f.executable, Symlink: f.symlink}, "", nil
}

// WorkingBytes returns the bytes of a working file of at most limit bytes
// (nil when larger), read through the repository's anchored path checks.
func (r *Repository) WorkingBytes(path string, limit uint64) ([]byte, error) {
	var data []byte
	err := r.readFile(path, func(f *os.File) error {
		info, err := f.Stat()
		if err != nil || uint64(info.Size()) > limit {
			return err
		}
		data, err = io.ReadAll(io.LimitReader(f, int64(limit)+1))
		if err == nil && uint64(len(data)) > limit {
			data = nil
		}
		return err
	})
	return data, err
}
