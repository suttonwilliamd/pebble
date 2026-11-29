package web

import (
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
	if path == "/issues/new" {
		return true
	}
	_, action, ok := issueRoute(path)
	return ok && writeActions[action]
}

var writeActions = map[string]bool{"edit": true, "close": true, "reopen": true}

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
	Issue issues.Issue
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
		p := s.page(fmt.Sprintf("#%d %s", issue.Number, issue.Title), "issues", revision{}, nil)
		p.Body = issueBody{Issue: issue}
		return s.render(w, "issue", p)
	}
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
	}
	if err != nil {
		return s.issueError(err)
	}
	http.Redirect(w, r, "/issues/"+strconv.Itoa(issue.Number), http.StatusSeeOther)
	return nil
}
