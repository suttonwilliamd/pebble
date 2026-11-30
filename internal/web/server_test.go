package web

import (
	"bytes"
	"context"
	"crypto/sha256"
	"fmt"
	"io"
	"io/fs"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"regexp"
	"strings"
	"testing"

	"github.com/suttonwilliamd/pebble/internal/repository"
	"github.com/suttonwilliamd/pebble/internal/storev2"
)

const testHost = "127.0.0.1:7417"

var identity = repository.Identity{Author: "Web <Fixture>", Email: "web@example.invalid", Committer: "Web <Fixture>", CommitterEmail: "web@example.invalid"}

var secrets = []string{"TOPSECRET-UNTRACKED", "OUTSIDE-SECRET", "DANGLING-SECRET", "pebble-format"}

type fixture struct {
	t                       *testing.T
	root                    string
	repo                    *repository.Repository
	handler                 http.Handler
	first, second, dangling storev2.ID
	oldBlob, newBlob        []byte
}

func put(t *testing.T, root, name string, data []byte) {
	t.Helper()
	p := filepath.Join(root, filepath.FromSlash(name))
	if err := os.MkdirAll(filepath.Dir(p), 0755); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(p, data, 0644); err != nil {
		t.Fatal(err)
	}
}

func commitAll(t *testing.T, r *repository.Repository, message string) storev2.ID {
	t.Helper()
	if err := r.Stage([]string{"."}); err != nil {
		t.Fatal(err)
	}
	id, err := r.Commit(message, identity, false)
	if err != nil {
		t.Fatal(err)
	}
	return id
}

func serve(t *testing.T, root string, adjust ...func(*Server)) (*repository.Repository, http.Handler) {
	t.Helper()
	repo, err := repository.OpenExact(root)
	if err != nil {
		t.Fatal(err)
	}
	s, err := New(repo, io.Discard)
	if err != nil {
		t.Fatal(err)
	}
	for _, f := range adjust {
		f(s)
	}
	return repo, s.Handler(testHost, "localhost:7417")
}

var tagPattern = regexp.MustCompile(`<([a-zA-Z][a-zA-Z0-9]*)`)
var handlerAttribute = regexp.MustCompile(`(?i)<[^>]*\son[a-z]+\s*=`)

// Every element a page may contain comes from the templates. Any other tag, or
// any event-handler attribute, means repository content reached the markup.
var templateTags = map[string]bool{"html": true, "head": true, "meta": true, "title": true, "link": true, "body": true, "header": true, "nav": true, "main": true, "footer": true,
	"a": true, "span": true, "strong": true, "code": true, "pre": true, "p": true, "div": true, "section": true, "article": true, "h1": true, "h2": true, "h3": true,
	"form": true, "input": true, "label": true, "datalist": true, "option": true, "button": true,
	"table": true, "thead": true, "tbody": true, "tr": true, "th": true, "td": true, "ul": true, "ol": true, "li": true, "mark": true, "dl": true, "dt": true, "dd": true, "textarea": true}

