package repository

import (
	"context"
	"errors"
	"io/fs"
	"os"
	"path/filepath"
	"reflect"
	"strings"
	"testing"
)

// scopeFixture is on main; branch "other" differs only in changed.txt,
// gone.txt (only on main) and dir/added.txt (only on other).
func scopeFixture(t *testing.T) *Repository {
	t.Helper()
	r, err := Init(t.TempDir())
	if err != nil {
		t.Fatal(err)
	}
	write(t, r.root, "changed.txt", []byte("other version\n"))
	write(t, r.root, "same.txt", []byte("same on both\n"))
	write(t, r.root, "deep/same.bin", []byte{0, 1, 2})
	write(t, r.root, "dir/added.txt", []byte("only on other\n"))
	committed(t, r, "other")
	if err = r.CreateBranch("other"); err != nil {
		t.Fatal(err)
	}
	write(t, r.root, "changed.txt", []byte("main version\n"))
	write(t, r.root, "gone.txt", []byte("only on main\n"))
	if err = os.RemoveAll(filepath.Join(r.root, "dir")); err != nil {
		t.Fatal(err)
	}
	committed(t, r, "main")
	return r
}

func read(t *testing.T, root, name string) string {
	t.Helper()
	data, err := os.ReadFile(filepath.Join(root, filepath.FromSlash(name)))
	if err != nil {
		t.Fatalf("read %s: %v", name, err)
	}
	return string(data)
}

func statusOf(t *testing.T, r *Repository) string {
	t.Helper()
	changes, err := r.Status()
	if err != nil {
		t.Fatal(err)
	}
	var out []string
	for _, c := range changes {
		out = append(out, c.Code+" "+c.Path)
	}
	return strings.Join(out, ",")
}

func TestCheckoutKeepsUnrelatedEditsAndShowsThemInStatus(t *testing.T) {
	r := scopeFixture(t)
	write(t, r.root, "same.txt", []byte("my unsaved edit\n"))
	write(t, r.root, "deep/same.bin", []byte{9, 9})
	write(t, r.root, "notes.txt", []byte("untracked notes\n"))
	if err := r.Checkout("other"); err != nil {
		t.Fatalf("checkout with only unrelated edits: %v", err)
	}
	if head, _ := r.GetHead(); head != "heads/other" {
		t.Fatalf("HEAD %s", head)
	}
	if read(t, r.root, "changed.txt") != "other version\n" || read(t, r.root, "dir/added.txt") != "only on other\n" {
		t.Fatal("changed paths were not checked out")
	}
	if _, err := os.Lstat(filepath.Join(r.root, "gone.txt")); !errors.Is(err, os.ErrNotExist) {
		t.Fatal("a file absent from the target remained")
	}
	if read(t, r.root, "same.txt") != "my unsaved edit\n" || read(t, r.root, "deep/same.bin") != "\x09\x09" || read(t, r.root, "notes.txt") != "untracked notes\n" {
		t.Fatal("an unrelated edit was changed")
	}
	if got := statusOf(t, r); got != " M deep/same.bin,?? notes.txt, M same.txt" {
		t.Fatalf("status after checkout: %q", got)
	}
	if err := r.Checkout("main"); err != nil {
		t.Fatalf("checkout back: %v", err)
	}
	if read(t, r.root, "same.txt") != "my unsaved edit\n" || read(t, r.root, "changed.txt") != "main version\n" {
		t.Fatal("edits or targets wrong after switching back")
	}
	if _, err := r.Verify(); err != nil {
		t.Fatal(err)
	}
}

