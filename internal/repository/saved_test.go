package repository

import (
	"bytes"
	"context"
	"crypto/sha256"
	"errors"
	"fmt"
	"io/fs"
	"os"
	"path/filepath"
	"reflect"
	"strings"
	"testing"
)

// fullSnapshot records every file and directory under root, .pebble included
// (except the process guard), with bytes, mode and modification time.
func fullSnapshot(t *testing.T, root string) map[string]string {
	t.Helper()
	out := map[string]string{}
	err := filepath.WalkDir(root, func(p string, d fs.DirEntry, err error) error {
		if err != nil {
			return err
		}
		rel, _ := filepath.Rel(root, p)
		if d.Name() == "worktree.guard" {
			return nil
		}
		if d.IsDir() {
			out[filepath.ToSlash(rel)] = "dir"
			return nil
		}
		info, err := d.Info()
		if err != nil {
			return err
		}
		value := fmt.Sprintf("%v %d %d", info.Mode(), info.Size(), info.ModTime().UnixNano())
		if info.Mode().IsRegular() {
			data, err := os.ReadFile(p)
			if err != nil {
				return err
			}
			value += fmt.Sprintf(" %x", sha256.Sum256(data))
		}
		out[filepath.ToSlash(rel)] = value
		return nil
	})
	if err != nil {
		t.Fatal(err)
	}
	return out
}

var (
	savedBinary = []byte("unsaved binary\x00\xff\x01 edit")
	savedGone   = []byte("edited, but deleted on other\n")
	savedNew    = []byte("my untracked file where other adds one\n")
)

// conflictedFixture is scopeFixture on main with unsaved work on all three
// paths a checkout of "other" changes, plus an unrelated edit to same.txt.
func conflictedFixture(t *testing.T) *Repository {
	t.Helper()
	r := scopeFixture(t)
	write(t, r.root, "changed.txt", savedBinary)
	write(t, r.root, "gone.txt", savedGone)
	write(t, r.root, "dir/added.txt", savedNew)
	write(t, r.root, "same.txt", []byte("unrelated edit\n"))
	return r
}

func onlyRecord(t *testing.T, r *Repository) *SavedEdits {
	t.Helper()
	list, err := r.SavedEditsList()
	if err != nil || len(list) != 1 {
		t.Fatalf("saved edits: %d %v", len(list), err)
	}
	return list[0]
}

func TestSaveAndContinueSurvivesRestartAndRestoresExactBytesOnAnotherBranch(t *testing.T) {
	r := conflictedFixture(t)
	saved, err := r.CheckoutWith(context.Background(), "other", SaveUnsaved)
	if err != nil || saved == nil || !saved.Complete() {
		t.Fatalf("save and continue: %+v %v", saved, err)
	}
	if head, _ := r.GetHead(); head != "heads/other" {
		t.Fatalf("HEAD %s", head)
	}
	if read(t, r.root, "changed.txt") != "other version\n" || read(t, r.root, "dir/added.txt") != "only on other\n" || read(t, r.root, "same.txt") != "unrelated edit\n" {
		t.Fatal("checkout result or unrelated edit wrong")
	}
	if _, err := os.Lstat(filepath.Join(r.root, "gone.txt")); !errors.Is(err, os.ErrNotExist) {
		t.Fatal("gone.txt not removed")
	}

	// A new process sees the same durable record.
	r, err = Open(r.root)
	if err != nil {
		t.Fatal(err)
	}
	rec := onlyRecord(t, r)
	var got []string
	for _, e := range rec.Entries {
		got = append(got, e.Path+":"+e.Kind)
	}
	if want := []string{"changed.txt:file", "dir/added.txt:file", "gone.txt:file"}; !reflect.DeepEqual(got, want) || rec.Branch != "main" || rec.Target != "other" || rec.ID != saved.ID {
		t.Fatalf("record after restart: %v %+v", got, rec)
	}

	// Restore on "other": committed versions there are replaced, gone.txt is absent.
	results, err := r.RestoreSavedEdits(context.Background(), rec.ID, nil, false)
	if err != nil {
		t.Fatalf("restore: %v %+v", err, results)
	}
	for name, want := range map[string][]byte{"changed.txt": savedBinary, "gone.txt": savedGone, "dir/added.txt": savedNew} {
		if data, err := os.ReadFile(filepath.Join(r.root, name)); err != nil || !bytes.Equal(data, want) {
			t.Fatalf("restored %s: %q %v", name, data, err)
		}
	}
	if s := statusOf(t, r); s != " M changed.txt, M dir/added.txt,?? gone.txt, M same.txt" {
		t.Fatalf("status after restore: %s", s)
	}
	// Restoring again changes nothing and the record is unchanged.
	before := fullSnapshot(t, r.root)
	results, err = r.RestoreSavedEdits(context.Background(), rec.ID, nil, false)
	if err != nil {
		t.Fatal(err)
	}
	for _, res := range results {
		if res.Outcome != "already restored" {
			t.Fatalf("second restore: %+v", results)
		}
	}
	if after := fullSnapshot(t, r.root); !reflect.DeepEqual(before, after) {
		t.Fatal("repeated restore wrote something")
	}
}