// newFixture builds a real format-2 repository: two commits on main, a feature
// branch at the first, plus content the viewer must never reveal — an untracked
// working file, a file beside the repository, and an unreferenced commit.
func newFixture(t *testing.T) *fixture {
	t.Helper()
	parent := t.TempDir()
	root := filepath.Join(parent, "demo-repo")
	if err := os.Mkdir(root, 0755); err != nil {
		t.Fatal(err)
	}
	put(t, parent, "outside.txt", []byte("OUTSIDE-SECRET\n"))
	r, err := repository.Init(root)
	if err != nil {
		t.Fatal(err)
	}
	f := &fixture{t: t, root: root}
	f.oldBlob = append([]byte{0, 1, 2, 0xff}, bytes.Repeat([]byte{7}, 300)...)
	f.newBlob = append([]byte{0, 9, 9, 0xfe}, bytes.Repeat([]byte{8}, 500)...)
	put(t, root, "README.md", []byte("# Demo\n<script>alert(1)</script>\n"))
	put(t, root, "src/main.go", []byte("package main\n\nfunc main() {\n\tprintln(\"old line\")\n}\n"))
	put(t, root, "docs/page.html", []byte("<html><script>alert('x')</script><img src=x onerror=alert(2)></html>\n"))
	put(t, root, "bin/blob.bin", f.oldBlob)
	put(t, root, "odd/a&b 'q'.txt", []byte("ampersand\n"))
	put(t, root, "crlf.txt", []byte("one\r\ntwo\r\n"))
	f.first = commitAll(t, r, "first commit")
	if err = r.CreateBranch("feature"); err != nil {
		t.Fatal(err)
	}
	put(t, root, "src/main.go", []byte("package main\n\nfunc main() {\n\tprintln(\"new line\")\n}\n"))
	put(t, root, "bin/blob.bin", f.newBlob)
	put(t, root, "crlf.txt", []byte("one\ntwo\n"))
	put(t, root, "new.txt", []byte("added‮ file\nno newline"))
	if err = os.Remove(filepath.Join(root, "docs", "page.html")); err != nil {
		t.Fatal(err)
	}
	f.second = commitAll(t, r, "second commit\n\nbody <b>bold</b> & more\nsecond line‮")
	put(t, root, "untracked-secret.txt", []byte("TOPSECRET-UNTRACKED\n"))

	ctx := context.Background()
	store, err := storev2.Open(root)
	if err != nil {
		t.Fatal(err)
	}
	manifest, err := store.IngestFile(ctx, strings.NewReader("DANGLING-SECRET\n"), nil)
	if err != nil {
		t.Fatal(err)
	}
	tree, err := store.CreateTree(ctx, []storev2.TreeEntry{{Path: "secret.txt", Manifest: manifest}})
	if err != nil {
		t.Fatal(err)
	}
	f.dangling, err = store.CreateCommit(ctx, storev2.CommitData{Tree: tree, Author: "x", Email: "x@example.invalid", Seconds: 1, Offset: "+0000", Message: "dangling"})
	if err != nil {
		t.Fatal(err)
	}
	f.repo, f.handler = serve(t, root)
	return f
}

func request(h http.Handler, method, target, host string) *httptest.ResponseRecorder {
	req := httptest.NewRequest(method, "http://"+testHost+target, nil)
	req.Host = host
	rec := httptest.NewRecorder()
	h.ServeHTTP(rec, req)
	return rec
}

// get fetches a page and applies the invariants every response must satisfy.
func (f *fixture) get(target string, status int) (string, http.Header) {
	f.t.Helper()
	rec := request(f.handler, http.MethodGet, target, testHost)
	body := rec.Body.String()
	if rec.Code != status {
		f.t.Fatalf("GET %s: status %d want %d\n%s", target, rec.Code, status, body)
	}
	h := rec.Header()
	if h.Get("X-Content-Type-Options") != "nosniff" || !strings.Contains(h.Get("Content-Security-Policy"), "default-src 'none'") || h.Get("X-Frame-Options") != "DENY" || h.Get("Referrer-Policy") != "same-origin" {
		f.t.Fatalf("GET %s: missing defensive headers: %v", target, h)
	}
	if strings.HasPrefix(h.Get("Content-Type"), "text/html") {
		for _, tag := range tagPattern.FindAllStringSubmatch(body, -1) {
			if !templateTags[strings.ToLower(tag[1])] {
				f.t.Fatalf("GET %s: page contains unexpected element <%s>", target, tag[1])
			}
		}
		if handlerAttribute.MatchString(body) || strings.Contains(strings.ToLower(body), "javascript:") {
			f.t.Fatalf("GET %s: page contains an event handler or script URL", target)
		}
		for _, secret := range secrets {
			if strings.Contains(body, secret) {
				f.t.Fatalf("GET %s: page leaks %q", target, secret)
			}
		}
	}
	return body, h
}

func (f *fixture) contains(target string, wants ...string) string {
	f.t.Helper()
	body, _ := f.get(target, http.StatusOK)
	for _, want := range wants {
		if !strings.Contains(body, want) {
			f.t.Fatalf("GET %s: missing %q in\n%s", target, want, body)
		}
	}
	return body
}

