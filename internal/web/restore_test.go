package web

import (
	"context"
	"crypto/sha256"
	"io/fs"
	"net/http"
	"net/http/httptest"
	"net/url"
	"os"
	"path/filepath"
	"regexp"
	"sort"
	"strings"
	"testing"
)

var fingerprintPattern = regexp.MustCompile(`name="fingerprint" value="([0-9a-f]{64})"`)

// working maps each working file outside .pebble to the hash of its bytes.
func working(t *testing.T, root string) map[string][32]byte {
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

func difference(before, after map[string][32]byte) string {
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

func (w *writer) fingerprint(target string) string {
	w.t.Helper()
	body, _ := w.get(target, http.StatusOK)
	m := fingerprintPattern.FindStringSubmatch(body)
	if m == nil {
		w.t.Fatalf("no confirmation form on %s:\n%s", target, body)
	}
	return m[1]
}

func TestRestorePreviewChangesNothingUntilConfirmed(t *testing.T) {
	f := newFixture(t)
	first := f.first.String()
	q := url.QueryEscape
	// Read-only viewers never offer or perform restores.
	f.get("/restore?rev="+q(first)+"&path=src", http.StatusForbidden)
	if body, _ := f.get("/file?path=src/main.go", http.StatusOK); strings.Contains(body, "/restore") {
		t.Fatal("read-only file page offers a restore")
	}
	rec := httptest.NewRecorder()
	f.handler.ServeHTTP(rec, localPost("/restore", url.Values{"rev": {first}, "path": {"src"}}))
	if rec.Code != http.StatusMethodNotAllowed {
		t.Fatalf("read-only POST /restore: %d", rec.Code)
	}

	w := f.writable(t)
	w.contains("/file?path=src/main.go", `href="/restore?path=src%2Fmain.go&amp;rev=`+q(w.second.String())+`"`)
	w.contains("/tree?path=src", "Restore this directory…")
	w.contains("/", "Restore all files…")

	// Working edits: a dirty tracked file and a missing tracked file.
	put(t, w.root, "src/main.go", []byte("package main\n\n// my uncommitted edit\n"))
	if err := os.Remove(filepath.Join(w.root, "README.md")); err != nil {
		t.Fatal(err)
	}
	parent := filepath.Dir(w.root)
	before := capture(t, parent)
	target := "/restore?rev=" + q(first) + "&path=src"
	page := w.contains(target, "Restore preview:", "replace</span> src/main.go", "Restore 1 file", "my uncommitted edit", "old line", "Nothing has been changed yet")
	if strings.Contains(page, "README.md") || strings.Contains(page, "Type changed") {
		t.Fatal("preview of src lists a path outside the selection")
	}
	fp := w.fingerprint(target)
	sameState(t, before, capture(t, parent)) // previewing wrote nothing, not even metadata

	// A forged or stale confirmation restores nothing.
	w.post("/restore", http.StatusConflict, "rev", first, "path", "src", "fingerprint", strings.Repeat("0", 64))
	put(t, w.root, "src/main.go", []byte("package main\n\n// edited again after the preview\n"))
	stale := w.post("/restore", http.StatusConflict, "rev", first, "path", "src", "fingerprint", fp)
	if !strings.Contains(stale.Body.String(), "changed after the preview") || !strings.Contains(stale.Body.String(), "edited again after the preview") {
		t.Fatalf("stale confirmation page:\n%s", stale.Body)
	}
	if data, _ := os.ReadFile(filepath.Join(w.root, "src", "main.go")); !strings.Contains(string(data), "edited again") {
		t.Fatal("a stale confirmation restored the file")
	}
	// The local-write checks apply to restores too.
	foreign := localPost("/restore", url.Values{"token": {w.token}, "rev": {first}, "path": {"src"}, "fingerprint": {w.fingerprint(target)}})
	foreign.Header.Set("Origin", "http://evil.example")
	if rec := w.send(foreign); rec.Code != http.StatusForbidden {
		t.Fatalf("cross-origin restore: %d", rec.Code)
	}
	if rec := w.send(localPost("/restore", url.Values{"rev": {first}, "path": {"src"}, "fingerprint": {w.fingerprint(target)}})); rec.Code != http.StatusForbidden {
		t.Fatalf("restore without the form token: %d", rec.Code)
	}

	// Confirming the current preview changes exactly the previewed paths.
	workBefore := working(t, w.root)
	headBefore, refsBefore, err := w.repo.BrowseState(context.Background())
	if err != nil {
		t.Fatal(err)
	}
	done := w.post("/restore", http.StatusOK, "rev", first, "path", "src", "fingerprint", w.fingerprint(target))
	if !strings.Contains(done.Body.String(), "1 file restored and verified") {
		t.Fatalf("result page:\n%s", done.Body)
	}
	workAfter := working(t, w.root)
	if got := difference(workBefore, workAfter); got != "src/main.go" {
		t.Fatalf("restore changed %q, preview listed only src/main.go", got)
	}
	want := sha256.Sum256([]byte("package main\n\nfunc main() {\n\tprintln(\"old line\")\n}\n"))
	if workAfter["src/main.go"] != want {
		t.Fatal("restored bytes differ from the source commit")
	}
	if _, ok := workAfter["README.md"]; ok {
		t.Fatal("a path outside the selection was restored")
	}
	head, refs, err := w.repo.BrowseState(context.Background())
	if err != nil || head != headBefore || len(refs) != len(refsBefore) || refs[0] != refsBefore[0] || refs[1] != refsBefore[1] {
		t.Fatalf("restore moved HEAD or a branch: %v", err)
	}
	if data, _ := os.ReadFile(filepath.Join(w.root, "untracked-secret.txt")); string(data) != "TOPSECRET-UNTRACKED\n" {
		t.Fatal("untracked file was touched")
	}
	w.contains(target, "Nothing to restore")

	// Whole-tree restore from HEAD brings back the deleted README.md only.
	whole := "/restore?rev=HEAD"
	w.contains(whole, "the whole working tree", "create</span> README.md", "replace</span> src/main.go", "Restore 2 files")
	workBefore = working(t, w.root)
	w.post("/restore", http.StatusOK, "rev", "HEAD", "path", ".", "fingerprint", w.fingerprint(whole))
	if got := difference(workBefore, working(t, w.root)); got != "README.md,src/main.go" {
		t.Fatalf("whole-tree restore changed %q", got)
	}
	if _, err = w.repo.Verify(); err != nil {
		t.Fatal(err)
	}
}

func TestRestorePreviewShowsBlockedUntrackedCollision(t *testing.T) {
	w := newFixture(t).writable(t)
	first := url.QueryEscape(w.first.String())
	// docs/page.html exists only in the first commit; an untracked file with
	// different bytes now occupies that path.
	put(t, w.root, "docs/page.html", []byte("my own untracked page\n"))
	page := w.contains("/restore?rev="+first+"&path=docs/page.html", "blocked</span> docs/page.html", "untracked file with different content", "would be refused")
	if strings.Contains(page, `name="fingerprint"`) {
		t.Fatal("a blocked restore can be confirmed")
	}
	before := working(t, w.root)
	w.post("/restore", http.StatusConflict, "rev", w.first.String(), "path", "docs/page.html", "fingerprint", strings.Repeat("a", 64))
	if got := difference(before, working(t, w.root)); got != "" {
		t.Fatalf("blocked restore changed %q", got)
	}
	for target, status := range map[string]int{
		"/restore?rev=" + first + "&path=../x":                                      http.StatusBadRequest,
		"/restore?rev=" + first + "&path=.pebble/index":                             http.StatusBadRequest,
		"/restore?rev=nope&path=src":                                                http.StatusNotFound,
		"/restore?rev=" + url.QueryEscape(w.dangling.String()) + "&path=secret.txt": http.StatusNotFound,
		"/restore?rev=" + first + "&path=missing.txt":                               http.StatusConflict,
	} {
		w.get(target, status)
	}
}
