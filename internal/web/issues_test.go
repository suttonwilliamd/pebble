package web

import (
	"context"
	"errors"
	"io"
	"net/http"
	"net/http/httptest"
	"net/url"
	"os"
	"path/filepath"
	"regexp"
	"strings"
	"testing"

	"github.com/suttonwilliamd/pebble/internal/issues"
	"github.com/suttonwilliamd/pebble/internal/repository"
)

// writer is a fixture served in local write mode. Each call to restart models
// stopping and starting pebble web --write: a new process, a new form token.
type writer struct {
	*fixture
	token string
}

func (f *fixture) writable(t *testing.T) *writer {
	t.Helper()
	w := &writer{fixture: &fixture{t: t, root: f.root, repo: f.repo, first: f.first, second: f.second, dangling: f.dangling}}
	w.restart()
	return w
}

var tokenPattern = regexp.MustCompile(`name="token" value="([0-9a-f]{64})"`)

func (w *writer) restart() {
	w.t.Helper()
	repo, err := repository.OpenExact(w.root)
	if err != nil {
		w.t.Fatal(err)
	}
	s, err := New(repo, io.Discard, Options{Write: true, Author: "Ada <Local>"})
	if err != nil {
		w.t.Fatal(err)
	}
	w.repo, w.handler = repo, s.Handler(testHost, "localhost:7417")
	body, _ := w.get("/issues/new", http.StatusOK)
	m := tokenPattern.FindStringSubmatch(body)
	if m == nil {
		w.t.Fatalf("no form token on /issues/new:\n%s", body)
	}
	w.token = m[1]
}

// localPost builds the request a browser on this computer sends for a form.
func localPost(target string, form url.Values) *http.Request {
	req := httptest.NewRequest(http.MethodPost, "http://"+testHost+target, strings.NewReader(form.Encode()))
	req.Host = testHost
	req.RemoteAddr = "127.0.0.1:50123"
	req.Header.Set("Content-Type", "application/x-www-form-urlencoded")
	req.Header.Set("Origin", "http://"+testHost)
	req.Header.Set("Sec-Fetch-Site", "same-origin")
	return req
}

func (w *writer) send(req *http.Request) *httptest.ResponseRecorder {
	rec := httptest.NewRecorder()
	w.handler.ServeHTTP(rec, req)
	return rec
}

// post submits a form with this session's token and expects status.
func (w *writer) post(target string, status int, pairs ...string) *httptest.ResponseRecorder {
	w.t.Helper()
	form := url.Values{"token": {w.token}}
	for i := 0; i+1 < len(pairs); i += 2 {
		form.Set(pairs[i], pairs[i+1])
	}
	rec := w.send(localPost(target, form))
	if rec.Code != status {
		w.t.Fatalf("POST %s: status %d want %d\n%s", target, rec.Code, status, rec.Body)
	}
	return rec
}

func (w *writer) create(title, body string) string {
	w.t.Helper()
	rec := w.post("/issues/new", http.StatusSeeOther, "title", title, "body", body)
	return rec.Header().Get("Location")
}

func issueDir(root string) string { return filepath.Join(root, ".pebble", "issues") }

func TestLocalIssueCreationSurvivesRestart(t *testing.T) {
	w := newFixture(t).writable(t)
	w.contains("/issues", "No issues yet", `href="/issues/new"`, "local · write mode")
	w.contains("/issues/new", `<form class="issueform" method="post" action="/issues/new">`, `name="title"`, `name="body"`)

	if got := w.create("<script>alert(1)</script> crash", "Steps:\r\n1. open <b>file</b>\n"); got != "/issues/1" {
		t.Fatalf("first issue at %q", got)
	}
	if got := w.create("Second issue", ""); got != "/issues/2" {
		t.Fatalf("second issue at %q", got)
	}
	issue := w.contains("/issues/1", "&lt;script&gt;alert(1)&lt;/script&gt; crash", "#1", "Open", "Steps:\n1. open &lt;b&gt;file&lt;/b&gt;", "by Ada &lt;Local&gt;", "opened")
	if strings.Contains(issue, "\r") {
		t.Fatal("line endings were not normalized")
	}
	w.contains("/issues", "#1", "#2", "Second issue")

	before := w.token
	w.restart()
	if w.token == before {
		t.Fatal("a restarted server reused the previous form token")
	}
	w.contains("/issues/1", "&lt;script&gt;alert(1)&lt;/script&gt; crash", "Steps:\n1. open &lt;b&gt;file&lt;/b&gt;", "by Ada &lt;Local&gt;")
	w.contains("/issues/2", "Second issue", "No description.")
	// A form opened before the restart is refused rather than replayed.
	stale := url.Values{"token": {before}, "title": {"stale"}}
	if rec := w.send(localPost("/issues/new", stale)); rec.Code != http.StatusForbidden || !strings.Contains(rec.Body.String(), "Form expired") {
		t.Fatalf("stale token: %d", rec.Code)
	}
	if got := w.create("After restart", "numbering continues"); got != "/issues/3" {
		t.Fatalf("third issue at %q", got)
	}
	w.get("/issues/4", http.StatusNotFound)
	w.get("/issues/01", http.StatusNotFound)
	w.get("/issues/0", http.StatusNotFound)
	w.get("/issues/1/nope", http.StatusNotFound)

	// Invalid input is shown again with the problem, and nothing is filed.
	rec := w.post("/issues/new", http.StatusUnprocessableEntity, "title", "   ", "body", "kept <i>text</i>")
	if !strings.Contains(rec.Body.String(), "A title is required.") || !strings.Contains(rec.Body.String(), "kept &lt;i&gt;text&lt;/i&gt;") {
		t.Fatalf("validation page:\n%s", rec.Body)
	}
	list, err := issues.Open(w.root).List()
	if err != nil || len(list) != 3 {
		t.Fatalf("stored issues: %d %v", len(list), err)
	}
}

