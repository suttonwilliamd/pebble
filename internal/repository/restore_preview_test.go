package repository

import (
	"bytes"
	"context"
	"crypto/sha256"
	"io/fs"
	"os"
	"path/filepath"
	"sort"
	"strings"
	"testing"
)

// workingState maps every working file outside .pebble to its bytes' hash.
func workingState(t *testing.T, root string) map[string][32]byte {
	t.Helper()
	out := map[string][32]byte{}
	err := filepath.WalkDir(root, func(p string, d fs.DirEntry, err error) error {
		if err != nil {
			return err
		}
		if d.IsDir() && d.Name() == ".pebble" {
			return filepath.SkipDir
		}
		if d.Type().IsRegular() {
			data, err := os.ReadFile(p)
			if err != nil {
				return err
			}
			rel, _ := filepath.Rel(root, p)
			out[filepath.ToSlash(rel)] = sha256.Sum256(data)
		}
		return nil
	})
	if err != nil {
		t.Fatal(err)
	}
	return out
}

// metadata hashes every file under .pebble, to prove a preview writes nothing.
func metadata(t *testing.T, root string) string {
	t.Helper()
	h := sha256.New()
	err := filepath.WalkDir(filepath.Join(root, ".pebble"), func(p string, d fs.DirEntry, err error) error {
		if err != nil {
			return err
		}
		info, err := d.Info()
		if err != nil {
			return err
		}
		h.Write([]byte(p + "|" + info.ModTime().String() + "|" + info.Mode().String() + "\n"))
		if d.Type().IsRegular() {
			data, err := os.ReadFile(p)
			if err != nil {
				return err
			}
			h.Write(data)
		}
		return nil
	})
	if err != nil {
		t.Fatal(err)
	}
	return string(h.Sum(nil))
}

func changedPaths(before, after map[string][32]byte) string {
	var out []string
	for p, sum := range before {
		if got, ok := after[p]; !ok || got != sum {
			out = append(out, p)
		}
	}
	for p := range after {
		if _, ok := before[p]; !ok {
			out = append(out, p)
		}
	}
	sort.Strings(out)
	return strings.Join(out, ",")
}

func plannedPaths(p RestorePreview) (string, string) {
	var changed, actions []string
	for _, c := range p.Changes {
		actions = append(actions, c.Action+":"+c.Path)
		if c.Action != "unchanged" {
			changed = append(changed, c.Path)
		}
	}
	return strings.Join(changed, ","), strings.Join(actions, ",")
}

func TestPreviewRestoreMatchesWhatRestoreChanges(t *testing.T) {
	r, err := Init(t.TempDir())
	if err != nil {
		t.Fatal(err)
	}
	ctx := context.Background()
	write(t, r.root, "dir/a.txt", []byte("a1\n"))
	write(t, r.root, "dir/b.bin", []byte{0, 1, 2})
	write(t, r.root, "dir/same.txt", []byte("same\n"))
	write(t, r.root, "top.txt", []byte("top\n"))
	first := committed(t, r, "first")
	write(t, r.root, "dir/a.txt", []byte("a2\n"))
	write(t, r.root, "dir/c.txt", []byte("only in second\n"))
	committed(t, r, "second")

	// Working edits: a dirty tracked file, a deleted tracked file, untracked files.
	write(t, r.root, "dir/a.txt", []byte("dirty edit\n"))
	if err = os.Remove(filepath.Join(r.root, "dir", "b.bin")); err != nil {
		t.Fatal(err)
	}
	write(t, r.root, "dir/untracked.txt", []byte("keep me\n"))
	write(t, r.root, "top.txt", []byte("outside the selection\n"))

	metaBefore, workBefore := metadata(t, r.root), workingState(t, r.root)
	preview, err := r.PreviewRestore(ctx, first.String(), "dir")
	if err != nil {
		t.Fatal(err)
	}
	changed, actions := plannedPaths(preview)
	if actions != "replace:dir/a.txt,create:dir/b.bin,delete:dir/c.txt,unchanged:dir/same.txt" || preview.Source != first || preview.Blocked() || !preview.Changed() {
		t.Fatalf("preview: %s (source %s)", actions, preview.Source)
	}
	if metadata(t, r.root) != metaBefore || changedPaths(workBefore, workingState(t, r.root)) != "" {
		t.Fatal("preview wrote to the repository or working tree")
	}
	again, err := r.PreviewRestore(ctx, first.String(), "dir")
	if err != nil || again.Fingerprint != preview.Fingerprint {
		t.Fatalf("preview is not repeatable: %v", err)
	}
	headBefore, err := r.CurrentID()
	if err != nil {
		t.Fatal(err)
	}

	if err = r.RestoreFromContext(ctx, first.String(), "dir"); err != nil {
		t.Fatal(err)
	}
	workAfter := workingState(t, r.root)
	if got := changedPaths(workBefore, workAfter); got != changed {
		t.Fatalf("restore changed %q, preview said %q", got, changed)
	}
	for _, c := range preview.Changes {
		got, present := workAfter[c.Path]
		if c.Target == nil && present || c.Target != nil && (!present || got != c.TargetSum) {
			t.Fatalf("%s does not match the source after restore", c.Path)
		}
	}
	if head, err := r.CurrentID(); err != nil || head != headBefore {
		t.Fatalf("restore moved HEAD: %v", err)
	}
	if after, err := r.PreviewRestore(ctx, first.String(), "dir"); err != nil || after.Changed() {
		t.Fatalf("a second preview still plans changes: %v", err)
	}
	if data, err := os.ReadFile(filepath.Join(r.root, "dir", "untracked.txt")); err != nil || string(data) != "keep me\n" {
		t.Fatal("untracked file in the selection was touched")
	}
}