func TestCheckoutRefusesAndNamesEveryConflict(t *testing.T) {
	r := scopeFixture(t)
	write(t, r.root, "changed.txt", []byte("edited target\n"))         // would be replaced
	write(t, r.root, "gone.txt", []byte("edited, would be deleted\n")) // would be deleted
	write(t, r.root, "dir/added.txt", []byte("untracked, different\n"))
	write(t, r.root, "same.txt", []byte("unrelated edit\n")) // not a conflict
	before := publicSnapshot(t, r.root)
	err := r.Checkout("other")
	var conflict *CheckoutConflictError
	if !errors.As(err, &conflict) {
		t.Fatalf("expected a conflict refusal, got %v", err)
	}
	var names []string
	for _, c := range conflict.Conflicts {
		names = append(names, c.Path)
	}
	if strings.Join(names, ",") != "changed.txt,dir/added.txt,gone.txt" {
		t.Fatalf("conflicts: %+v", conflict.Conflicts)
	}
	message := err.Error()
	for _, want := range []string{"would overwrite unsaved work in 3 paths", "changed.txt (edited; checkout would replace it)", "gone.txt (edited; checkout would delete it)", "dir/added.txt (untracked file with different content)", "edits to other files are kept"} {
		if !strings.Contains(message, want) {
			t.Fatalf("message lacks %q:\n%s", want, message)
		}
	}
	if !strings.Contains(message, "no working files were changed") {
		t.Fatalf("refusal does not say nothing changed:\n%s", message)
	}
	if got := publicSnapshot(t, r.root); !reflect.DeepEqual(got, before) {
		t.Fatal("a refused checkout changed the working tree")
	}
	if head, _ := r.GetHead(); head != "heads/main" {
		t.Fatalf("a refused checkout moved HEAD to %s", head)
	}
	if _, err := os.Lstat(r.journalPath()); !errors.Is(err, os.ErrNotExist) {
		t.Fatal("a refused checkout left a journal")
	}
}

func TestCheckoutCollisionsBetweenFilesAndDirectories(t *testing.T) {
	cases := map[string]struct {
		prepare func(t *testing.T, root string)
		blocked string // "" means the checkout succeeds
	}{
		"untracked directory where a file goes": {func(t *testing.T, root string) {
			write(t, root, "dir/added.txt/inner.txt", []byte("work inside\n"))
		}, "dir/added.txt/inner.txt"},
		"untracked file where a directory goes": {func(t *testing.T, root string) {
			write(t, root, "dir", []byte("a file named dir\n"))
		}, "dir"},
		"tracked file replaced by a directory": {func(t *testing.T, root string) {
			os.Remove(filepath.Join(root, "changed.txt"))
			write(t, root, "changed.txt/kept.txt", []byte("work in a directory\n"))
		}, "changed.txt"},
		"identical untracked file is kept": {func(t *testing.T, root string) {
			write(t, root, "dir/added.txt", []byte("only on other\n"))
		}, ""},
		"file already deleted here and in the target": {func(t *testing.T, root string) {
			os.Remove(filepath.Join(root, "gone.txt"))
		}, ""},
	}
	for name, c := range cases {
		t.Run(name, func(t *testing.T) {
			r := scopeFixture(t)
			c.prepare(t, r.root)
			before := publicSnapshot(t, r.root)
			err := r.Checkout("other")
			if c.blocked == "" {
				if err != nil {
					t.Fatalf("checkout: %v", err)
				}
				return
			}
			var conflict *CheckoutConflictError
			if !errors.As(err, &conflict) || len(conflict.Conflicts) != 1 || conflict.Conflicts[0].Path != c.blocked {
				t.Fatalf("expected %s to block, got %v", c.blocked, err)
			}
			if got := publicSnapshot(t, r.root); !reflect.DeepEqual(got, before) {
				t.Fatal("a refused checkout changed the working tree")
			}
		})
	}
}

// allBytes collects every regular file under root, including .pebble, so a
// test can prove an edit survived somewhere (in place or in recovery).
func allBytes(t *testing.T, root string) []string {
	t.Helper()
	var out []string
	filepath.WalkDir(root, func(p string, d fs.DirEntry, err error) error {
		if err == nil && d.Type().IsRegular() {
			if data, err := os.ReadFile(p); err == nil {
				out = append(out, string(data))
			}
		}
		return nil
	})
	return out
}

func contains(all []string, want string) bool {
	for _, s := range all {
		if s == want {
			return true
		}
	}
	return false
}

