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
	// The template itself may have CRLF line endings (a Windows checkout); only
	// the description must have been normalized.
	if description := issue[strings.Index(issue, `<pre class="message">`):]; strings.Contains(description[:strings.Index(description, "</pre>")], "\r") {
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

var revisionPattern = regexp.MustCompile(`name="revision" value="(\d+)"`)

// revision reads the revision a page's forms carry, as a browser would submit it.
func (w *writer) revision(target string) string {
	w.t.Helper()
	body, _ := w.get(target, http.StatusOK)
	m := revisionPattern.FindStringSubmatch(body)
	if m == nil {
		w.t.Fatalf("no revision field on %s", target)
	}
	return m[1]
}

// listed returns the issue numbers a list page links to, in order.
func (w *writer) listed(target string) string {
	w.t.Helper()
	body, _ := w.get(target, http.StatusOK)
	var out []string
	for _, m := range regexp.MustCompile(`<a class="subject" href="/issues/(\d+)">`).FindAllStringSubmatch(body, -1) {
		out = append(out, m[1])
	}
	return strings.Join(out, ",")
}

func TestEditCloseReopenAndFiltersPersistAcrossRestart(t *testing.T) {
	w := newFixture(t).writable(t)
	w.create("Crash on start", "first description")
	w.create("Slow log", "")
	w.create("Typo in help", "")

	w.contains("/issues/1/edit", `value="Crash on start"`, ">first description</textarea>", `name="revision" value="1"`)
	w.post("/issues/1/edit", http.StatusSeeOther, "revision", w.revision("/issues/1/edit"), "title", "Crash on start <again>", "body", "edited\r\ndescription")
	w.contains("/issues/1", "Crash on start &lt;again&gt;", "edited\ndescription", "edited", "Close issue")
	w.post("/issues/1/close", http.StatusSeeOther, "revision", w.revision("/issues/1"))
	w.post("/issues/3/close", http.StatusSeeOther, "revision", w.revision("/issues/3"))
	w.contains("/issues/1", "Closed", "Reopen issue", "closed")

	check := func(when string) {
		t.Helper()
		if got := w.listed("/issues"); got != "2" {
			t.Fatalf("%s: default (open) list %q", when, got)
		}
		if got := w.listed("/issues?state=open"); got != "2" {
			t.Fatalf("%s: open list %q", when, got)
		}
		if got := w.listed("/issues?state=closed"); got != "3,1" {
			t.Fatalf("%s: closed list %q", when, got)
		}
		w.contains("/issues?state=closed", "1 Open", "2 Closed", `href="/issues?state=closed" aria-current="page"`)
	}
	check("before restart")
	w.restart()
	check("after restart")
	w.contains("/issues/1", "Crash on start &lt;again&gt;", "edited\ndescription", "Closed")

	w.post("/issues/1/reopen", http.StatusSeeOther, "revision", w.revision("/issues/1"))
	if got := w.listed("/issues"); got != "2,1" {
		t.Fatalf("open after reopen: %q", got)
	}
	if got := w.listed("/issues?state=closed"); got != "3" {
		t.Fatalf("closed after reopen: %q", got)
	}
	w.contains("/issues/1", "opened", "edited", "closed", "reopened", "Open")

	// A tab opened before another change cannot overwrite it.
	stale := w.revision("/issues/2/edit")
	w.post("/issues/2/edit", http.StatusSeeOther, "revision", stale, "title", "Slow log (first tab)", "body", "")
	rec := w.post("/issues/2/edit", http.StatusConflict, "revision", stale, "title", "Slow log (second tab)", "body", "")
	if !strings.Contains(rec.Body.String(), "Issue changed") {
		t.Fatalf("conflict page:\n%s", rec.Body)
	}
	w.contains("/issues/2", "Slow log (first tab)")
	// Repeating a close (double-click) is harmless.
	closeRevision := w.revision("/issues/2")
	w.post("/issues/2/close", http.StatusSeeOther, "revision", closeRevision)
	w.post("/issues/2/close", http.StatusSeeOther, "revision", closeRevision)
	if body, _ := w.get("/issues/2", http.StatusOK); strings.Count(body, "</span> closed</li>") != 1 {
		t.Fatalf("double close recorded twice:\n%s", body)
	}
	// Invalid edits are shown again; nothing changes.
	rec = w.post("/issues/1/edit", http.StatusUnprocessableEntity, "revision", w.revision("/issues/1/edit"), "title", "", "body", "keep me")
	if !strings.Contains(rec.Body.String(), "A title is required.") || !strings.Contains(rec.Body.String(), ">keep me</textarea>") {
		t.Fatalf("invalid edit page:\n%s", rec.Body)
	}
	w.post("/issues/1/close", http.StatusBadRequest)
	w.post("/issues/1/close", http.StatusBadRequest, "revision", "x")
	w.post("/issues/9/close", http.StatusNotFound, "revision", "1")
	w.post("/issues/1/destroy", http.StatusMethodNotAllowed, "revision", "1")
	w.get("/issues?state=all", http.StatusBadRequest)
	w.get("/issues/1/close", http.StatusNotFound)

	// The default viewer shows the same lifecycle but refuses every change.
	ro := &fixture{t: t, root: w.root}
	ro.repo, ro.handler = serve(t, w.root)
	if body := ro.contains("/issues/1", "Crash on start &lt;again&gt;", "reopened"); strings.Contains(body, `method="post"`) || strings.Contains(body, "/issues/1/edit") {
		t.Fatal("read-only issue page offers changes")
	}
	ro.get("/issues/1/edit", http.StatusForbidden)
	ro.contains("/issues?state=closed", "2 Closed")
	for _, action := range []string{"edit", "close", "reopen"} {
		rec := httptest.NewRecorder()
		ro.handler.ServeHTTP(rec, localPost("/issues/1/"+action, url.Values{"token": {w.token}, "revision": {"9"}, "title": {"x"}}))
		if rec.Code != http.StatusMethodNotAllowed {
			t.Fatalf("read-only %s: %d", action, rec.Code)
		}
	}
	if issue, err := issues.Open(w.root).Get(1); err != nil || issue.State != issues.StateOpen || issue.Title != "Crash on start <again>" {
		t.Fatalf("final issue: %+v %v", issue, err)
	}
}

func TestIssueLinksToVerifiedFixCommitThroughWholeLifecycle(t *testing.T) {
	f := newFixture(t)
	parent := filepath.Dir(f.root)
	before := capture(t, parent)
	w := f.writable(t)
	first, second, dangling := w.first.String(), w.second.String(), w.dangling.String()
	commitHref := func(id string) string { return `href="/commit?rev=` + url.QueryEscape(id) + `"` }

	w.create("main prints the old line", "Expected the new text.")
	page := w.contains("/issues/1", "No commits linked.", `action="/issues/1/link"`, `<datalist id="recentcommits">`, `<option value="`+second+`"`, `<option value="`+first+`"`)
	if strings.Contains(page, dangling) {
		t.Fatal("an unreferenced commit was suggested for linking")
	}

	// Branch names, HEAD and full IDs resolve to full commit IDs.
	w.post("/issues/1/link", http.StatusSeeOther, "revision", w.revision("/issues/1"), "rev", "feature")
	w.post("/issues/1/link", http.StatusSeeOther, "revision", w.revision("/issues/1"), "rev", "HEAD")
	w.post("/issues/1/link", http.StatusSeeOther, "revision", w.revision("/issues/1"), "rev", second) // already linked
	page = w.contains("/issues/1", "first commit", "second commit", "View diff", commitHref(first), commitHref(second))
	if strings.Count(page, ">View diff<") != 2 {
		t.Fatalf("expected exactly two linked commits:\n%s", page)
	}

	// Only commits a branch or tag reaches can be linked; nothing else is stored.
	tree, err := w.repo.GetCommit(w.second)
	if err != nil {
		t.Fatal(err)
	}
	for _, rev := range []string{dangling, tree.Tree.String(), "nope", "HEAD~7", "<script>"} {
		rec := w.post("/issues/1/link", http.StatusUnprocessableEntity, "revision", w.revision("/issues/1"), "rev", rev)
		if !strings.Contains(rec.Body.String(), "No commit reachable from a branch or tag matches") {
			t.Fatalf("link %q:\n%s", rev, rec.Body)
		}
	}
	w.post("/issues/1/link", http.StatusUnprocessableEntity, "revision", w.revision("/issues/1"), "rev", " ")
	if stored, _ := issues.Open(w.root).Get(1); strings.Join(stored.Commits, ",") != first+","+second {
		t.Fatalf("stored links: %v", stored.Commits)
	}

	// The issue opens the fix's diff, and the commit page names the issue.
	w.contains("/commit?rev="+url.QueryEscape(second), "Changes from first parent", "new line", "Linked issues", `href="/issues/1"`, "main prints the old line")
	w.contains("/commit?rev="+url.QueryEscape(first), "Linked issues", `href="/issues/1"`)

	w.post("/issues/1/close", http.StatusSeeOther, "revision", w.revision("/issues/1"))
	w.restart()
	w.contains("/issues/1", "Closed", commitHref(first), commitHref(second), "Reopen issue")
	if got := w.listed("/issues?state=closed"); got != "1" {
		t.Fatalf("closed list after restart: %q", got)
	}
	w.post("/issues/1/reopen", http.StatusSeeOther, "revision", w.revision("/issues/1"))
	w.post("/issues/1/unlink", http.StatusSeeOther, "revision", w.revision("/issues/1"), "commit", first)
	w.post("/issues/1/unlink", http.StatusBadRequest, "revision", w.revision("/issues/1"), "commit", "feature")
	w.restart()
	page = w.contains("/issues/1", "Open", commitHref(second))
	if strings.Contains(page, `<a class="subject" href="/commit?rev=`+url.QueryEscape(first)) {
		t.Fatal("unlinked commit still listed")
	}
	section := page[strings.Index(page, `<ol class="timeline">`):]
	section = section[:strings.Index(section, "</ol>")]
	timeline := regexp.MustCompile(`</span> (opened|edited|closed|reopened|linked|unlinked)`).FindAllStringSubmatch(section, -1)
	var kinds []string
	for _, m := range timeline {
		kinds = append(kinds, m[1])
	}
	if strings.Join(kinds, ",") != "opened,linked,linked,closed,reopened,unlinked" {
		t.Fatalf("timeline: %v", kinds)
	}
	w.contains("/commit?rev="+url.QueryEscape(second), "Linked issues")
	if body, _ := w.get("/commit?rev="+url.QueryEscape(first), http.StatusOK); strings.Contains(body, "Linked issues") {
		t.Fatal("unlinked commit still names the issue")
	}

	// A link that no longer verifies (here: written to the store directly) is
	// reported, not linked to.
	stored, _ := issues.Open(w.root).Get(1)
	if _, err = issues.Open(w.root).Link(1, stored.Revision, dangling); err != nil {
		t.Fatal(err)
	}
	page = w.contains("/issues/1", "is no longer reachable from any branch or tag")
	if strings.Contains(page, `<a class="subject" href="/commit?rev=`+url.QueryEscape(dangling)) || strings.Contains(page, "DANGLING-SECRET") {
		t.Fatal("unreachable linked commit was offered as a link")
	}

	// The default viewer shows the links and their diffs but cannot change them.
	ro := &fixture{t: t, root: w.root}
	ro.repo, ro.handler = serve(t, w.root)
	page = ro.contains("/issues/1", commitHref(second), "View diff")
	if strings.Contains(page, "/link\"") || strings.Contains(page, "Unlink") || strings.Contains(page, "recentcommits") {
		t.Fatal("read-only issue page offers link controls")
	}
	for _, action := range []string{"link", "unlink"} {
		rec := httptest.NewRecorder()
		ro.handler.ServeHTTP(rec, localPost("/issues/1/"+action, url.Values{"token": {w.token}, "revision": {"99"}, "rev": {"HEAD"}, "commit": {second}}))
		if rec.Code != http.StatusMethodNotAllowed {
			t.Fatalf("read-only %s: %d", action, rec.Code)
		}
	}

	// The whole loop changed only the issue store.
	after := capture(t, parent)
	for path := range after {
		if path == issueDir(f.root) || strings.HasPrefix(path, issueDir(f.root)+string(filepath.Separator)) {
			delete(after, path)
		}
	}
	sameState(t, before, after)
	if _, err = w.repo.Verify(); err != nil {
		t.Fatal(err)
	}
}