func TestBrowseFilesHistoryAndRevisions(t *testing.T) {
	f := newFixture(t)
	first, second := f.first.String(), f.second.String()

	body := f.contains("/", "README.md", `href="/tree?path=src&amp;rev=HEAD"`, "second commit", "&lt;script&gt;alert(1)&lt;/script&gt;", "shown as plain text")
	if strings.Contains(body, "page.html") || strings.Contains(body, "untracked") {
		t.Fatalf("root listing shows a deleted or untracked file:\n%s", body)
	}
	f.contains("/tree?rev=feature", "docs/", "first commit")
	f.contains("/tree?rev=feature&path=docs", "page.html", `title="Parent directory"`)
	f.get("/tree?rev=main&path=docs", http.StatusNotFound)
	f.contains("/tree?path=odd", "a&amp;b &#39;q&#39;.txt", "path=odd%2Fa%26b&#43;%27q%27.txt")
	if _, h := f.get("/tree?path=src/main.go", http.StatusFound); h.Get("Location") != "/file?path=src%2Fmain.go&rev=HEAD" {
		t.Fatalf("file under /tree redirect: %q", h.Get("Location"))
	}
	if _, h := f.get("/file?path=src&rev=main", http.StatusFound); h.Get("Location") != "/tree?path=src&rev=main" {
		t.Fatalf("directory under /file redirect: %q", h.Get("Location"))
	}

	f.contains("/file?path=src/main.go", `id="L4"`, "println(&#34;new line&#34;)", "5 lines", "permalink", "rev="+strings.ReplaceAll(second, ":", "%3A"))
	f.contains("/file?rev="+first+"&path=src/main.go", "println(&#34;old line&#34;)")
	f.contains("/file?rev=HEAD~1&path=docs/page.html", "&lt;html&gt;&lt;script&gt;alert(&#39;x&#39;)&lt;/script&gt;")
	f.contains("/file?path=bin/blob.bin", "Binary file", fmt.Sprintf("%x", sha256.Sum256(f.newBlob)), "504 bytes", "Download")
	if body = f.contains("/file?rev=feature&path=crlf.txt", ">CRLF<", `<td class="t">one</td>`); strings.Contains(body, "␍") {
		t.Fatal("uniform CRLF endings must not be drawn on every line")
	}
	f.contains("/file?path=new.txt", "added⟨U&#43;202E⟩ file", "No newline at end of file")

	raw, h := f.get("/raw?rev=feature&path=docs/page.html", http.StatusOK)
	if raw != "<html><script>alert('x')</script><img src=x onerror=alert(2)></html>\n" || h.Get("Content-Type") != "text/plain; charset=utf-8" || !strings.Contains(h.Get("Content-Security-Policy"), "sandbox") {
		t.Fatalf("raw HTML must be inert plain text: %q %v", raw, h)
	}
	raw, h = f.get("/raw?path=bin/blob.bin", http.StatusOK)
	if raw != string(f.newBlob) || h.Get("Content-Type") != "application/octet-stream" || !strings.HasPrefix(h.Get("Content-Disposition"), "attachment") {
		t.Fatalf("raw binary must be an opaque download: %v", h)
	}

	body = f.contains("/log", "second commit", "first commit", "2 commits", `name="base" value="`+first+`"`)
	if strings.Index(body, "second commit") > strings.Index(body, "first commit") {
		t.Fatal("history is not newest first")
	}
	f.contains("/log?rev=feature", "first commit", "1 commit<")
	f.get("/log?page=2", http.StatusNotFound)
	f.get("/log?page=0", http.StatusBadRequest)

	f.contains("/commit?rev=HEAD", second, "body &lt;b&gt;bold&lt;/b&gt; &amp; more\nsecond line⟨U&#43;202E⟩", "Web &lt;Fixture&gt; &lt;web@example.invalid&gt;", "Changes from first parent", "5 changed files", "old line", "new line")
	f.contains("/commit?rev="+first, "none (first commit)", "Files in the first commit", "6 changed files")
	f.contains("/refs", "feature", "main", "current", "compare with main")
}

