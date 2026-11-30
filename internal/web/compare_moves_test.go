package web

import (
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"regexp"
	"strings"
	"testing"

	"github.com/suttonwilliamd/pebble/internal/repository"
	"github.com/suttonwilliamd/pebble/internal/storev2"
)

func newMovesFixture(t *testing.T) (*fixture, storev2.ID, storev2.ID) {
	t.Helper()
	root := filepath.Join(t.TempDir(), "moves-repo")
	if err := os.Mkdir(root, 0755); err != nil {
		t.Fatal(err)
	}
	r, err := repository.Init(root)
	if err != nil {
		t.Fatal(err)
	}
	blob := make([]byte, 3000)
	for i := range blob {
		blob[i] = byte(i * 13)
	}
	put(t, root, "a/one.txt", []byte("alpha\n"))
	put(t, root, "b.bin", blob)
	put(t, root, "dup1.txt", []byte("same\n"))
	put(t, root, "dup2.txt", []byte("same\n"))
	put(t, root, "keep.txt", []byte("k\n"))
	put(t, root, "c.txt", []byte("gamma\n"))
	before := commitAll(t, r, "before moves")
	remove := func(name string) {
		if err := os.Remove(filepath.Join(root, filepath.FromSlash(name))); err != nil {
			t.Fatal(err)
		}
	}
	remove("a/one.txt")
	put(t, root, "z/one-moved.txt", []byte("alpha\n")) // unique move
	remove("b.bin")
	put(t, root, "bin/b.bin", blob) // unique binary move
	remove("dup1.txt")
	remove("dup2.txt")
	put(t, root, "dup3.txt", []byte("same\n")) // ambiguous: two removed, one added
	put(t, root, "keep.txt", []byte("kept\n")) // modified
	remove("c.txt")
	put(t, root, "c2.txt", []byte("gamma 2\n")) // renamed and edited: not a move
	after := commitAll(t, r, "after moves")
	repo, handler := serve(t, root)
	return &fixture{t: t, root: root, repo: repo, handler: handler}, before, after
}

var diffEntry = regexp.MustCompile(`<li><span class="st st-([a-z]+)">[a-z]+</span> <a href="#f\d+">([^<]+)</a> <span class="meta">([^<]*)</span></li>`)

func entries(t *testing.T, f *fixture, target string) (string, string) {
	t.Helper()
	body, _ := f.get(target, http.StatusOK)
	var out []string
	for _, m := range diffEntry.FindAllStringSubmatch(body, -1) {
		item := m[1] + " " + strings.ReplaceAll(m[2], "&gt;", ">")
		if strings.Contains(m[3], "ambiguous move") {
			item += " (ambiguous)"
		}
		out = append(out, item)
	}
	return strings.Join(out, "; "), body
}

func TestCompareReportsUniqueMovesAndFlagsAmbiguousOnes(t *testing.T) {
	f, before, after := newMovesFixture(t)
	q := url.QueryEscape
	list, body := entries(t, f, "/compare?base="+q(before.String())+"&head="+q(after.String()))
	want := "moved b.bin → bin/b.bin; deleted c.txt; added c2.txt; deleted dup1.txt (ambiguous); deleted dup2.txt (ambiguous); added dup3.txt (ambiguous); modified keep.txt; moved a/one.txt → z/one-moved.txt"
	if list != want {
		t.Fatalf("entries:\n%s\nwant\n%s", list, want)
	}
	for _, s := range []string{
		"8 changed files</strong>: 2 added, 1 modified, 3 deleted, 2 moved.",
		"Moved with identical bytes.",
		"Ambiguous move.</strong> The same bytes were also removed or added at: <code>dup1.txt</code>, <code>dup2.txt</code>.",
		"Ambiguous move.</strong> The same bytes were also removed or added at: <code>dup2.txt</code>, <code>dup3.txt</code>.",
		`href="/file?path=a%2Fone.txt&amp;rev=` + q(before.String()) + `">old</a>`,
		`href="/file?path=z%2Fone-moved.txt&amp;rev=` + q(after.String()) + `">new</a>`,
	} {
		if !strings.Contains(body, s) {
			t.Fatalf("missing %q", s)
		}
	}
	// A move shows both sides' size and hash, and no line diff.
	section := body[strings.Index(body, "a/one.txt → z/one-moved.txt</span>"):]
	section = section[:strings.Index(section, "</section>")]
	if strings.Contains(section, `class="diff"`) || strings.Count(section, "6 bytes") != 2 {
		t.Fatalf("move section:\n%s", section)
	}
	// The renamed-and-edited file is a real diff of two separate files.
	if !strings.Contains(body, "gamma 2") {
		t.Fatal("edited rename lost its content")
	}

	// Reversed, the same moves go the other way.
	if list, _ = entries(t, f, "/compare?base="+q(after.String())+"&head="+q(before.String())); !strings.Contains(list, "moved bin/b.bin → b.bin") || !strings.Contains(list, "moved z/one-moved.txt → a/one.txt") || !strings.Contains(list, "added dup1.txt (ambiguous)") {
		t.Fatalf("reverse: %s", list)
	}
	// Filtering by either path of a move shows that move.
	for _, path := range []string{"a/one.txt", "z/one-moved.txt"} {
		body, _ := f.get("/compare?base="+q(before.String())+"&head="+q(after.String())+"&path="+q(path), http.StatusOK)
		if !strings.Contains(body, "Moved with identical bytes.") || strings.Contains(body, "keep.txt") {
			t.Fatalf("path=%s did not show only the move", path)
		}
	}
	// The commit page uses the same comparison.
	if list, _ = entries(t, f, "/commit?rev="+q(after.String())); list != want {
		t.Fatalf("commit page entries: %s", list)
	}
	// No moves between identical revisions; existing add/delete reporting is unchanged.
	f.contains("/compare?base="+q(after.String())+"&head="+q(after.String()), "No differences")
}
