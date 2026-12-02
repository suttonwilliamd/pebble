package repository

import (
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"sort"
	"strings"

	"github.com/suttonwilliamd/pebble/internal/storev2"
)

// checkoutJournalVersion journals only the paths whose tree entries differ
// between the two commits. The set is recomputed from those immutable commits
// whenever the journal is read, so it is validated exactly like a full set.
const checkoutJournalVersion = 5

// changedEntries returns the entries of before and after whose paths differ
// (added, removed, or with different bytes or type), and those paths, sorted.
func changedEntries(before, after []storev2.TreeEntry) (old, target []storev2.TreeEntry, paths []string) {
	prior := make(map[string]storev2.TreeEntry, len(before))
	for _, e := range before {
		prior[e.Path] = e
	}
	seen := make(map[string]bool, len(after))
	for _, e := range after {
		seen[e.Path] = true
		if p, ok := prior[e.Path]; !ok || p != e {
			target = append(target, e)
			paths = append(paths, e.Path)
			if ok {
				old = append(old, p)
			}
		}
	}
	for _, e := range before {
		if !seen[e.Path] {
			old = append(old, e)
			paths = append(paths, e.Path)
		}
	}
	sort.Slice(old, func(i, j int) bool { return old[i].Path < old[j].Path })
	sort.Slice(target, func(i, j int) bool { return target[i].Path < target[j].Path })
	sort.Strings(paths)
	return old, target, paths
}

// PathConflict is one path a checkout would overwrite or remove with unsaved
// work in it.
type PathConflict struct {
	Path   string
	Reason string
}

// CheckoutConflictError lists every path that blocks a checkout. Nothing has
// been changed when it is returned.
type CheckoutConflictError struct {
	Branch    string
	Conflicts []PathConflict
}

func (e *CheckoutConflictError) Error() string {
	const shown = 20
	var b strings.Builder
	fmt.Fprintf(&b, "checkout refused: switching to %s would overwrite unsaved work in %d path", e.Branch, len(e.Conflicts))
	if len(e.Conflicts) != 1 {
		b.WriteString("s")
	}
	b.WriteString(":")
	for i, c := range e.Conflicts {
		if i == shown {
			fmt.Fprintf(&b, "\n  ... and %d more", len(e.Conflicts)-shown)
			break
		}
		fmt.Fprintf(&b, "\n  %s (%s)", c.Path, c.Reason)
	}
	b.WriteString("\ncommit, move or restore them first; edits to other files are kept")
	return b.String()
}

// findConflicts finds unsaved work on the paths a checkout will change:
// edited or deleted tracked files the checkout would overwrite or recreate,
// untracked files or directories where a new file must go, and untracked
// files blocking a new file's directory. Only those paths are examined.
// A tracked path in cleared may be absent: its unsaved state was set aside.
func (r *Repository) findConflicts(old, target []storev2.TreeEntry, paths []string, cleared map[string]bool) ([]PathConflict, error) {
	var conflicts []PathConflict
	prior := make(map[string]storev2.TreeEntry, len(old))
	for _, e := range old {
		prior[e.Path] = e
	}
	wanted := make(map[string]storev2.TreeEntry, len(target))
	for _, e := range target {
		wanted[e.Path] = e
	}
	// Tracked files the checkout replaces or removes.
	files, err := r.scanSelected(old, paths, true)
	if err != nil {
		return nil, &StepError{Step: "checking the files checkout will change", Err: err}
	}
	present := map[string]workingFile{}
	for _, f := range files {
		present[f.name] = f
	}
	for _, e := range old {
		f, exists := present[e.Path]
		_, replaced := wanted[e.Path]
		if !exists {
			p := filepath.Join(r.root, filepath.FromSlash(e.Path))
			if info, err := os.Lstat(p); err == nil && info.IsDir() && info.Mode()&os.ModeSymlink == 0 {
				conflicts = append(conflicts, PathConflict{e.Path, "replaced by a directory here"})
				continue
			}
		}
		switch {
		case !exists && replaced && !cleared[e.Path]:
			conflicts = append(conflicts, PathConflict{e.Path, "deleted here; checkout would restore it"})
		case exists:
			changes, err := r.changes([]storev2.TreeEntry{e}, []workingFile{f})
			if err != nil {
				return nil, &StepError{Step: "checking the files checkout will change", Err: err}
			}
			if len(changes) != 0 {
				reason := "edited; checkout would replace it"
				if !replaced {
					reason = "edited; checkout would delete it"
				}
				conflicts = append(conflicts, PathConflict{e.Path, reason})
			}
		}
	}
	// New paths: nothing untracked may be in the way.
	for _, e := range target {
		if _, tracked := prior[e.Path]; tracked {
			continue
		}
		p, err := r.safePath(e.Path)
		if errors.Is(err, errPathBlocked) {
			if blocker := r.untrackedBlocker(e.Path, prior); blocker != "" {
				conflicts = append(conflicts, PathConflict{blocker, "untracked file where checkout needs a directory"})
			}
			continue
		}
		if err != nil {
			return nil, err
		}
		info, err := os.Lstat(p)
		if errors.Is(err, os.ErrNotExist) {
			continue
		}
		if err != nil {
			return nil, err
		}
		if info.IsDir() && info.Mode()&os.ModeSymlink == 0 {
			// A directory may stand here only if checkout removes all of it.
			for _, child := range untrackedChildren(r.root, e.Path, prior) {
				conflicts = append(conflicts, PathConflict{child, "untracked file where checkout needs " + e.Path})
			}
			continue
		}
		same, err := r.matches(e)
		if err != nil {
			return nil, err
		}
		if !same {
			conflicts = append(conflicts, PathConflict{e.Path, "untracked file with different content"})
		}
	}
	if len(conflicts) == 0 {
		return nil, nil
	}
	sort.Slice(conflicts, func(i, j int) bool { return conflicts[i].Path < conflicts[j].Path })
	unique := conflicts[:1]
	for _, c := range conflicts[1:] {
		if c.Path != unique[len(unique)-1].Path {
			unique = append(unique, c)
		}
	}
	return unique, nil
}

// untrackedBlocker names the nearest ancestor of name that exists as a file
// or link and that checkout does not remove, or "" if every blocker is one of
// the tracked files checkout removes.
func (r *Repository) untrackedBlocker(name string, removed map[string]storev2.TreeEntry) string {
	for parent := filepath.ToSlash(filepath.Dir(name)); parent != "."; parent = filepath.ToSlash(filepath.Dir(parent)) {
		info, err := os.Lstat(filepath.Join(r.root, filepath.FromSlash(parent)))
		if err != nil || info.IsDir() && info.Mode()&os.ModeSymlink == 0 {
			continue
		}
		if _, ok := removed[parent]; ok {
			return ""
		}
		return parent
	}
	return ""
}

// untrackedChildren returns every file or link under the directory dir that
// checkout would not remove; none if all are tracked files being removed.
func untrackedChildren(root, dir string, removed map[string]storev2.TreeEntry) []string {
	var found []string
	err := filepath.WalkDir(filepath.Join(root, filepath.FromSlash(dir)), func(p string, d os.DirEntry, err error) error {
		if err != nil {
			return err
		}
		if d.IsDir() && d.Type()&os.ModeSymlink == 0 {
			return nil
		}
		rel, err := filepath.Rel(root, p)
		if err != nil {
			return err
		}
		name := filepath.ToSlash(rel)
		if _, ok := removed[name]; !ok {
			found = append(found, name)
		}
		return nil
	})
	if err != nil { // unreadable: assume unsaved work is there
		return []string{dir}
	}
	return found
}
