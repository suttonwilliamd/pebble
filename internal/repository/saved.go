package repository

import (
	"context"
	"crypto/rand"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"io/fs"
	"os"
	"path/filepath"
	"regexp"
	"sort"
	"strings"
	"time"

	"github.com/suttonwilliamd/pebble/internal/storev2"
)

// Saved edits are unsaved work that a checkout would have overwritten, set
// aside locally under .pebble/saved/<id>/ when the user chose to save it. They
// are never a branch and are never sent anywhere.
//
// Setting aside is a rename of each at-risk path into the record, so the bytes
// are never copied and cannot be half-saved: every path is either still in the
// working tree or in the record, through any interruption. The record is
// written durably before anything moves, and marked complete afterwards.

// UnsavedWork is what checkout does with unsaved work on the paths it changes.
type UnsavedWork int

const (
	RefuseUnsaved  UnsavedWork = iota // refuse and name every path (default)
	SaveUnsaved                       // save it aside, then switch
	DiscardUnsaved                    // set it aside, switch, then delete it
)

const savedRecordVersion = 1

var savedIDPattern = regexp.MustCompile(`^[0-9]{8}T[0-9]{6}Z-[0-9a-f]{8}$`)

// SavedEdits is one record of set-aside work.
type SavedEdits struct {
	Version int          `json:"version"`
	ID      string       `json:"id"`
	Created time.Time    `json:"created"`
	State   string       `json:"state"` // saving, saved, or discarding
	Branch  string       `json:"branch"`
	Commit  string       `json:"commit"`
	Target  string       `json:"target"`
	Entries []SavedEntry `json:"entries"`
}

// SavedEntry is one set-aside path.
type SavedEntry struct {
	Path   string `json:"path"`
	Reason string `json:"reason"`
	Kind   string `json:"kind,omitempty"` // file, executable, link, directory, deleted; empty until moved
	Slot   string `json:"slot,omitempty"`
	Size   int64  `json:"size,omitempty"`
	SHA256 string `json:"sha256,omitempty"`
	Base   string `json:"base,omitempty"` // committed content at save time, when tracked
}

// Complete reports whether every path was set aside and recorded.
func (s *SavedEdits) Complete() bool { return s.State == "saved" || s.State == "discarding" }

func (r *Repository) savedRoot() string         { return filepath.Join(r.root, ".pebble", "saved") }
func (r *Repository) savedDir(id string) string { return filepath.Join(r.savedRoot(), id) }

func newSavedID(now time.Time) (string, error) {
	var b [4]byte
	if _, err := rand.Read(b[:]); err != nil {
		return "", err
	}
	return now.UTC().Format("20060102T150405Z") + "-" + hex.EncodeToString(b[:]), nil
}

func writeSavedRecord(dir string, rec *SavedEdits) error {
	data, err := json.MarshalIndent(rec, "", "  ")
	if err != nil {
		return err
	}
	tmp := filepath.Join(dir, "record.json.tmp")
	f, err := os.OpenFile(tmp, os.O_WRONLY|os.O_CREATE|os.O_TRUNC, 0600)
	if err != nil {
		return err
	}
	_, err = f.Write(append(data, '\n'))
	if err == nil {
		err = f.Sync()
	}
	if err = errors.Join(err, f.Close()); err != nil {
		return err
	}
	if err = replaceRecoveryIntent(tmp, filepath.Join(dir, "record.json")); err != nil {
		return err
	}
	return syncMigrationDirectory(dir)
}