func TestReadOnlyViewerRejectsEveryWrite(t *testing.T) {
	f := newFixture(t)
	targets := []string{"/issues/new", "/issues/1/edit", "/issues/1/close", "/issues/1/reopen", "/issues/1/link", "/issues/1/unlink", "/issues", "/issues/1"}
	for _, target := range targets {
		req := localPost(target, url.Values{"title": {"x"}, "token": {strings.Repeat("0", 64)}})
		rec := httptest.NewRecorder()
		f.handler.ServeHTTP(rec, req)
		if rec.Code != http.StatusMethodNotAllowed || rec.Header().Get("Allow") != "GET, HEAD" {
			t.Fatalf("read-only POST %s: %d", target, rec.Code)
		}
	}
	f.get("/issues/new", http.StatusForbidden)
	body := f.contains("/issues", "No issues yet", "read-only")
	if strings.Contains(body, `method="post"`) || strings.Contains(body, "/issues/new") || strings.Contains(body, `name="token"`) {
		t.Fatal("read-only viewer offers a write form")
	}
	if _, err := os.Lstat(issueDir(f.root)); !errors.Is(err, os.ErrNotExist) {
		t.Fatalf("read-only viewer created issue storage: %v", err)
	}
	// Issues filed locally are visible, but still not changeable, read-only.
	if _, err := issues.Open(f.root).Create("Filed locally", "seen read-only", ""); err != nil {
		t.Fatal(err)
	}
	if body = f.contains("/issues/1", "Filed locally", "seen read-only"); strings.Contains(body, `method="post"`) {
		t.Fatal("read-only issue page offers a write form")
	}
}