func TestCompareShowsTextDiffsAndHonestBinaryMetadata(t *testing.T) {
	f := newFixture(t)
	body := f.contains("/compare?base=feature&head=main",
		"5 changed files", "1 added, 3 modified, 1 deleted", "Line endings changed: CRLF → LF",
		"@@ -1,5 +1,5 @@", `<tr class="del">`, "println(&#34;old line&#34;)", `<tr class="add">`, "println(&#34;new line&#34;)",
		"No content diff is shown for binary data",
		fmt.Sprintf("%x", sha256.Sum256(f.oldBlob)), fmt.Sprintf("%x", sha256.Sum256(f.newBlob)), "304 bytes", "504 bytes",
		"no newline at end of file", "shown as moved when that match is unique")
	// Binary sides are described by metadata only: no byte regions or content.
	for _, forbidden := range []string{"region", "offset", string(f.newBlob[4:40])} {
		if strings.Contains(body, forbidden) {
			t.Fatalf("binary diff shows more than metadata: %q", forbidden)
		}
	}
	f.contains("/compare?base=main&head=feature", "1 added, 3 modified, 1 deleted", "&lt;html&gt;&lt;script&gt;", "Line endings changed: LF → CRLF")
	f.contains("/compare?base="+f.first.String()+"&head="+f.second.String()+"&path=src/main.go", "Showing only", "show all", "@@ -1,5 +1,5 @@")
	f.contains("/compare?base=main&head=HEAD", "No differences")
	f.contains("/compare", "Choose two revisions")
	// Both sides are always explicit: one side alone compares nothing.
	if body = f.contains("/compare?base=main", "Choose two revisions", `value="main"`); strings.Contains(body, "changed file") {
		t.Fatal("a single revision must not trigger a comparison")
	}
	body, _ = f.get("/compare?base=main&head=nope", http.StatusNotFound)
	if !strings.Contains(body, "The head revision was not found") {
		t.Fatalf("missing head explanation:\n%s", body)
	}
}

func TestDefensiveBoundaries(t *testing.T) {
	f := newFixture(t)
	dangling := f.dangling.String()
	commit, err := f.repo.GetCommit(f.second)
	if err != nil {
		t.Fatal(err)
	}
	entries, err := f.repo.CommitEntries(context.Background(), f.second)
	if err != nil {
		t.Fatal(err)
	}
	cases := []struct {
		target string
		status int
	}{
		// Administrative metadata is not addressable under any spelling.
		{"/file?path=.pebble/format", 400},
		{"/raw?path=.pebble/format", 400},
		{"/raw?path=.PEBBLE/format", 400},
		{"/tree?path=.pebble", 400},
		{"/tree?path=.pebble/objects", 400},
		{"/raw?path=src/.pebble/format", 400},
		{"/.pebble/format", 404},
		{"/tree/../.pebble/format", 404},
		{"/raw/.pebble/format", 404},
		// Nothing outside the repository, and nothing merely on disk inside it.
		{"/raw?path=../outside.txt", 400},
		{"/raw?path=..%2Foutside.txt", 400},
		{"/raw?path=src/../../outside.txt", 400},
		{"/raw?path=%2e%2e/outside.txt", 400},
		{"/raw?path=..%5Coutside.txt", 400},
		{"/raw?path=" + strings.ReplaceAll(filepath.ToSlash(filepath.Join(filepath.Dir(f.root), "outside.txt")), ":", "%3A"), 400},
		{"/raw?path=/outside.txt", 400},
		{`/raw?path=src%5Cmain.go`, 400},
		{"/raw?path=src/main.go%00", 400},
		{"/raw?path=README.md%0d%0aX-Injected:1", 400},
		{"/raw?path=untracked-secret.txt", 404},
		{"/file?path=untracked-secret.txt", 404},
		{"/raw?path=src", 404},
		{"/raw", 400},
		// Only commits reachable from a branch or tag, and only commit IDs.
		{"/commit?rev=" + dangling, 404},
		{"/tree?rev=" + dangling, 404},
		{"/log?rev=" + dangling, 404},
		{"/raw?rev=" + dangling + "&path=secret.txt", 404},
		{"/file?rev=" + dangling + "&path=secret.txt", 404},
		{"/compare?base=main&head=" + dangling, 404},
		{"/compare?base=" + dangling + "&head=main", 404},
		{"/commit?rev=" + commit.Tree.String(), 404},
		{"/tree?rev=" + entries[0].Manifest.String(), 404},
		{"/tree?rev=" + strings.Replace(f.second.String(), "pv2:commit", "pv2:chunk", 1), 404},
		{"/tree?rev=pv2:commit:sha256:" + strings.Repeat("0", 64), 404},
		{"/tree?rev=nope", 404},
		{"/tree?rev=HEAD~9", 404},
		{"/tree?rev=HEAD%00", 400},
		{"/tree?rev=" + strings.Repeat("a", 5000), 400},
		{"/unknown", 404},
		{"/-/pages.html", 404},
	}
	for _, c := range cases {
		f.get(c.target, c.status)
	}

	for _, method := range []string{http.MethodPost, http.MethodPut, http.MethodPatch, http.MethodDelete, http.MethodOptions, "PROPFIND"} {
		for _, target := range []string{"/", "/raw?path=README.md", "/compare?base=main&head=feature", "/refs"} {
			rec := request(f.handler, method, target, testHost)
			if rec.Code != http.StatusMethodNotAllowed || rec.Header().Get("Allow") != "GET, HEAD" {
				t.Fatalf("%s %s: %d", method, target, rec.Code)
			}
		}
	}
	if rec := request(f.handler, http.MethodHead, "/raw?path=README.md", testHost); rec.Code != 200 || rec.Body.Len() != 0 {
		t.Fatalf("HEAD: %d with %d body bytes", rec.Code, rec.Body.Len())
	}

	// DNS rebinding and proxying: only the viewer's own loopback names are served.
	for host, status := range map[string]int{
		testHost: 200, "localhost:7417": 200, "LOCALHOST:7417": 200,
		"evil.example": 403, "evil.example:7417": 403, "127.0.0.1": 403, "127.0.0.1:80": 403, "localhost": 403, "127.0.0.1.evil.example:7417": 403, "": 403, "[::1]:7417": 403, "192.168.1.5:7417": 403,
	} {
		rec := request(f.handler, http.MethodGet, "/", host)
		if rec.Code != status {
			t.Fatalf("Host %q: status %d want %d", host, rec.Code, status)
		}
		if status != 200 && strings.Contains(rec.Body.String(), "README.md") {
			t.Fatalf("Host %q: refused request still shows repository content", host)
		}
	}
}

