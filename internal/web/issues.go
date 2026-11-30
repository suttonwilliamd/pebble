package web

import (
	"context"
	"crypto/rand"
	"crypto/subtle"
	"encoding/hex"
	"errors"
	"fmt"
	"mime"
	"net"
	"net/http"
	"strconv"
	"strings"

	"github.com/suttonwilliamd/pebble/internal/issues"
	"github.com/suttonwilliamd/pebble/internal/storev2"
)

const maxFormBytes = 64 << 10

func newToken() (string, error) {
	var b [32]byte
	if _, err := rand.Read(b[:]); err != nil {
		return "", err
	}
	return hex.EncodeToString(b[:]), nil
}

// proxyHeaders mark a request relayed by another server. Write mode serves
// only the person at this computer, so relayed writes are refused even when
// the relay itself connects from loopback.
var proxyHeaders = []string{"Forwarded", "X-Forwarded-For", "X-Forwarded-Host", "X-Forwarded-Proto", "X-Real-Ip", "Cf-Connecting-Ip", "True-Client-Ip", "Via"}

func forbidden(title, detail string) error { return &httpError{http.StatusForbidden, title, detail} }

// localWrite admits a write only when every server-side condition holds: the
// connection is from loopback, it was not relayed, it is a same-origin form
// post carrying this process's token, and its body is small. The Host header
// has already been checked against the listener's own loopback names.
func (s *Server) localWrite(w http.ResponseWriter, r *http.Request) error {
	host, _, err := net.SplitHostPort(r.RemoteAddr)
	if ip := net.ParseIP(host); err != nil || ip == nil || !ip.IsLoopback() {
		return forbidden("Writes are local only", "Changes are only accepted from a browser on this computer.")
	}
	for _, name := range proxyHeaders {
		if _, ok := r.Header[name]; ok {
			return forbidden("Writes are local only", "Changes are not accepted through a proxy or tunnel.")
		}
	}
	if origin, ok := r.Header["Origin"]; ok && (len(origin) != 1 || !strings.EqualFold(origin[0], "http://"+r.Host)) {
		return forbidden("Cross-site request refused", "Changes are only accepted from this viewer's own pages.")
	}
	if site := r.Header.Get("Sec-Fetch-Site"); site != "" && site != "same-origin" {
		return forbidden("Cross-site request refused", "Changes are only accepted from this viewer's own pages.")
	}
	media, _, err := mime.ParseMediaType(r.Header.Get("Content-Type"))
	if err != nil || media != "application/x-www-form-urlencoded" {
		return &httpError{http.StatusUnsupportedMediaType, "Unsupported form", "Changes must be submitted from this viewer's forms."}
	}
	r.Body = http.MaxBytesReader(w, r.Body, maxFormBytes)
	if err = r.ParseForm(); err != nil {
		var tooLarge *http.MaxBytesError
		if errors.As(err, &tooLarge) {
			return &httpError{http.StatusRequestEntityTooLarge, "Too large", "The submitted form is too large."}
		}
		return badRequest("The submitted form could not be read.")
	}
	token := r.PostForm.Get("token")
	if len(r.PostForm["token"]) != 1 || subtle.ConstantTimeCompare([]byte(token), []byte(s.token)) != 1 {
		return forbidden("Form expired", "This form is from an earlier session of pebble web, or was not made by it. Reload the page and submit again.")
	}
	return nil
}

// issueRoute splits /issues/<n>[/<action>].
func issueRoute(path string) (number int, action string, ok bool) {
	rest, found := strings.CutPrefix(path, "/issues/")
	if !found {
		return 0, "", false
	}
	digits, action, _ := strings.Cut(rest, "/")
	if digits == "" || digits[0] == '0' || len(digits) > 9 || strings.Contains(action, "/") {
		return 0, "", false
	}
	n, err := strconv.Atoi(digits)
	if err != nil || strconv.Itoa(n) != digits {
		return 0, "", false
	}
	return n, action, true
}

func isWriteRoute(path string) bool {
	if path == "/issues/new" || path == "/restore" {
		return true
	}
	_, action, ok := issueRoute(path)
	return ok && writeActions[action]
}

var writeActions = map[string]bool{"edit": true, "close": true, "reopen": true, "link": true, "unlink": true}

type issuesBody struct {
	Issues []issues.Issue
	Open   int
	Closed int
	State  string
}

type issueFormBody struct {
	Number   int // 0 for a new issue
	Revision int
	Title    string
	Body     string
	Problem  string
}