func TestRefusalPreviewAndListNeverWrite(t *testing.T) {
	r := conflictedFixture(t)
	write(t, r.root, "changed.txt", []byte("my text edit\n"))
	before := fullSnapshot(t, r.root)
	_, err := r.CheckoutWith(context.Background(), "other", RefuseUnsaved)
	var conflict *CheckoutConflictError
	if !errors.As(err, &conflict) || len(conflict.Conflicts) != 3 {
		t.Fatalf("expected the three conflicts: %v", err)
	}
	if after := fullSnapshot(t, r.root); !reflect.DeepEqual(before, after) {
		t.Fatal("a refused (cancelled) checkout wrote something")
	}
	write(t, r.root, "gone.txt", savedBinary) // binary on the preview's other side
	saved, err := r.CheckoutWith(context.Background(), "other", SaveUnsaved)
	if err != nil {
		t.Fatal(err)
	}
	before = fullSnapshot(t, r.root)
	var out strings.Builder
	if _, err = r.SavedEditsList(); err != nil {
		t.Fatal(err)
	}
	if err = r.PreviewSavedEdits(context.Background(), saved.ID, nil, &out); err != nil {
		t.Fatal(err)
	}
	if after := fullSnapshot(t, r.root); !reflect.DeepEqual(before, after) {
		t.Fatal("list or preview wrote something")
	}
	for _, want := range []string{"-main version\n", "+my text edit\n", "binary size=", "+my untracked file where other adds one\n", `"/dev/null"`} {
		if !strings.Contains(out.String(), want) {
			t.Fatalf("preview lacks %q:\n%s", want, out.String())
		}
	}
	out.Reset()
	if err = r.PreviewSavedEdits(context.Background(), saved.ID, []string{"same.txt"}, &out); err == nil {
		t.Fatal("preview of a path that was not saved")
	}
}

func TestRestoreNeverOverwritesNewerWorkAndCanSaveACopy(t *testing.T) {
	r := conflictedFixture(t)
	saved, err := r.CheckoutWith(context.Background(), "other", SaveUnsaved)
	if err != nil {
		t.Fatal(err)
	}
	newer := []byte("newer work made on other\n")
	write(t, r.root, "changed.txt", newer)
	write(t, r.root, "gone.txt", []byte("an untracked file here now\n"))
	before := fullSnapshot(t, r.root)
	results, err := r.RestoreSavedEdits(context.Background(), saved.ID, []string{"changed.txt", "gone.txt"}, false)
	if err == nil {
		t.Fatal("restore over newer work succeeded")
	}
	for _, res := range results {
		if res.Restored || !strings.Contains(res.Outcome, "use --copy") {
			t.Fatalf("outcome: %+v", results)
		}
	}
	if after := fullSnapshot(t, r.root); !reflect.DeepEqual(before, after) {
		t.Fatal("a refused restore wrote something")
	}
	for i, suffix := range []string{"", "-2"} {
		results, err = r.RestoreSavedEdits(context.Background(), saved.ID, []string{"changed.txt"}, true)
		want := "changed.txt.saved-" + saved.ID + suffix
		if err != nil || len(results) != 1 || results[0].Location != want {
			t.Fatalf("copy %d: %+v %v", i, results, err)
		}
		if data, _ := os.ReadFile(filepath.Join(r.root, want)); !bytes.Equal(data, savedBinary) {
			t.Fatalf("copy bytes %q", data)
		}
	}
	if data, _ := os.ReadFile(filepath.Join(r.root, "changed.txt")); !bytes.Equal(data, newer) {
		t.Fatal("newer work was overwritten")
	}
}