func TestPreviewRestorePredictsRefusals(t *testing.T) {
	ctx := context.Background()
	r, err := Init(t.TempDir())
	if err != nil {
		t.Fatal(err)
	}
	write(t, r.root, "a.txt", []byte("a\n"))
	write(t, r.root, "new.txt", []byte("committed bytes\n"))
	withNew := committed(t, r, "with new")
	if err = os.Remove(filepath.Join(r.root, "new.txt")); err != nil {
		t.Fatal(err)
	}
	if err = r.Stage([]string{"new.txt"}); err != nil {
		t.Fatal(err)
	}
	committed(t, r, "without new")
	write(t, r.root, "new.txt", []byte("untracked, different\n"))
	work := workingState(t, r.root)
	preview, err := r.PreviewRestore(ctx, withNew.String(), "new.txt")
	if err != nil {
		t.Fatal(err)
	}
	if _, actions := plannedPaths(preview); actions != "blocked:new.txt" || !preview.Blocked() || !strings.Contains(preview.Changes[0].Reason, "untracked") {
		t.Fatalf("preview: %s", actions)
	}
	if err = r.RestoreFromContext(ctx, withNew.String(), "new.txt"); err == nil {
		t.Fatal("restore overwrote an untracked file the preview said was blocked")
	}
	if changedPaths(work, workingState(t, r.root)) != "" {
		t.Fatal("refused restore changed working files")
	}
	// With identical untracked bytes the restore keeps the file: unchanged.
	write(t, r.root, "new.txt", []byte("committed bytes\n"))
	if preview, err = r.PreviewRestore(ctx, withNew.String(), "new.txt"); err != nil || preview.Changed() {
		t.Fatalf("identical untracked file: %v %+v", err, preview.Changes)
	}
	for _, bad := range []string{"../x", ".pebble/format", "a/../b", ""} {
		if _, err := r.PreviewRestore(ctx, withNew.String(), bad); err == nil {
			t.Fatalf("accepted path %q", bad)
		}
	}
	if _, err := r.PreviewRestore(ctx, withNew.String(), "missing.txt"); err == nil {
		t.Fatal("accepted a path absent from source, HEAD and index")
	}
	got, err := r.WorkingBytes("a.txt", 100)
	if err != nil || !bytes.Equal(got, []byte("a\n")) {
		t.Fatalf("WorkingBytes: %q %v", got, err)
	}
	if got, err = r.WorkingBytes("a.txt", 1); err != nil || got != nil {
		t.Fatalf("WorkingBytes over the limit: %q %v", got, err)
	}
}