type issueBody struct {
	Issue   issues.Issue
	Commits []linkedCommit
	Recent  []commitView // suggestions for the link form
	Problem string       // why a link was refused
	Rev     string       // the refused revision, kept in the form
}

// linkedCommit is a linked commit as it stands now: Available only when a
// branch or tag still reaches it, so the link never points at unverified data.
type linkedCommit struct {
	commitView
	Available bool
}

func (s *Server) issueError(err error) error {
	var invalid *issues.InvalidError
	switch {
	case errors.Is(err, issues.ErrNotFound):
		return notFound("Issue not found", "There is no issue with this number.")
	case errors.As(err, &invalid):
		return badRequest(invalid.Message)
	case errors.Is(err, issues.ErrConflict):
		return &httpError{http.StatusConflict, "Issue changed", "This issue was changed after you opened it. Reload it, check the latest version, and try again."}
	}
	fmt.Fprintf(s.errs, "pebble web: issue store: %v\n", err)
	return &httpError{http.StatusInternalServerError, "Issue store failed", "Pebble could not read or save issues. Details were written to the terminal running pebble web."}
}

func (s *Server) readIssues(w http.ResponseWriter, r *http.Request) error {
	switch path := r.URL.Path; {
	case path == "/issues":
		return s.issueList(w, r)
	case path == "/issues/new":
		if !s.write {
			return forbidden("Read-only", "This viewer is read-only. New issues can only be filed from a local pebble web --write session.")
		}
		p := s.page("New issue", "issues", revision{}, nil)
		p.Body = issueFormBody{}
		return s.render(w, "issueform", p)
	default:
		n, action, ok := issueRoute(path)
		if !ok || action != "" && action != "edit" {
			return notFound("Page not found", "There is no page at this address.")
		}
		issue, err := s.issues.Get(n)
		if err != nil {
			return s.issueError(err)
		}
		if action == "edit" {
			if !s.write {
				return forbidden("Read-only", "This viewer is read-only. Issues can only be changed from a local pebble web --write session.")
			}
			p := s.page(fmt.Sprintf("Edit #%d", issue.Number), "issues", revision{}, nil)
			p.Body = issueFormBody{Number: issue.Number, Revision: issue.Revision, Title: issue.Title, Body: issue.Body}
			return s.render(w, "issueform", p)
		}
		return s.issuePage(w, r, http.StatusOK, issue, "", "")
	}
}

func (s *Server) issuePage(w http.ResponseWriter, r *http.Request, status int, issue issues.Issue, problem, rev string) error {
	body := issueBody{Issue: issue, Problem: problem, Rev: rev}
	for _, id := range issue.Commits {
		linked := linkedCommit{commitView: commitView{ID: id, Short: id}}
		if parsed, err := storev2.ParseID(id); err == nil {
			linked.Short = short(parsed)
		}
		found, _, err := s.resolve(r.Context(), id)
		var he *httpError
		switch {
		case err == nil:
			linked.commitView, linked.Available = viewCommit(found.ID, found.Commit), true
		case errors.As(err, &he) || errors.Is(err, errUnborn):
		default:
			return err
		}
		body.Commits = append(body.Commits, linked)
	}
	if s.write {
		recent, err := s.recent(r.Context(), 30)
		if err != nil {
			return err
		}
		body.Recent = recent
	}
	p := s.page(fmt.Sprintf("#%d %s", issue.Number, issue.Title), "issues", revision{}, nil)
	p.Body = body
	return s.renderStatus(w, status, "issue", p)
}

// recent lists up to limit commits from HEAD in history order.
func (s *Server) recent(ctx context.Context, limit int) ([]commitView, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	snap, err := s.current(ctx)
	if err != nil {
		return nil, err
	}
	head, ok := snap.names[snap.head]
	if !ok {
		return nil, nil
	}
	var out []commitView
	seen := map[storev2.ID]bool{}
	pending := []storev2.ID{head}
	for len(pending) > 0 && len(out) < limit {
		id := pending[len(pending)-1]
		pending = pending[:len(pending)-1]
		if seen[id] {
			continue
		}
		seen[id] = true
		c, err := s.commitData(id)
		if err != nil {
			return nil, err
		}
		out = append(out, viewCommit(id, c))
		for i := len(c.Parents) - 1; i >= 0; i-- {
			pending = append(pending, c.Parents[i])
		}
	}
	return out, nil
}