type fileState struct {
	mode fs.FileMode
	size int64
	time int64
	sum  [32]byte
}

// capture records every byte, name, size, mode and modification time under dir.
func capture(t *testing.T, dir string) map[string]fileState {
	t.Helper()
	state := map[string]fileState{}
	err := filepath.WalkDir(dir, func(path string, d fs.DirEntry, err error) error {
		if err != nil {
			return err
		}
		info, err := d.Info()
		if err != nil {
			return err
		}
		s := fileState{mode: info.Mode()}
		if info.Mode().IsRegular() {
			data, err := os.ReadFile(path)
			if err != nil {
				return err
			}
			s.size, s.time, s.sum = info.Size(), info.ModTime().UnixNano(), sha256.Sum256(data)
		}
		state[path] = s
		return nil
	})
	if err != nil {
		t.Fatal(err)
	}
	return state
}

func sameState(t *testing.T, before, after map[string]fileState) {
	t.Helper()
	for path, b := range before {
		a, ok := after[path]
		if !ok {
			t.Errorf("removed: %s", path)
		} else if a != b {
			t.Errorf("modified: %s", path)
		}
	}
	for path := range after {
		if _, ok := before[path]; !ok {
			t.Errorf("created: %s", path)
		}
	}
}

// Every viewer route — success, failure and refused — leaves the repository
// directory (working files and all .pebble metadata) and its refs untouched.
func TestBrowsingNeverModifiesRepository(t *testing.T) {
	f := newFixture(t)
	parent := filepath.Dir(f.root)
	before := capture(t, parent)
	headBefore, refsBefore, err := f.repo.BrowseState(context.Background())
	if err != nil {
		t.Fatal(err)
	}
	first, second := f.first.String(), f.second.String()
	targets := []string{
		"/", "/tree?rev=feature&path=docs", "/tree?rev=" + first, "/tree?path=src/main.go", "/tree?path=missing",
		"/file?path=src/main.go", "/file?path=bin/blob.bin", "/file?rev=HEAD~1&path=docs/page.html", "/file?path=new.txt", "/file?path=missing",
		"/raw?path=README.md", "/raw?path=bin/blob.bin", "/raw?rev=feature&path=docs/page.html",
		"/log", "/log?rev=feature", "/log?page=7", "/refs", "/-/style.css",
		"/commit?rev=HEAD", "/commit?rev=" + first, "/commit?rev=" + second + "&path=new.txt",
		"/compare", "/compare?base=feature&head=main", "/compare?base=main&head=feature&path=bin/blob.bin", "/compare?base=main&head=nope",
		"/raw?path=.pebble/format", "/raw?path=../outside.txt", "/raw?path=untracked-secret.txt", "/commit?rev=" + f.dangling.String(), "/unknown",
	}
	for round := 0; round < 2; round++ {
		for _, target := range targets {
			for _, method := range []string{http.MethodGet, http.MethodHead, http.MethodPost, http.MethodDelete} {
				rec := request(f.handler, method, target, testHost)
				if rec.Code >= 500 {
					t.Fatalf("%s %s: %d\n%s", method, target, rec.Code, rec.Body)
				}
			}
			request(f.handler, http.MethodGet, target, "evil.example")
		}
	}
	sameState(t, before, capture(t, parent))
	headAfter, refsAfter, err := f.repo.BrowseState(context.Background())
	if err != nil || headAfter != headBefore || headAfter != "heads/main" {
		t.Fatalf("HEAD changed: %q -> %q: %v", headBefore, headAfter, err)
	}
	if fmt.Sprint(refsAfter) != fmt.Sprint(refsBefore) {
		t.Fatalf("refs changed: %v -> %v: %v", refsBefore, refsAfter, err)
	}
	if len(refsAfter) != 2 || refsAfter[0].ID != f.first || refsAfter[1].ID != f.second {
		t.Fatalf("unexpected refs: %v", refsAfter)
	}
}