func (r *Repository) readSavedRecord(id string) (*SavedEdits, error) {
	if !savedIDPattern.MatchString(id) {
		return nil, fmt.Errorf("no saved edits named %q", id)
	}
	data, err := os.ReadFile(filepath.Join(r.savedDir(id), "record.json"))
	if errors.Is(err, os.ErrNotExist) {
		return nil, fmt.Errorf("no saved edits named %q", id)
	}
	if err != nil {
		return nil, err
	}
	var rec SavedEdits
	if err = strictJSON(data, &rec); err != nil || rec.Version != savedRecordVersion || rec.ID != id {
		return nil, fmt.Errorf("saved edits %s: unreadable record", id)
	}
	for i := range rec.Entries {
		e := &rec.Entries[i]
		if validPath(e.Path) != nil || e.Slot != "" && !strings.HasPrefix(e.Slot, "files/") || strings.ContainsAny(strings.TrimPrefix(e.Slot, "files/"), `/\.`) {
			return nil, fmt.Errorf("saved edits %s: invalid entry", id)
		}
		if e.Kind == "" && e.Slot != "" { // interrupted save: describe what was moved
			if kind, size, sum, err := describeSlot(r.slotPath(id, e.Slot)); err == nil {
				e.Kind, e.Size, e.SHA256 = kind, size, sum
			}
		}
	}
	return &rec, nil
}

func (r *Repository) slotPath(id, slot string) string {
	return filepath.Join(r.savedDir(id), filepath.FromSlash(slot))
}

// describeSlot reports what a saved slot holds: kind, size and content hash
// (a link's target; a directory's size counts its files' bytes).
func describeSlot(p string) (kind string, size int64, sum string, err error) {
	info, err := os.Lstat(p)
	if err != nil {
		return "", 0, "", err
	}
	switch {
	case info.Mode()&os.ModeSymlink != 0:
		link, err := readLink(p)
		if err != nil {
			return "", 0, "", err
		}
		h := sha256.Sum256([]byte(link.target))
		return "link", int64(len(link.target)), hex.EncodeToString(h[:]), nil
	case info.IsDir():
		err = filepath.WalkDir(p, func(_ string, d fs.DirEntry, err error) error {
			if err != nil || d.IsDir() {
				return err
			}
			i, err := d.Info()
			if err == nil {
				size += i.Size()
			}
			return err
		})
		return "directory", size, "", err
	case info.Mode().IsRegular():
		f, err := os.Open(p)
		if err != nil {
			return "", 0, "", err
		}
		defer f.Close()
		h := sha256.New()
		n, err := io.Copy(h, f)
		if err != nil {
			return "", 0, "", err
		}
		kind = "file"
		if info.Mode()&0111 != 0 && measuresExecutable {
			kind = "executable"
		}
		return kind, n, hex.EncodeToString(h.Sum(nil)), nil
	}
	return "", 0, "", fmt.Errorf("unsupported saved file type: %s", p)
}