func TestWriteModeAcceptsOnlyLocalSameOriginForms(t *testing.T) {
	w := newFixture(t).writable(t)
	valid := func() *http.Request {
		return localPost("/issues/new", url.Values{"token": {w.token}, "title": {"should not exist"}})
	}
	cases := map[string]struct {
		change func(*http.Request)
		status int
	}{
		"missing token": {func(r *http.Request) { r.Body = io.NopCloser(strings.NewReader("title=x")) }, 403},
		"wrong token": {func(r *http.Request) {
			r.Body = io.NopCloser(strings.NewReader("title=x&token=" + strings.Repeat("a", 64)))
		}, 403},
		"token twice": {func(r *http.Request) {
			r.Body = io.NopCloser(strings.NewReader("title=x&token=" + w.token + "&token=" + w.token))
		}, 403},
		"token in URL only": {func(r *http.Request) {
			r.URL.RawQuery = "token=" + w.token
			r.Body = io.NopCloser(strings.NewReader("title=x"))
		}, 403},
		"foreign origin":    {func(r *http.Request) { r.Header.Set("Origin", "http://evil.example") }, 403},
		"null origin":       {func(r *http.Request) { r.Header.Set("Origin", "null") }, 403},
		"other port origin": {func(r *http.Request) { r.Header.Set("Origin", "http://127.0.0.1:9999") }, 403},
		"cross-site fetch":  {func(r *http.Request) { r.Header.Set("Sec-Fetch-Site", "cross-site") }, 403},
		"same-site fetch":   {func(r *http.Request) { r.Header.Set("Sec-Fetch-Site", "same-site") }, 403},
		"remote client":     {func(r *http.Request) { r.RemoteAddr = "192.168.1.20:50000" }, 403},
		"forwarded":         {func(r *http.Request) { r.Header.Set("Forwarded", "for=203.0.113.9") }, 403},
		"x-forwarded-for":   {func(r *http.Request) { r.Header.Set("X-Forwarded-For", "203.0.113.9") }, 403},
		"x-forwarded-host":  {func(r *http.Request) { r.Header.Set("X-Forwarded-Host", "demo.example") }, 403},
		"x-real-ip":         {func(r *http.Request) { r.Header.Set("X-Real-IP", "203.0.113.9") }, 403},
		"cloudflare tunnel": {func(r *http.Request) { r.Header.Set("CF-Connecting-IP", "203.0.113.9") }, 403},
		"via proxy":         {func(r *http.Request) { r.Header.Set("Via", "1.1 proxy") }, 403},
		"foreign host":      {func(r *http.Request) { r.Host = "demo.example" }, 403},
		"json body":         {func(r *http.Request) { r.Header.Set("Content-Type", "application/json") }, 415},
		"multipart body":    {func(r *http.Request) { r.Header.Set("Content-Type", "multipart/form-data; boundary=x") }, 415},
		"no content type":   {func(r *http.Request) { r.Header.Del("Content-Type") }, 415},
		"oversized form": {func(r *http.Request) {
			r.Body = io.NopCloser(strings.NewReader("token=" + w.token + "&title=x&body=" + strings.Repeat("y", maxFormBytes)))
		}, 413},
	}
	for name, c := range cases {
		req := valid()
		c.change(req)
		if rec := w.send(req); rec.Code != c.status {
			t.Fatalf("%s: status %d want %d\n%s", name, rec.Code, c.status, rec.Body)
		}
	}
	// Only POST to an issue form route writes; other methods and routes refuse.
	for _, target := range []string{"/", "/raw?path=README.md", "/issues", "/issues/1", "/refs"} {
		if rec := w.send(localPost(target, url.Values{"token": {w.token}})); rec.Code != http.StatusMethodNotAllowed {
			t.Fatalf("POST %s: %d", target, rec.Code)
		}
	}
	for _, method := range []string{http.MethodPut, http.MethodDelete, http.MethodPatch} {
		req := valid()
		req.Method = method
		if rec := w.send(req); rec.Code != http.StatusMethodNotAllowed {
			t.Fatalf("%s /issues/new: %d", method, rec.Code)
		}
	}
	w.get("/issues/new?token="+w.token+"&title=via+GET", http.StatusOK)
	if _, err := os.Lstat(issueDir(w.root)); !errors.Is(err, os.ErrNotExist) {
		t.Fatalf("a refused request created issue storage: %v", err)
	}
	// The same request, unmodified, is accepted: the refusals were the checks.
	if rec := w.send(valid()); rec.Code != http.StatusSeeOther || rec.Header().Get("Location") != "/issues/1" {
		t.Fatalf("valid local form: %d %q", rec.Code, rec.Header().Get("Location"))
	}
	// A browser may omit Origin and Sec-Fetch-Site; the token still decides.
	bare := valid()
	bare.Header.Del("Origin")
	bare.Header.Del("Sec-Fetch-Site")
	if rec := w.send(bare); rec.Code != http.StatusSeeOther {
		t.Fatalf("form without fetch metadata: %d", rec.Code)
	}
}

// Issue writes change only .pebble/issues: never working files, objects, refs,
// HEAD, the index or anything outside the repository.
func TestIssueWritesNeverTouchHistory(t *testing.T) {
	f := newFixture(t)
	parent := filepath.Dir(f.root)
	before := capture(t, parent)
	headBefore, refsBefore, err := f.repo.BrowseState(context.Background())
	if err != nil {
		t.Fatal(err)
	}
	w := f.writable(t)
	for i := 0; i < 3; i++ {
		w.create("issue", "body")
	}
	w.restart()
	w.create("after restart", "")
	after := capture(t, parent)
	prefix := issueDir(f.root) + string(filepath.Separator)
	changed := 0
	for path := range after {
		if strings.HasPrefix(path, prefix) || path == issueDir(f.root) {
			delete(after, path)
			changed++
		}
	}
	if changed != 6 { // directory, lock and four documents
		t.Fatalf("issue store entries: %d", changed)
	}
	sameState(t, before, after)
	head, refs, err := w.repo.BrowseState(context.Background())
	if err != nil || head != headBefore || len(refs) != len(refsBefore) || refs[0] != refsBefore[0] || refs[1] != refsBefore[1] {
		t.Fatalf("history changed: %v %v %v", head, refs, err)
	}
	if _, err = w.repo.Verify(); err != nil {
		t.Fatalf("repository no longer verifies: %v", err)
	}
}