func TestUnbornRepositoryEmptyStates(t *testing.T) {
	root := t.TempDir()
	if _, err := repository.Init(root); err != nil {
		t.Fatal(err)
	}
	put(t, root, "untracked-secret.txt", []byte("TOPSECRET-UNTRACKED\n"))
	before := capture(t, root)
	repo, handler := serve(t, root)
	f := &fixture{t: t, root: root, repo: repo, handler: handler}
	f.contains("/", "No commits yet")
	f.contains("/log", "No commits yet")
	f.contains("/refs", "No branches yet")
	f.contains("/compare", "No commits yet")
	f.get("/file?path=untracked-secret.txt", http.StatusNotFound)
	f.get("/raw?path=untracked-secret.txt", http.StatusNotFound)
	f.get("/commit?rev=HEAD", http.StatusNotFound)
	f.get("/compare?base=HEAD&head=HEAD", http.StatusNotFound)
	sameState(t, before, capture(t, root))
}

func TestLargeFilesAreNotRenderedButDownloadExactly(t *testing.T) {
	root := t.TempDir()
	r, err := repository.Init(root)
	if err != nil {
		t.Fatal(err)
	}
	const inline, buffered = 4 << 10, 32 << 10
	text := bytes.Repeat([]byte("0123456789abcdef0123456789abcde\n"), (inline/32)+10)
	stream := make([]byte, buffered+4099)
	for i := range stream {
		stream[i] = byte(i*31 + i>>11)
	}
	put(t, root, "big.txt", text)
	put(t, root, "huge.bin", stream)
	commitAll(t, r, "large")
	put(t, root, "big.txt", append([]byte("changed\n"), text...))
	commitAll(t, r, "larger")
	repo, handler := serve(t, root, func(s *Server) { s.inlineBytes, s.bufferedRaw = inline, buffered })
	f := &fixture{t: t, root: root, repo: repo, handler: handler}
	if body := f.contains("/file?path=big.txt", "Too large to display", "Download"); strings.Contains(body, "0123456789abcdef") {
		t.Fatal("oversized file content was rendered")
	}
	f.contains("/compare?base=HEAD~1&head=HEAD", "Too large for a text diff", fmt.Sprintf("%x", sha256.Sum256(text)))
	if raw, h := f.get("/raw?path=big.txt", 200); len(raw) != len(text)+8 || h.Get("Content-Type") != "text/plain; charset=utf-8" {
		t.Fatalf("big text raw: %d bytes %v", len(raw), h)
	}
	raw, h := f.get("/raw?path=huge.bin", 200)
	if raw != string(stream) || h.Get("Content-Type") != "application/octet-stream" || h.Get("Content-Length") != fmt.Sprint(len(stream)) {
		t.Fatalf("streamed raw: %d bytes %v", len(raw), h)
	}
}