// setAside saves the conflicting paths into a new record. On error the record
// keeps whatever was already moved; nothing is lost either way.
func (r *Repository) setAside(ctx context.Context, head string, headID storev2.ID, branch string, conflicts []PathConflict, old []storev2.TreeEntry, discard bool) (*SavedEdits, error) {
	id, err := newSavedID(time.Now())
	if err != nil {
		return nil, err
	}
	tracked := make(map[string]storev2.TreeEntry, len(old))
	for _, e := range old {
		tracked[e.Path] = e
	}
	rec := &SavedEdits{Version: savedRecordVersion, ID: id, Created: time.Now().UTC().Truncate(time.Second), State: "saving",
		Branch: strings.TrimPrefix(head, "heads/"), Commit: headID.String(), Target: branch}
	var parents []string
	for _, c := range conflicts {
		covered := false
		for _, p := range parents {
			covered = covered || strings.HasPrefix(c.Path, p+"/")
		}
		if covered { // set aside with its directory
			continue
		}
		parents = append(parents, c.Path)
		e := SavedEntry{Path: c.Path, Reason: c.Reason, Slot: fmt.Sprintf("files/%06d", len(rec.Entries))}
		if t, ok := tracked[c.Path]; ok {
			e.Base = t.Manifest.String()
		}
		rec.Entries = append(rec.Entries, e)
	}
	dir := r.savedDir(id)
	if err = os.MkdirAll(filepath.Join(dir, "files"), 0755); err != nil {
		return nil, err
	}
	for _, d := range []string{filepath.Join(dir, "files"), dir, r.savedRoot(), filepath.Join(r.root, ".pebble")} {
		if err = syncMigrationDirectory(d); err != nil {
			return nil, err
		}
	}
	if err = writeSavedRecord(dir, rec); err != nil {
		return nil, fmt.Errorf("could not save edits; nothing was changed: %w", err)
	}
	for i := range rec.Entries {
		e := &rec.Entries[i]
		p, err := r.safePath(e.Path)
		if err != nil {
			return rec, err
		}
		if _, err = os.Lstat(p); errors.Is(err, os.ErrNotExist) {
			e.Kind, e.Slot = "deleted", ""
			continue
		} else if err != nil {
			return rec, err
		}
		if err = r.boundary(ctx, "save-move", e.Path); err != nil {
			return rec, err
		}
		slot := r.slotPath(id, e.Slot)
		if err = renameMigrationExclusive(p, slot); err != nil {
			return rec, fmt.Errorf("could not set aside %s (it is unchanged): %w", e.Path, err)
		}
		if err = errors.Join(syncMigrationDirectory(filepath.Dir(p)), syncMigrationDirectory(filepath.Dir(slot))); err != nil {
			return rec, err
		}
		if e.Kind, e.Size, e.SHA256, err = describeSlot(slot); err != nil {
			return rec, err
		}
	}
	rec.State = "saved"
	if discard {
		rec.State = "discarding"
	}
	if err = r.boundary(ctx, "save-complete", dir); err != nil {
		return rec, err
	}
	return rec, writeSavedRecord(dir, rec)
}

// removeEmptyParents removes now-empty directories left by moved paths, up to
// (not including) the repository root. A directory with anything in it stays.
func (r *Repository) removeEmptyParents(rec *SavedEdits) {
	for _, e := range rec.Entries {
		for dir := filepath.ToSlash(filepath.Dir(e.Path)); dir != "."; dir = filepath.ToSlash(filepath.Dir(dir)) {
			if os.Remove(filepath.Join(r.root, filepath.FromSlash(dir))) != nil {
				break
			}
		}
	}
}

// SavedEditsList returns every saved record, oldest first. It never writes.
func (r *Repository) SavedEditsList() ([]*SavedEdits, error) {
	children, err := os.ReadDir(r.savedRoot())
	if errors.Is(err, os.ErrNotExist) {
		return nil, nil
	}
	if err != nil {
		return nil, err
	}
	var out []*SavedEdits
	for _, c := range children {
		if !c.IsDir() || !savedIDPattern.MatchString(c.Name()) {
			continue
		}
		rec, err := r.readSavedRecord(c.Name())
		if err != nil {
			return nil, err
		}
		out = append(out, rec)
	}
	sort.Slice(out, func(i, j int) bool { return out[i].ID < out[j].ID })
	return out, nil
}

// SavedEditsRecord returns one record by ID. It never writes.
func (r *Repository) SavedEditsRecord(id string) (*SavedEdits, error) { return r.readSavedRecord(id) }

func selectEntries(rec *SavedEdits, paths []string) ([]SavedEntry, error) {
	if len(paths) == 0 {
		return rec.Entries, nil
	}
	var out []SavedEntry
	for _, p := range paths {
		found := false
		for _, e := range rec.Entries {
			if e.Path == p {
				out, found = append(out, e), true
			}
		}
		if !found {
			return nil, fmt.Errorf("saved edits %s do not include %s", rec.ID, p)
		}
	}
	return out, nil
}

// PreviewSavedEdits writes, for each selected entry, how the saved version
// differs from the committed version it replaced: a text diff, or binary
// sizes, hashes and differing regions. It never writes to the repository.
func (r *Repository) PreviewSavedEdits(ctx context.Context, id string, paths []string, w io.Writer) error {
	rec, err := r.readSavedRecord(id)
	if err != nil {
		return err
	}
	entries, err := selectEntries(rec, paths)
	if err != nil {
		return err
	}
	for _, e := range entries {
		if err = r.previewEntry(ctx, rec, e, w); err != nil {
			return err
		}
	}
	return nil
}

