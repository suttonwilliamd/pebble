package issues

import (
	"errors"
	"os"
	"path/filepath"
	"sort"
	"strings"
	"sync"
	"testing"
)

// repoDir returns a directory that looks like a repository root: issues are
// only ever stored inside an existing .pebble directory.
func repoDir(t *testing.T) string {
	t.Helper()
	root := t.TempDir()
	if err := os.Mkdir(filepath.Join(root, ".pebble"), 0700); err != nil {
		t.Fatal(err)
	}
	return root
}

func TestCreatedIssuesKeepNumbersAndContentAcrossReopen(t *testing.T) {
	root := repoDir(t)
	s := Open(root)
	if list, err := s.List(); err != nil || len(list) != 0 {
		t.Fatalf("empty store: %v %v", list, err)
	}
	if _, err := os.Lstat(filepath.Join(root, ".pebble", "issues")); !errors.Is(err, os.ErrNotExist) {
		t.Fatalf("reading created the store directory: %v", err)
	}
	first, err := s.Create("  Crash on start  ", "Steps:\r\n1. run\n\n", "Ada")
	if err != nil {
		t.Fatal(err)
	}
	second, err := s.Create("Second", "", "")
	if err != nil {
		t.Fatal(err)
	}
	if first.Number != 1 || second.Number != 2 || first.Title != "Crash on start" || first.Body != "Steps:\n1. run" || first.State != StateOpen || first.Author != "Ada" {
		t.Fatalf("created: %+v %+v", first, second)
	}

	reopened := Open(root) // a new process sees the same issues
	got, err := reopened.Get(1)
	if err != nil || got.Title != first.Title || got.Body != first.Body || got.Number != 1 || !got.Created.Equal(first.Created) || got.Revision != 1 || len(got.Events) != 1 || got.Events[0].Kind != "opened" {
		t.Fatalf("after reopen: %+v %v", got, err)
	}
	third, err := reopened.Create("Third", "x", "")
	if err != nil || third.Number != 3 {
		t.Fatalf("numbering after reopen: %+v %v", third, err)
	}
	list, err := reopened.List()
	if err != nil || len(list) != 3 || list[0].Number != 3 || list[2].Number != 1 {
		t.Fatalf("list order: %v %v", list, err)
	}
	for _, n := range []int{0, -1, 4, MaxNumber + 1} {
		if _, err := reopened.Get(n); !errors.Is(err, ErrNotFound) {
			t.Fatalf("Get(%d): %v", n, err)
		}
	}
	// Only published documents and the lock file remain; no temporaries.
	entries, err := os.ReadDir(filepath.Join(root, ".pebble", "issues"))
	if err != nil {
		t.Fatal(err)
	}
	var names []string
	for _, e := range entries {
		names = append(names, e.Name())
	}
	sort.Strings(names)
	if strings.Join(names, ",") != "1.json,2.json,3.json,lock" {
		t.Fatalf("store contents: %v", names)
	}
}

func TestConcurrentWritersNeverShareANumber(t *testing.T) {
	root := repoDir(t)
	stores := []*Store{Open(root), Open(root)} // separate locks, as in two processes
	const each = 15
	var wg sync.WaitGroup
	numbers := make(chan int, 2*each)
	for _, s := range stores {
		for i := 0; i < each; i++ {
			wg.Add(1)
			go func(s *Store) {
				defer wg.Done()
				issue, err := s.Create("concurrent", "", "")
				if err != nil {
					t.Error(err)
					return
				}
				numbers <- issue.Number
			}(s)
		}
	}
	wg.Wait()
	close(numbers)
	seen := map[int]bool{}
	for n := range numbers {
		if seen[n] {
			t.Fatalf("number %d assigned twice", n)
		}
		seen[n] = true
	}
	for n := 1; n <= 2*each; n++ {
		if !seen[n] {
			t.Fatalf("numbers are not contiguous: missing %d of %v", n, seen)
		}
	}
}

func TestCreateRejectsInvalidInputAndWritesNothing(t *testing.T) {
	root := repoDir(t)
	s := Open(root)
	for _, c := range []struct{ title, body string }{
		{"", "body"}, {"   ", ""}, {strings.Repeat("x", MaxTitle+1), ""}, {"two\nlines", ""}, {"bell\a", ""},
		{"\xff", ""}, {"ok", "\x00"}, {"ok", "\xfe"}, {"ok", strings.Repeat("y", MaxBody+1)},
	} {
		var invalidErr *InvalidError
		if _, err := s.Create(c.title, c.body, ""); !errors.As(err, &invalidErr) {
			t.Fatalf("Create(%q, %d bytes): %v", c.title, len(c.body), err)
		}
	}
	if _, err := os.Lstat(filepath.Join(root, ".pebble", "issues")); !errors.Is(err, os.ErrNotExist) {
		t.Fatalf("rejected input created the store: %v", err)
	}
	if issue, err := s.Create(strings.Repeat("é", MaxTitle), "tab\tand\nnewline", ""); err != nil || issue.Number != 1 {
		t.Fatalf("boundary input: %v", err)
	}
}

