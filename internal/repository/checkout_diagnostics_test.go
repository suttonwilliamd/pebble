package repository

import (
	"context"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"reflect"
	"strings"
	"testing"
)

var errSimulatedIO = errors.New("simulated I/O error")

// diagnosticFixture is on main ("after") with a "before" branch whose checkout
// replaces, recreates and removes files and removes a directory.
func diagnosticFixture(t *testing.T) *Repository {
	t.Helper()
	r, err := Init(t.TempDir())
	if err != nil {
		t.Fatal(err)
	}
	write(t, r.root, "dir/a.txt", []byte("old a\n"))
	write(t, r.root, "b.bin", []byte{0, 1, 2, 3})
	write(t, r.root, "gone.txt", []byte("only before\n"))
	committed(t, r, "before")
	if err = r.CreateBranch("before"); err != nil {
		t.Fatal(err)
	}
	write(t, r.root, "dir/a.txt", []byte("new a\n"))
	if err = os.Remove(r.root + "/gone.txt"); err != nil {
		t.Fatal(err)
	}
	write(t, r.root, "new/c.txt", []byte("only after\n"))
	committed(t, r, "after")
	return r
}

// contentSnapshot maps each working path (outside .pebble) to its type and
// bytes, comparable across repositories (unlike publicSnapshot's identities).
func contentSnapshot(t *testing.T, root string) map[string]string {
	t.Helper()
	out := map[string]string{}
	for name := range publicSnapshot(t, root) {
		p := filepath.Join(root, name)
		info, err := os.Lstat(p)
		if err != nil {
			t.Fatal(err)
		}
		switch {
		case info.IsDir():
			out[filepath.ToSlash(name)] = "dir"
		case info.Mode().IsRegular():
			data, err := os.ReadFile(p)
			if err != nil {
				t.Fatal(err)
			}
			out[filepath.ToSlash(name)] = "file:" + string(data)
		default:
			out[filepath.ToSlash(name)] = "other:" + info.Mode().String()
		}
	}
	return out
}

// copyRepository copies a whole repository (working files and .pebble) into a
// new temporary directory and opens the copy, which is much faster than
// building the same history again for every fault point.
func copyRepository(t *testing.T, source string) *Repository {
	t.Helper()
	root := t.TempDir()
	err := filepath.WalkDir(source, func(p string, d os.DirEntry, err error) error {
		if err != nil {
			return err
		}
		rel, err := filepath.Rel(source, p)
		if err != nil || rel == "." {
			return err
		}
		target := filepath.Join(root, rel)
		if d.IsDir() {
			return os.Mkdir(target, 0755)
		}
		data, err := os.ReadFile(p)
		if err != nil {
			return err
		}
		return os.WriteFile(target, data, 0644)
	})
	if err != nil {
		t.Fatal(err)
	}
	r, err := OpenExact(root)
	if err != nil {
		t.Fatal(err)
	}
	return r
}

type faultPoint struct {
	stage, path string
	occurrence  int
}

// Every fault point a checkout passes through gets a simulated I/O error in a
// fresh disposable repository. The error must say which step failed, and the
// repository must either be untouched (no journal) or recoverable to exactly
// the old or the new state.
func TestCheckoutFaultsExplainTheStepAndStayRecoverable(t *testing.T) {
	template := diagnosticFixture(t)
	probe := copyRepository(t, template.root)
	oldContent := contentSnapshot(t, probe.root)
	var points []faultPoint
	seen := map[string]int{}
	// Staging paths are random per repository, so a fault point is a stage and
	// its occurrence count; the path only names the subtest.
	probe.fault = func(stage, path string) error {
		seen[stage]++
		points = append(points, faultPoint{stage, strings.TrimPrefix(path, probe.root), seen[stage]})
		return nil
	}
	if err := probe.Checkout("before"); err != nil {
		t.Fatal(err)
	}
	newContent := contentSnapshot(t, probe.root)
	if len(points) < 10 {
		t.Fatalf("too few fault points recorded: %d", len(points))
	}
	clean, recovered, completed := 0, 0, 0
	for _, point := range points {
		name := fmt.Sprintf("%s#%d@%s", point.stage, point.occurrence, point.path)
		t.Run(name, func(t *testing.T) {
			r := copyRepository(t, template.root)
			oldState := publicSnapshot(t, r.root) // includes file identities
			count := 0
			r.fault = func(stage, path string) error {
				if stage == point.stage {
					count++
					if count == point.occurrence {
						return errSimulatedIO
					}
				}
				return nil
			}
			err := r.Checkout("before")
			if err == nil {
				t.Fatalf("the simulated error at %s was not reported", point.stage)
			}
			message := err.Error()
			if !errors.Is(err, errSimulatedIO) {
				t.Fatalf("the I/O error was lost: %v", err)
			}
			if !strings.HasPrefix(message, "checkout before: ") || !strings.Contains(message, " while ") {
				t.Fatalf("error does not say which operation failed: %q", message)
			}
			r.fault = nil
			_, journalErr := os.Lstat(r.journalPath())
			var operation *OperationError
			if !errors.As(err, &operation) {
				t.Fatalf("not an OperationError: %T", err)
			}
			if operation.Completed {
				// The journal was already retired: the checkout must be complete.
				completed++
				if !strings.Contains(message, "the change itself completed") || !errors.Is(journalErr, os.ErrNotExist) {
					t.Fatalf("completed checkout misreported: %q", message)
				}
				if head, _ := r.GetHead(); head != "heads/before" || !reflect.DeepEqual(contentSnapshot(t, r.root), newContent) {
					t.Fatalf("reported complete, but HEAD is %s or files differ", head)
				}
			} else if errors.Is(journalErr, os.ErrNotExist) {
				clean++
				if !strings.Contains(message, "no working files were changed") {
					t.Fatalf("clean failure does not say the working tree is untouched: %q", message)
				}
				if got := publicSnapshot(t, r.root); !reflect.DeepEqual(got, oldState) {
					t.Fatalf("clean failure changed working files")
				}
				if head, _ := r.GetHead(); head != "heads/main" {
					t.Fatalf("clean failure moved HEAD to %s", head)
				}
			} else {
				recovered++
				if !strings.Contains(message, "pebble recover") {
					t.Fatalf("interrupted checkout does not point to recovery: %q", message)
				}
				recoveryErr := r.Recover(context.Background())
				var aborted *RecoveryAbortedError
				if recoveryErr != nil && !errors.As(recoveryErr, &aborted) {
					t.Fatalf("recover: %v", recoveryErr)
				}
				if _, err := os.Lstat(r.journalPath()); !errors.Is(err, os.ErrNotExist) {
					t.Fatalf("journal still present after recover: %v", err)
				}
				head, _ := r.GetHead()
				got := contentSnapshot(t, r.root)
				switch {
				case head == "heads/main" && reflect.DeepEqual(got, oldContent):
				case head == "heads/before" && reflect.DeepEqual(got, newContent):
				default:
					t.Fatalf("recovery left HEAD %s with a mixed working tree:\n%v", head, got)
				}
			}
			if _, err := r.Verify(); err != nil {
				t.Fatalf("repository does not verify: %v", err)
			}
		})
	}
	t.Logf("%d fault points: %d clean failures, %d recovered by pebble recover, %d completed with only journal cleanup failing", len(points), clean, recovered, completed)
}