func (r *Repository) previewEntry(ctx context.Context, rec *SavedEdits, e SavedEntry, w io.Writer) error {
	var base *inspectionFile
	baseMode := "absent"
	if e.Base != "" {
		id, err := storev2.ParseID(e.Base)
		if err != nil {
			return err
		}
		if base, err = r.inspectFile(ctx, inspectionEntry{entry: storev2.TreeEntry{Path: e.Path, Manifest: id}}); err != nil {
			return fmt.Errorf("committed version of %s: %w", e.Path, err)
		}
		defer base.dispose()
		baseMode = "committed"
	}
	switch {
	case e.Kind == "deleted":
		_, err := fmt.Fprintf(w, "saved %q: deleted here (no bytes to save; the committed version is in history)\n", e.Path)
		return err
	case e.Slot == "" || e.Kind == "":
		_, err := fmt.Fprintf(w, "saved %q: not set aside (the save was interrupted before this path)\n", e.Path)
		return err
	case e.Kind == "directory":
		if _, err := fmt.Fprintf(w, "saved %q: directory of untracked files\n", e.Path); err != nil {
			return err
		}
		slot := r.slotPath(rec.ID, e.Slot)
		return filepath.WalkDir(slot, func(p string, d fs.DirEntry, err error) error {
			if err != nil || d.IsDir() {
				return err
			}
			rel, err := filepath.Rel(slot, p)
			if err != nil {
				return err
			}
			kind, size, sum, err := describeSlot(p)
			if err != nil {
				return err
			}
			_, err = fmt.Fprintf(w, "  %s/%s %s size=%d sha256=%s\n", e.Path, filepath.ToSlash(rel), kind, size, sum)
			return err
		})
	}
	saved, err := inspectLocal(ctx, r.slotPath(rec.ID, e.Slot))
	if err != nil {
		return err
	}
	defer saved.dispose()
	return renderDiff(ctx, e.Path, base, saved, baseMode, "saved "+e.Kind, w)
}

// SavedRestore is what happened to one path on restore.
type SavedRestore struct {
	Path, Outcome, Location string
	Restored                bool
}

// RestoreSavedEdits puts saved versions back into the working tree, on any
// branch. A path is replaced only if it is absent, already holds the saved
// bytes, or holds exactly the committed version at HEAD (which history keeps).
// Anything else is newer unsaved work and is refused; with asCopy the saved
// version is written beside it under a new name instead. The record itself is
// never changed, so restoring can be repeated.
func (r *Repository) RestoreSavedEdits(ctx context.Context, id string, paths []string, asCopy bool) (_ []SavedRestore, err error) {
	unlock, err := r.lock()
	if err != nil {
		return nil, err
	}
	defer func() { err = errors.Join(err, unlock()) }()
	rec, err := r.readSavedRecord(id)
	if err != nil {
		return nil, err
	}
	entries, err := selectEntries(rec, paths)
	if err != nil {
		return nil, err
	}
	head, err := r.TreeEntries()
	if err != nil {
		return nil, err
	}
	committed := make(map[string]storev2.TreeEntry, len(head))
	for _, e := range head {
		committed[e.Path] = e
	}
	var out []SavedRestore
	refused := 0
	for _, e := range entries {
		res, err := r.restoreEntry(ctx, rec, e, committed, asCopy)
		if err != nil {
			return out, fmt.Errorf("restoring %s: %w", e.Path, err)
		}
		if !res.Restored {
			refused++
		}
		out = append(out, res)
	}
	if refused != 0 {
		return out, fmt.Errorf("%d of %d saved paths were not restored; the saved versions are kept in %s", refused, len(entries), id)
	}
	return out, nil
}