func TestStoreNeverCreatesRepositoryMetadataDirectory(t *testing.T) {
	root := t.TempDir() // no .pebble
	if _, err := Open(root).Create("x", "", ""); err == nil {
		t.Fatal("created an issue outside a repository")
	}
	if _, err := os.Lstat(filepath.Join(root, ".pebble")); !errors.Is(err, os.ErrNotExist) {
		t.Fatalf(".pebble was created: %v", err)
	}
}

func TestDamagedDocumentsAreReportedNotGuessed(t *testing.T) {
	root := repoDir(t)
	s := Open(root)
	if _, err := s.Create("good", "", ""); err != nil {
		t.Fatal(err)
	}
	path := filepath.Join(root, ".pebble", "issues", "1.json")
	original, err := os.ReadFile(path)
	if err != nil {
		t.Fatal(err)
	}
	for name, data := range map[string]string{
		"truncated":       string(original[:len(original)/2]),
		"wrong number":    strings.Replace(string(original), `"number": 1`, `"number": 7`, 1),
		"unknown field":   strings.Replace(string(original), `"title"`, `"extra": 1, "title"`, 1),
		"unknown state":   strings.Replace(string(original), `"state": "open"`, `"state": "merged"`, 1),
		"trailing data":   string(original) + "{}",
		"control in body": strings.Replace(string(original), `"body": ""`, `"body": "\u0007"`, 1),
	} {
		if err := os.WriteFile(path, []byte(data), 0600); err != nil {
			t.Fatal(err)
		}
		if _, err := s.Get(1); err == nil || errors.Is(err, ErrNotFound) {
			t.Fatalf("%s: accepted damaged document: %v", name, err)
		}
		if _, err := s.List(); err == nil {
			t.Fatalf("%s: list accepted damaged document", name)
		}
	}
	// Stray names are not issues.
	if err := os.WriteFile(path, original, 0600); err != nil {
		t.Fatal(err)
	}
	for _, name := range []string{"01.json", "0.json", "x.json", "1.json.bak", ".tmp-123", "1234567890.json"} {
		if err := os.WriteFile(filepath.Join(root, ".pebble", "issues", name), []byte("{}"), 0600); err != nil {
			t.Fatal(err)
		}
	}
	if list, err := s.List(); err != nil || len(list) != 1 {
		t.Fatalf("stray files: %v %v", list, err)
	}
	if next, err := s.Create("next", "", ""); err != nil || next.Number != 2 {
		t.Fatalf("next number with stray files: %+v %v", next, err)
	}
}

func kinds(i Issue) string {
	var out []string
	for _, e := range i.Events {
		out = append(out, e.Kind)
	}
	return strings.Join(out, ",")
}

func TestEditsAndStateChangesPersistWithTheirHistory(t *testing.T) {
	root := repoDir(t)
	s := Open(root)
	issue, err := s.Create("Original", "first text", "")
	if err != nil {
		t.Fatal(err)
	}
	if issue, err = s.Edit(1, issue.Revision, "  Renamed  ", "second text\r\n"); err != nil || issue.Title != "Renamed" || issue.Body != "second text" || issue.Revision != 2 {
		t.Fatalf("edit: %+v %v", issue, err)
	}
	if issue, err = s.SetState(1, issue.Revision, StateClosed); err != nil || issue.State != StateClosed || issue.Revision != 3 {
		t.Fatalf("close: %+v %v", issue, err)
	}

	reopened := Open(root)
	got, err := reopened.Get(1)
	if err != nil || got.Title != "Renamed" || got.Body != "second text" || got.State != StateClosed || got.Revision != 3 || kinds(got) != "opened,edited,closed" || !got.Updated.Equal(got.Events[2].At) {
		t.Fatalf("after reopen: %+v %v", got, err)
	}
	if got, err = reopened.SetState(1, got.Revision, StateOpen); err != nil || got.State != StateOpen || kinds(got) != "opened,edited,closed,reopened" {
		t.Fatalf("reopen: %+v %v", got, err)
	}
	if final, err := Open(root).Get(1); err != nil || final.State != StateOpen || final.Revision != 4 {
		t.Fatalf("final: %+v %v", final, err)
	}
}