func TestDiscardAndContinueDeletesOnlyTheSetAsideWork(t *testing.T) {
	r := conflictedFixture(t)
	saved, err := r.CheckoutWith(context.Background(), "other", DiscardUnsaved)
	if err != nil || saved != nil {
		t.Fatalf("discard: %+v %v", saved, err)
	}
	if list, err := r.SavedEditsList(); err != nil || len(list) != 0 {
		t.Fatalf("discarded work kept: %d %v", len(list), err)
	}
	if read(t, r.root, "changed.txt") != "other version\n" || read(t, r.root, "same.txt") != "unrelated edit\n" {
		t.Fatal("discard result wrong")
	}
}

func TestFailedSaveLeavesTheWorkingTreeAsItWas(t *testing.T) {
	r := conflictedFixture(t)
	before := publicSnapshot(t, r.root)
	r.fault = func(stage, path string) error {
		if stage == "save-move" && path == "dir/added.txt" {
			return errSimulatedIO
		}
		return nil
	}
	saved, err := r.CheckoutWith(context.Background(), "other", SaveUnsaved)
	r.fault = nil
	if !errors.Is(err, errSimulatedIO) || saved != nil || !strings.Contains(err.Error(), "nothing was changed") {
		t.Fatalf("failed save: %+v %v", saved, err)
	}
	// Same names, bytes and filesystem identities: changed.txt went back.
	assertPublicSnapshot(t, r.root, before)
	if head, _ := r.GetHead(); head != "heads/main" {
		t.Fatalf("HEAD %s", head)
	}
	if list, _ := r.SavedEditsList(); len(list) != 0 {
		t.Fatal("record left after a full put-back")
	}
}

func TestNewWorkDuringSaveStopsTheCheckoutWithoutLoss(t *testing.T) {
	r := conflictedFixture(t)
	r.fault = func(stage, path string) error {
		if stage == "save-complete" {
			write(t, r.root, "changed.txt", []byte("typed while saving\n"))
		}
		return nil
	}
	saved, err := r.CheckoutWith(context.Background(), "other", SaveUnsaved)
	r.fault = nil
	var conflict *CheckoutConflictError
	if !errors.As(err, &conflict) || saved == nil {
		t.Fatalf("expected a stop with the record kept: %+v %v", saved, err)
	}
	if head, _ := r.GetHead(); head != "heads/main" {
		t.Fatalf("HEAD %s", head)
	}
	if read(t, r.root, "changed.txt") != "typed while saving\n" || read(t, r.root, "gone.txt") != string(savedGone) || read(t, r.root, "dir/added.txt") != string(savedNew) {
		t.Fatal("new work lost or other paths not put back")
	}
	// The displaced original is still saved, exactly.
	results, err := r.RestoreSavedEdits(context.Background(), saved.ID, []string{"changed.txt"}, true)
	if err != nil {
		t.Fatal(err)
	}
	if data, _ := os.ReadFile(filepath.Join(r.root, results[0].Location)); !bytes.Equal(data, savedBinary) {
		t.Fatalf("saved bytes %q", data)
	}
}

func TestInterruptedCheckoutAfterSaveRecoversAndKeepsTheRecord(t *testing.T) {
	r := conflictedFixture(t)
	r.fault = func(stage, path string) error {
		if stage == "install" {
			return errSimulatedIO
		}
		return nil
	}
	saved, err := r.CheckoutWith(context.Background(), "other", SaveUnsaved)
	r.fault = nil
	if err == nil || saved == nil {
		t.Fatalf("expected an interrupted checkout with its record: %v", err)
	}
	r, err = Open(r.root)
	if err != nil {
		t.Fatal(err)
	}
	if err = r.Recover(context.Background()); err != nil {
		t.Fatal(err)
	}
	head, _ := r.GetHead()
	if head == "heads/other" && read(t, r.root, "changed.txt") != "other version\n" || head != "heads/other" && head != "heads/main" {
		t.Fatalf("after recovery: %s", head)
	}
	if read(t, r.root, "same.txt") != "unrelated edit\n" {
		t.Fatal("unrelated edit lost")
	}
	rec := onlyRecord(t, r)
	if !rec.Complete() || len(rec.Entries) != 3 {
		t.Fatalf("record after recovery: %+v", rec)
	}
	results, err := r.RestoreSavedEdits(context.Background(), rec.ID, []string{"changed.txt"}, true)
	if err != nil {
		t.Fatal(err)
	}
	if data, _ := os.ReadFile(filepath.Join(r.root, results[0].Location)); !bytes.Equal(data, savedBinary) {
		t.Fatalf("saved bytes %q", data)
	}
}