func (r *Repository) restoreEntry(ctx context.Context, rec *SavedEdits, e SavedEntry, committed map[string]storev2.TreeEntry, asCopy bool) (SavedRestore, error) {
	res := SavedRestore{Path: e.Path}
	if e.Kind == "deleted" {
		res.Outcome, res.Restored = "skipped: it was deleted here; nothing to restore", true
		return res, nil
	}
	if e.Slot == "" || e.Kind == "" {
		res.Outcome = "skipped: it was not set aside"
		return res, nil
	}
	slot := r.slotPath(rec.ID, e.Slot)
	kind, _, sum, err := describeSlot(slot)
	if err != nil {
		return res, err
	}
	if kind != e.Kind || sum != e.SHA256 {
		return res, fmt.Errorf("saved copy no longer matches its record")
	}
	if asCopy {
		dest, err := r.publishCopy(ctx, rec, slot, e.Path)
		if err != nil {
			return res, err
		}
		res.Outcome, res.Location, res.Restored = "saved as a copy", dest, true
		return res, nil
	}
	p, err := r.safePath(e.Path)
	if errors.Is(err, errPathBlocked) {
		res.Outcome = "refused: a file is in the way of its directory; use --copy"
		return res, nil
	}
	if err != nil {
		return res, err
	}
	info, err := os.Lstat(p)
	if errors.Is(err, os.ErrNotExist) {
		if err = r.publishSaved(rec, slot, p); err != nil {
			if _, exists := os.Lstat(p); exists == nil {
				res.Outcome = "refused: the path was created while restoring; use --copy"
				return res, nil
			}
			return res, err
		}
		res.Outcome, res.Location, res.Restored = "restored", e.Path, true
		return res, nil
	}
	if err != nil {
		return res, err
	}
	if !info.IsDir() || info.Mode()&os.ModeSymlink != 0 {
		if k, _, s, err := describeSlot(p); err == nil && k == e.Kind && s == e.SHA256 {
			res.Outcome, res.Location, res.Restored = "already restored", e.Path, true
			return res, nil
		}
	}
	entry, tracked := committed[e.Path]
	if !tracked || info.IsDir() && info.Mode()&os.ModeSymlink == 0 || e.Kind == "directory" {
		res.Outcome = "refused: it has other unsaved work here; use --copy"
		return res, nil
	}
	if clean, err := r.matches(entry); err != nil || !clean {
		res.Outcome = "refused: it has other unsaved work here; use --copy"
		return res, nil
	}
	// The committed version is in history. Move it aside atomically, confirm
	// it is still exactly that version, then publish without replacing.
	sum256 := sha256.Sum256([]byte(e.Path))
	aside := filepath.Join(r.savedDir(rec.ID), "replaced-"+hex.EncodeToString(sum256[:8]))
	if err = renameMigrationExclusive(p, aside); err != nil {
		return res, err
	}
	putBack := func(reason string) (SavedRestore, error) {
		if err := renameMigrationExclusive(aside, p); err != nil {
			res.Outcome, res.Location = reason+"; the version that was there is kept", aside
			return res, nil
		}
		res.Outcome = reason
		return res, nil
	}
	if ok, err := r.imageMatches(aside, entry); err != nil || !ok {
		return putBack("refused: it changed while restoring; use --copy")
	}
	if err = r.publishSaved(rec, slot, p); err != nil {
		if _, exists := os.Lstat(p); exists == nil {
			res.Outcome, res.Location = "refused: the path was created while restoring; the committed version is in history", ""
			return res, os.Remove(aside)
		}
		return putBack("refused: " + err.Error())
	}
	res.Outcome, res.Location, res.Restored = "restored (replaced the unmodified committed version)", e.Path, true
	return res, os.Remove(aside)
}