func TestStaleChangesAreRefusedAndRepeatsAreHarmless(t *testing.T) {
	root := repoDir(t)
	s := Open(root)
	issue, err := s.Create("Title", "body", "")
	if err != nil {
		t.Fatal(err)
	}
	stale := issue.Revision
	if _, err = s.Edit(1, stale, "Newer title", "body"); err != nil {
		t.Fatal(err)
	}
	// A second tab, opened before that edit, must not overwrite it.
	if _, err = s.Edit(1, stale, "Older tab", "body"); !errors.Is(err, ErrConflict) {
		t.Fatalf("stale edit: %v", err)
	}
	if _, err = s.SetState(1, stale, StateClosed); !errors.Is(err, ErrConflict) {
		t.Fatalf("stale close: %v", err)
	}
	current, _ := s.Get(1)
	if current.Title != "Newer title" || current.State != StateOpen {
		t.Fatalf("stale change applied: %+v", current)
	}
	// Repeating a change that already happened is not an error and records nothing.
	closed, err := s.SetState(1, current.Revision, StateClosed)
	if err != nil {
		t.Fatal(err)
	}
	again, err := s.SetState(1, current.Revision, StateClosed) // double-click, stale revision
	if err != nil || again.Revision != closed.Revision || kinds(again) != "opened,edited,closed" {
		t.Fatalf("repeated close: %+v %v", again, err)
	}
	same, err := s.Edit(1, stale, "Newer title", "body") // unchanged text
	if err != nil || same.Revision != closed.Revision {
		t.Fatalf("no-op edit: %+v %v", same, err)
	}
	var invalidErr *InvalidError
	if _, err = s.Edit(1, closed.Revision, "", "x"); !errors.As(err, &invalidErr) {
		t.Fatalf("empty title edit: %v", err)
	}
	if _, err = s.SetState(1, closed.Revision, "merged"); !errors.As(err, &invalidErr) {
		t.Fatalf("unknown state: %v", err)
	}
	if final, _ := s.Get(1); final.Revision != closed.Revision || final.Title != "Newer title" {
		t.Fatalf("refused changes altered the issue: %+v", final)
	}
}

func TestChangingMissingIssuesCreatesNothing(t *testing.T) {
	root := repoDir(t)
	s := Open(root)
	if _, err := s.SetState(1, 1, StateClosed); !errors.Is(err, ErrNotFound) {
		t.Fatalf("close on empty store: %v", err)
	}
	if _, err := s.Edit(3, 1, "x", ""); !errors.Is(err, ErrNotFound) {
		t.Fatalf("edit on empty store: %v", err)
	}
	if _, err := os.Lstat(filepath.Join(root, ".pebble", "issues")); !errors.Is(err, os.ErrNotExist) {
		t.Fatalf("a refused change created the store: %v", err)
	}
	if _, err := s.Create("one", "", ""); err != nil {
		t.Fatal(err)
	}
	for _, n := range []int{0, 2, MaxNumber + 1} {
		if _, err := s.SetState(n, 1, StateClosed); !errors.Is(err, ErrNotFound) {
			t.Fatalf("close #%d: %v", n, err)
		}
	}
}

func fakeCommit(b byte) string {
	return "pv2:commit:sha256:" + strings.Repeat(string("0123456789abcdef"[b%16]), 64)
}

func TestLinkedCommitsPersistAndAreValidated(t *testing.T) {
	root := repoDir(t)
	s := Open(root)
	issue, err := s.Create("Needs a fix", "", "")
	if err != nil {
		t.Fatal(err)
	}
	fix, other := fakeCommit(1), fakeCommit(2)
	if issue, err = s.Link(1, issue.Revision, fix); err != nil || len(issue.Commits) != 1 || issue.Commits[0] != fix {
		t.Fatalf("link: %+v %v", issue, err)
	}
	again, err := s.Link(1, 1, fix) // already linked, from a stale page
	if err != nil || again.Revision != issue.Revision {
		t.Fatalf("repeated link: %+v %v", again, err)
	}
	if issue, err = s.Link(1, issue.Revision, other); err != nil || strings.Join(issue.Commits, ",") != fix+","+other {
		t.Fatalf("second link: %+v %v", issue, err)
	}
	if issue, err = s.Unlink(1, issue.Revision, fix); err != nil || strings.Join(issue.Commits, ",") != other {
		t.Fatalf("unlink: %+v %v", issue, err)
	}
	if same, err := s.Unlink(1, 1, fix); err != nil || same.Revision != issue.Revision {
		t.Fatalf("repeated unlink: %+v %v", same, err)
	}
	if issue, err = s.SetState(1, issue.Revision, StateClosed); err != nil {
		t.Fatal(err)
	}
	got, err := Open(root).Get(1)
	if err != nil || strings.Join(got.Commits, ",") != other || got.State != StateClosed || kinds(got) != "opened,linked,linked,unlinked,closed" || got.Events[1].Commit != fix || got.Events[3].Commit != fix {
		t.Fatalf("after reopen: %+v %v", got, err)
	}
	var invalidErr *InvalidError
	for _, bad := range []string{"", "HEAD", "main", "pv2:tree:sha256:" + strings.Repeat("a", 64), strings.ToUpper(fakeCommit(3)), fakeCommit(3)[:40], fakeCommit(3) + " "} {
		if _, err := s.Link(1, got.Revision, bad); !errors.As(err, &invalidErr) {
			t.Fatalf("Link(%q): %v", bad, err)
		}
	}
	for i := len(got.Commits); i < MaxCommits; i++ {
		id := "pv2:commit:sha256:" + strings.Repeat("0", 60) + strings.Repeat(string("0123456789abcdef"[i%16]), 2) + strings.Repeat(string("0123456789abcdef"[i/16]), 2)
		if got, err = s.Link(1, got.Revision, id); err != nil {
			t.Fatalf("link %d: %v", i, err)
		}
	}
	if _, err = s.Link(1, got.Revision, fakeCommit(9)); !errors.As(err, &invalidErr) {
		t.Fatalf("link beyond the limit: %v", err)
	}
}