func TestOpenExactRefusesAncestorDiscovery(t *testing.T) {
	f := newFixture(t)
	for _, path := range []string{filepath.Join(f.root, "src"), filepath.Dir(f.root), filepath.Join(f.root, ".pebble"), filepath.Join(f.root, "missing")} {
		if _, err := repository.OpenExact(path); err == nil {
			t.Fatalf("OpenExact(%s) accepted a path that is not a repository root", path)
		}
	}
}

func TestLoopbackHosts(t *testing.T) {
	for _, addr := range []string{"0.0.0.0:80", "192.168.1.5:7417", "[::]:7417"} {
		tcp, err := netAddr(addr)
		if err != nil {
			t.Fatal(err)
		}
		if _, err = LoopbackHosts(tcp); err == nil {
			t.Fatalf("%s accepted as loopback", addr)
		}
	}
	tcp, _ := netAddr("127.0.0.1:7417")
	hosts, err := LoopbackHosts(tcp)
	if err != nil || fmt.Sprint(hosts) != "[127.0.0.1:7417 localhost:7417]" {
		t.Fatalf("%v %v", hosts, err)
	}
}

// The snapshot resolver must agree with Pebble's own ResolveRevision for every
// reachable revision, and differ only by refusing unreachable commits.
func TestRevisionLookupMatchesRepositoryGrammar(t *testing.T) {
	f := newFixture(t)
	repo, err := repository.OpenExact(f.root)
	if err != nil {
		t.Fatal(err)
	}
	s, err := New(repo, io.Discard)
	if err != nil {
		t.Fatal(err)
	}
	ctx := context.Background()
	first, second := f.first.String(), f.second.String()
	for _, rev := range []string{
		"HEAD", "main", "feature", "heads/main", "heads/feature", "tags/main", "heads/", "missing", "MAIN", "head",
		"HEAD~", "HEAD~1", "HEAD^", "HEAD^1", "HEAD~0", "HEAD^0", "HEAD~1~0^0", "main~1", "feature~1", "HEAD~2", "HEAD^2", "HEAD~~",
		"HEAD~x", "HEAD~1x", "HEAD~-1", "HEAD~99999999999", "HEAD~4294967295", "HEAD^4294967296", "~1", "^", "HEAD ", " HEAD",
		first, second, second + "~1", second + "^1", first + "~1", "pv2:commit:sha256:" + strings.Repeat("0", 64),
		"pv2:commit:sha256:abc", "pv2:", strings.Replace(second, "pv2:commit", "pv2:tree", 1), strings.ToUpper(second),
	} {
		want, wantErr := repo.ResolveRevision(ctx, rev)
		got, _, err := s.resolve(ctx, rev)
		if (err == nil) != (wantErr == nil) || err == nil && got.ID != want {
			t.Errorf("%q: viewer resolved %v (%v), repository resolved %v (%v)", rev, got.ID, err, want, wantErr)
		}
	}
	for _, rev := range []string{f.dangling.String(), f.dangling.String() + "~0"} {
		if _, err := repo.ResolveRevision(ctx, rev); err != nil {
			t.Fatalf("fixture: repository should know the unreferenced commit: %v", err)
		}
		if got, _, err := s.resolve(ctx, rev); err == nil {
			t.Errorf("%q: viewer served an unreferenced commit %v", rev, got.ID)
		}
	}
}

// The verified ref snapshot is reused between requests but must follow the
// repository as soon as another Pebble process commits or creates a branch.
func TestNewCommitsAndBranchesAppearImmediately(t *testing.T) {
	f := newFixture(t)
	f.contains("/", "second commit")
	if strings.Contains(f.contains("/refs", "feature"), "later-branch") {
		t.Fatal("fixture")
	}
	writer, err := repository.Open(f.root)
	if err != nil {
		t.Fatal(err)
	}
	put(t, f.root, "third.txt", []byte("third\n"))
	if err = writer.Stage([]string{"third.txt"}); err != nil {
		t.Fatal(err)
	}
	third, err := writer.Commit("third commit", identity, false)
	if err != nil {
		t.Fatal(err)
	}
	if err = writer.CreateBranch("later-branch"); err != nil {
		t.Fatal(err)
	}
	f.contains("/", "third commit", "third.txt")
	f.contains("/log", "3 commits")
	f.contains("/refs", "later-branch")
	f.contains("/commit?rev="+third.String(), "third commit", "1 changed file<")
	f.contains("/tree?rev=later-branch", "third.txt")
}