// imageMatches reports whether the file or link at p is exactly entry.
func (r *Repository) imageMatches(p string, entry storev2.TreeEntry) (bool, error) {
	kind, size, sum, err := describeSlot(p)
	if err != nil {
		return false, err
	}
	length, want, err := r.store.FileInfo(context.Background(), entry.Manifest)
	if err != nil {
		return false, err
	}
	return (kind == "link") == entry.Symlink && kind != "directory" && uint64(size) == length && sum == hex.EncodeToString(want[:]), nil
}

// publishSaved copies a saved slot to a private temporary name, verifies it,
// and moves it to dest only if dest does not exist.
func (r *Repository) publishSaved(rec *SavedEdits, slot, dest string) error {
	tmp, err := os.MkdirTemp(r.savedDir(rec.ID), "restore-")
	if err != nil {
		return err
	}
	defer os.RemoveAll(tmp)
	staged := filepath.Join(tmp, "item")
	if err = copySaved(slot, staged); err != nil {
		return err
	}
	if err = os.MkdirAll(filepath.Dir(dest), 0755); err != nil {
		return err
	}
	return publishMigration(staged, dest)
}

// publishCopy writes the saved version beside its path as
// "<path>.saved-<id>[-N]", never replacing anything.
func (r *Repository) publishCopy(ctx context.Context, rec *SavedEdits, slot, name string) (string, error) {
	for n := 1; n < 100; n++ {
		if err := ctx.Err(); err != nil {
			return "", err
		}
		candidate := name + ".saved-" + rec.ID
		if n > 1 {
			candidate += fmt.Sprintf("-%d", n)
		}
		p, err := r.safePath(candidate)
		if err != nil {
			return "", fmt.Errorf("cannot place a copy beside %s: %w", name, err)
		}
		if _, err = os.Lstat(p); err == nil {
			continue
		}
		if err = r.publishSaved(rec, slot, p); err == nil {
			return candidate, nil
		} else if _, exists := os.Lstat(p); exists != nil {
			return "", err
		}
	}
	return "", fmt.Errorf("no free name for a copy of %s", name)
}

// copySaved copies a file, link or directory tree exactly, syncing files.
func copySaved(src, dst string) error {
	info, err := os.Lstat(src)
	if err != nil {
		return err
	}
	switch {
	case info.Mode()&os.ModeSymlink != 0:
		link, err := readLink(src)
		if err != nil {
			return err
		}
		return createLink(link.target, dst, link.directory)
	case info.IsDir():
		if err = os.Mkdir(dst, 0755); err != nil {
			return err
		}
		children, err := os.ReadDir(src)
		if err != nil {
			return err
		}
		for _, c := range children {
			if err = copySaved(filepath.Join(src, c.Name()), filepath.Join(dst, c.Name())); err != nil {
				return err
			}
		}
		return nil
	}
	in, err := os.Open(src)
	if err != nil {
		return err
	}
	defer in.Close()
	out, err := os.OpenFile(dst, os.O_WRONLY|os.O_CREATE|os.O_EXCL, info.Mode().Perm()|0200)
	if err != nil {
		return err
	}
	h := sha256.New()
	_, err = io.Copy(io.MultiWriter(out, h), in)
	if err == nil {
		err = out.Sync()
	}
	if err = errors.Join(err, out.Close()); err != nil {
		return err
	}
	if err = os.Chmod(dst, info.Mode().Perm()); err != nil {
		return err
	}
	_, _, want, err := describeSlot(src)
	if err != nil {
		return err
	}
	if hex.EncodeToString(h.Sum(nil)) != want {
		return fmt.Errorf("copy of %s does not match the saved bytes", src)
	}
	return nil
}

// DropSavedEdits deletes one saved record and everything in it.
func (r *Repository) DropSavedEdits(id string) (err error) {
	unlock, err := r.lock()
	if err != nil {
		return err
	}
	defer func() { err = errors.Join(err, unlock()) }()
	if _, err = r.readSavedRecord(id); err != nil {
		return err
	}
	return os.RemoveAll(r.savedDir(id))
}