// Edits made while a checkout runs are never lost: on a path checkout is not
// changing they stay in place; on a path it is changing the checkout either
// refuses or recovery preserves them.
func TestEditsDuringCheckoutAreNeverLost(t *testing.T) {
	const edit = "typed during the checkout\n"
	stages := []string{"prepare-file", "journal-publish", "retain", "retain-rename", "install", "install-rename", "head"}
	for _, stage := range stages {
		for _, target := range []string{"changed.txt", "same.txt"} {
			t.Run(stage+"/"+target, func(t *testing.T) {
				r := scopeFixture(t)
				fired, written := false, false
				r.fault = func(s, path string) error {
					if s == stage && !fired {
						fired = true
						// The operating system may refuse the edit while
						// Pebble holds the file; then nothing can be lost.
						written = os.WriteFile(filepath.Join(r.root, filepath.FromSlash(target)), []byte(edit), 0644) == nil
					}
					return nil
				}
				err := r.Checkout("other")
				if !fired {
					t.Skipf("stage %s not reached", stage)
				}
				r.fault = nil
				if _, jerr := os.Lstat(r.journalPath()); jerr == nil {
					var aborted *RecoveryAbortedError
					if rerr := r.Recover(context.Background()); rerr != nil && !errors.As(rerr, &aborted) {
						t.Fatalf("recover: %v (checkout: %v)", rerr, err)
					}
				}
				if !written {
					t.Logf("the edit was refused by the operating system at %s", stage)
				} else if target == "same.txt" {
					if read(t, r.root, "same.txt") != edit {
						t.Fatalf("an edit to an unrelated file was not kept in place (checkout: %v)", err)
					}
				} else if !contains(allBytes(t, r.root), edit) {
					t.Fatalf("an edit to a path checkout changes was lost (checkout: %v)", err)
				}
				if _, err := os.Lstat(r.journalPath()); !errors.Is(err, os.ErrNotExist) {
					t.Fatal("journal remains after recovery")
				}
				if _, err := r.Verify(); err != nil {
					t.Fatal(err)
				}
			})
		}
	}
}

// Interrupted at any point after its journal is written, recovery leaves a
// consistent old or new tree and unrelated edits untouched.
func TestInterruptedScopedCheckoutRecoversWithUnrelatedEditsIntact(t *testing.T) {
	probe := scopeFixture(t)
	var stages []string
	seen := map[string]int{}
	probe.fault = func(stage, path string) error {
		seen[stage]++
		stages = append(stages, stage+"#"+string(rune('0'+seen[stage])))
		return nil
	}
	if err := probe.Checkout("other"); err != nil {
		t.Fatal(err)
	}
	for _, point := range stages {
		stage, occurrence, _ := strings.Cut(point, "#")
		t.Run(point, func(t *testing.T) {
			r := scopeFixture(t)
			write(t, r.root, "same.txt", []byte("unrelated unsaved edit\n"))
			write(t, r.root, "notes.txt", []byte("untracked notes\n"))
			count := 0
			r.fault = func(s, path string) error {
				if s == stage {
					count++
					if string(rune('0'+count)) == occurrence {
						return errSimulatedIO
					}
				}
				return nil
			}
			err := r.Checkout("other")
			r.fault = nil
			if err == nil {
				return // a fault after completion; nothing to recover
			}
			if _, jerr := os.Lstat(r.journalPath()); jerr == nil {
				var aborted *RecoveryAbortedError
				if rerr := r.Recover(context.Background()); rerr != nil && !errors.As(rerr, &aborted) {
					t.Fatalf("recover: %v", rerr)
				}
			}
			if read(t, r.root, "same.txt") != "unrelated unsaved edit\n" || read(t, r.root, "notes.txt") != "untracked notes\n" {
				t.Fatal("unrelated work changed by an interrupted checkout")
			}
			head, _ := r.GetHead()
			changed := read(t, r.root, "changed.txt")
			_, addedErr := os.Lstat(filepath.Join(r.root, "dir", "added.txt"))
			_, goneErr := os.Lstat(filepath.Join(r.root, "gone.txt"))
			switch {
			case head == "heads/main" && changed == "main version\n" && addedErr != nil && goneErr == nil:
			case head == "heads/other" && changed == "other version\n" && addedErr == nil && goneErr != nil:
			default:
				t.Fatalf("mixed state after recovery: HEAD %s, changed.txt %q, added %v, gone %v", head, changed, addedErr, goneErr)
			}
			if _, err := r.Verify(); err != nil {
				t.Fatal(err)
			}
		})
	}
}

func TestChangedEntriesSelectsOnlyDifferences(t *testing.T) {
	r := scopeFixture(t)
	main, err := r.TreeEntries()
	if err != nil {
		t.Fatal(err)
	}
	otherID, err := r.GetRef("heads/other")
	if err != nil {
		t.Fatal(err)
	}
	other, err := r.tree(otherID)
	if err != nil {
		t.Fatal(err)
	}
	old, target, paths := changedEntries(main, other)
	if strings.Join(paths, ",") != "changed.txt,dir/added.txt,gone.txt" || len(old) != 2 || len(target) != 2 {
		t.Fatalf("changed: %v old %d target %d", paths, len(old), len(target))
	}
	if _, _, none := changedEntries(main, main); len(none) != 0 {
		t.Fatalf("identical trees reported changes: %v", none)
	}
}