// linkedIssues lists the issues that link commit, for the commit page. A
// damaged issue store is reported on the console, not as a failed commit page.
func (s *Server) linkedIssues(commit storev2.ID) []issues.Issue {
	all, err := s.issues.List()
	if err != nil {
		fmt.Fprintf(s.errs, "pebble web: issue store: %v\n", err)
		return nil
	}
	var out []issues.Issue
	for _, issue := range all {
		for _, id := range issue.Commits {
			if id == commit.String() {
				out = append(out, issue)
				break
			}
		}
	}
	return out
}

func (s *Server) issueList(w http.ResponseWriter, r *http.Request) error {
	state := r.URL.Query().Get("state")
	switch state {
	case "":
		state = issues.StateOpen
	case issues.StateOpen, issues.StateClosed:
	default:
		return badRequest("The issue filter must be open or closed.")
	}
	all, err := s.issues.List()
	if err != nil {
		return s.issueError(err)
	}
	body := issuesBody{State: state}
	for _, issue := range all {
		if issue.State == issues.StateOpen {
			body.Open++
		} else {
			body.Closed++
		}
		if issue.State == state {
			body.Issues = append(body.Issues, issue)
		}
	}
	p := s.page("Issues", "issues", revision{}, nil)
	p.Body = body
	return s.render(w, "issues", p)
}

func (s *Server) writeIssue(w http.ResponseWriter, r *http.Request) error {
	form := r.PostForm
	if r.URL.Path == "/restore" {
		return s.restoreConfirm(w, r)
	}
	if r.URL.Path == "/issues/new" {
		issue, err := s.issues.Create(form.Get("title"), form.Get("body"), s.author)
		var invalid *issues.InvalidError
		if errors.As(err, &invalid) {
			p := s.page("New issue", "issues", revision{}, nil)
			p.Body = issueFormBody{Title: form.Get("title"), Body: form.Get("body"), Problem: invalid.Message}
			return s.renderStatus(w, http.StatusUnprocessableEntity, "issueform", p)
		}
		if err != nil {
			return s.issueError(err)
		}
		http.Redirect(w, r, "/issues/"+strconv.Itoa(issue.Number), http.StatusSeeOther)
		return nil
	}
	n, action, _ := issueRoute(r.URL.Path)
	expected, err := strconv.Atoi(form.Get("revision"))
	if err != nil || expected < 1 {
		return badRequest("The form is missing the issue revision. Reload the issue and try again.")
	}
	var issue issues.Issue
	switch action {
	case "edit":
		issue, err = s.issues.Edit(n, expected, form.Get("title"), form.Get("body"))
		var invalid *issues.InvalidError
		if errors.As(err, &invalid) {
			p := s.page(fmt.Sprintf("Edit #%d", n), "issues", revision{}, nil)
			p.Body = issueFormBody{Number: n, Revision: expected, Title: form.Get("title"), Body: form.Get("body"), Problem: invalid.Message}
			return s.renderStatus(w, http.StatusUnprocessableEntity, "issueform", p)
		}
	case "close":
		issue, err = s.issues.SetState(n, expected, issues.StateClosed)
	case "reopen":
		issue, err = s.issues.SetState(n, expected, issues.StateOpen)
	case "link":
		// Only a commit that a branch or tag reaches, in the verified ref
		// snapshot, can be linked; it is stored by its full ID.
		rev := strings.TrimSpace(form.Get("rev"))
		found, _, e := s.resolve(r.Context(), rev)
		var he *httpError
		if rev == "" || errors.As(e, &he) || errors.Is(e, errUnborn) {
			current, err := s.issues.Get(n)
			if err != nil {
				return s.issueError(err)
			}
			problem := fmt.Sprintf("No commit reachable from a branch or tag matches %q. Use a branch or tag name, HEAD, a full commit ID, or one of those followed by ~n.", rev)
			if rev == "" {
				problem = "Choose a commit to link."
			}
			return s.issuePage(w, r, http.StatusUnprocessableEntity, current, problem, rev)
		}
		if e != nil {
			return e
		}
		issue, err = s.issues.Link(n, expected, found.ID.String())
	case "unlink":
		issue, err = s.issues.Unlink(n, expected, form.Get("commit"))
	}
	if err != nil {
		return s.issueError(err)
	}
	http.Redirect(w, r, "/issues/"+strconv.Itoa(issue.Number), http.StatusSeeOther)
	return nil
}
