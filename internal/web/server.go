// Package web is a local browser for one Pebble format-2 repository.
//
// Boundaries: it serves only committed content reachable from a branch or tag,
// addressed by revision and repository-relative tree path. It never opens
// working-tree files or .pebble metadata by name and renders user content only
// as escaped text or as an inert download.
//
// It is read-only unless started in local write mode. Even then the only
// writable data is the repository's issue store (see package issues): files,
// history, refs and the index are never changed, and every write must pass the
// local-origin checks in localWrite.
package web

import (
	"bytes"
	"context"
	"embed"
	"errors"
	"fmt"
	"html/template"
	"io"
	"net"
	"net/http"
	"net/url"
	"path/filepath"
	"sort"
	"strconv"
	"strings"
	"sync"
	"time"
	"unicode/utf8"

	"github.com/suttonwilliamd/pebble/internal/issues"
	"github.com/suttonwilliamd/pebble/internal/repository"
	"github.com/suttonwilliamd/pebble/internal/storev2"
)

const (
	maxInlineBytes  = 1 << 20 // rendered file view and each diff side
	maxBufferedRaw  = 8 << 20 // raw responses verified in memory before sending
	maxDiffFiles    = 60      // per-file diffs rendered on one comparison page
	maxDiffLines    = 6000    // total rendered diff lines on one page
	maxReadmeBytes  = 256 << 10
	logPageSize     = 50
	requestTimeout  = 60 * time.Second
	maxRevisionText = 4200
)

//go:embed assets/pages.html assets/style.css
var assets embed.FS

type Server struct {
	repo  *repository.Repository
	name  string
	tmpl  *template.Template
	style []byte
	errs  io.Writer

	// Size limits; fixed in production, lowered by tests.
	inlineBytes, bufferedRaw uint64

	// Local write mode (nil issues store writer state means read-only).
	write  bool
	author string
	token  string // per-process form token; a restart invalidates open forms
	issues *issues.Store

	mu      sync.Mutex
	snap    *snapshot
	commits map[storev2.ID]storev2.CommitData // immutable objects: never invalidated
}

// snapshot is one consistent view of the published refs and what they reach.
type snapshot struct {
	stamp string
	head  string
	refs  []repository.Ref
	names map[string]storev2.ID
	reach map[storev2.ID]bool // commits reachable from a branch or tag
}

type httpError struct {
	status int
	title  string
	detail string
}

func (e *httpError) Error() string { return e.title }

func notFound(title, detail string) error { return &httpError{http.StatusNotFound, title, detail} }
func badRequest(detail string) error {
	return &httpError{http.StatusBadRequest, "Bad request", detail}
}

// Options configure a Server. The zero value is the read-only viewer, which is
// what any shared or public deployment must use.
type Options struct {
	// Write enables local write mode: issues can be created and changed by
	// same-origin form posts from this computer. Nothing else becomes writable.
	Write bool
	// Author is recorded on issues created in write mode (no accounts exist).
	Author string
}

// New builds a viewer for an already opened repository. Internal error details
// go to errs (never to the browser).
func New(repo *repository.Repository, errs io.Writer, options ...Options) (*Server, error) {
	s := &Server{repo: repo, name: filepath.Base(repo.RootPath()), errs: errs, commits: map[storev2.ID]storev2.CommitData{}, inlineBytes: maxInlineBytes, bufferedRaw: maxBufferedRaw}
	s.issues = issues.Open(repo.RootPath())
	if len(options) > 1 {
		return nil, errors.New("at most one Options value")
	}
	if len(options) == 1 && options[0].Write {
		token, err := newToken()
		if err != nil {
			return nil, err
		}
		s.write, s.author, s.token = true, options[0].Author, token
	}
	var err error
	if s.style, err = assets.ReadFile("assets/style.css"); err != nil {
		return nil, err
	}
	s.tmpl, err = template.New("pages").Funcs(template.FuncMap{
		"treeURL":    func(rev, path string) string { return link("/tree", "rev", rev, "path", path) },
		"fileURL":    func(rev, path string) string { return link("/file", "rev", rev, "path", path) },
		"rawURL":     func(rev, path string) string { return link("/raw", "rev", rev, "path", path) },
		"logURL":     func(rev string) string { return link("/log", "rev", rev) },
		"historyURL": func(rev, path string) string { return link("/history", "rev", rev, "path", path) },
		"historyPageURL": func(rev, path string, page int) string {
			return link("/history", "rev", rev, "path", path, "page", strconv.Itoa(page))
		},
		"commitPathURL": func(id, path string) string { return link("/commit", "rev", id, "path", path) },
		"searchURL":     func(rev, q string) string { return link("/search", "rev", rev, "q", q) },
		"restoreURL":    func(id, path string) string { return link("/restore", "rev", id, "path", path) },
		"downloadURL": func(id, path string) string {
			return link("/raw", "rev", id, "path", path, "download", "1")
		},
		"logPageURL": func(rev string, page int) string { return link("/log", "rev", rev, "page", strconv.Itoa(page)) },
		"commitURL":  func(rev string) string { return link("/commit", "rev", rev) },
		"compareURL": func(base, head, path string) string {
			return link("/compare", "base", base, "head", head, "path", path)
		},
		"issueURL":    func(n int) string { return "/issues/" + strconv.Itoa(n) },
		"when":        func(t time.Time) string { return t.Local().Format("2006-01-02 15:04 -0700") },
		"later":       func(a, b time.Time) bool { return a.After(b) },
		"add":         func(a, b int) int { return a + b },
		"visible":     visible,
		"visibleText": visibleText,
		"shortID": func(id string) string {
			if parsed, err := storev2.ParseID(id); err == nil {
				return short(parsed)
			}
			return id
		},
		"size": humanSize,
	}).ParseFS(assets, "assets/pages.html")
	return s, err
}

func link(path string, pairs ...string) string {
	q := url.Values{}
	for i := 0; i+1 < len(pairs); i += 2 {
		if pairs[i+1] != "" {
			q.Set(pairs[i], pairs[i+1])
		}
	}
	if len(q) == 0 {
		return path
	}
	return path + "?" + q.Encode()
}

// Handler serves the viewer for requests addressed to one of allowedHosts
// (exact Host header values such as "127.0.0.1:7417"). Anything else, including
// a DNS-rebinding name that resolves to loopback, is refused.
func (s *Server) Handler(allowedHosts ...string) http.Handler {
	hosts := map[string]bool{}
	for _, h := range allowedHosts {
		hosts[strings.ToLower(h)] = true
	}
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		h := w.Header()
		h.Set("Content-Security-Policy", "default-src 'none'; style-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'")
		h.Set("X-Content-Type-Options", "nosniff")
		h.Set("X-Frame-Options", "DENY")
		h.Set("Referrer-Policy", "same-origin") // no-referrer would make browsers send "Origin: null" on our own form posts
		h.Set("Cross-Origin-Resource-Policy", "same-origin")
		h.Set("Cache-Control", "no-store")
		if !hosts[strings.ToLower(r.Host)] {
			s.fail(w, r, &httpError{http.StatusForbidden, "Forbidden host", "This viewer only answers on its own loopback address."})
			return
		}
		ctx, cancel := context.WithTimeout(r.Context(), requestTimeout)
		defer cancel()
		r = r.WithContext(ctx)
		if r.Method == http.MethodPost && s.write && isWriteRoute(r.URL.Path) {
			if err := s.localWrite(w, r); err != nil {
				s.fail(w, r, err)
			} else if err = s.writeIssue(w, r); err != nil {
				s.fail(w, r, err)
			}
			return
		}
		if r.Method != http.MethodGet && r.Method != http.MethodHead {
			h.Set("Allow", "GET, HEAD")
			detail := "This viewer is read-only: only GET and HEAD are accepted."
			if s.write {
				detail = "Only GET and HEAD are accepted here. Only issue and restore forms can be submitted."
			}
			s.fail(w, r, &httpError{http.StatusMethodNotAllowed, "Read-only", detail})
			return
		}
		var err error
		if r.URL.Path == "/issues" || strings.HasPrefix(r.URL.Path, "/issues/") {
			if err = s.readIssues(w, r); err != nil {
				s.fail(w, r, err)
			}
			return
		}
		switch r.URL.Path {
		case "/", "/tree":
			err = s.tree(w, r)
		case "/file":
			err = s.file(w, r)
		case "/raw":
			err = s.raw(w, r)
		case "/log":
			err = s.log(w, r)
		case "/history":
			err = s.fileHistory(w, r)
		case "/search":
			err = s.search(w, r)
		case "/restore":
			err = s.restorePreview(w, r)
		case "/commit":
			err = s.commit(w, r)
		case "/compare":
			err = s.compare(w, r)
		case "/refs":
			err = s.refs(w, r)
		case "/-/style.css":
			h.Set("Content-Type", "text/css; charset=utf-8")
			_, err = w.Write(s.style)
		default:
			err = notFound("Page not found", "There is no page at this address.")
		}
		if err != nil {
			s.fail(w, r, err)
		}
	})
}

// LoopbackHosts returns the Host values a loopback listener answers to.
func LoopbackHosts(addr net.Addr) ([]string, error) {
	tcp, ok := addr.(*net.TCPAddr)
	if !ok || !tcp.IP.IsLoopback() {
		return nil, fmt.Errorf("refusing non-loopback listener %v", addr)
	}
	port := strconv.Itoa(tcp.Port)
	return []string{net.JoinHostPort(tcp.IP.String(), port), "localhost:" + port}, nil
}

type page struct {
	Repo, Title, Nav string
	Rev              string // revision expression carried in links
	ID               string // full resolved commit ID, when a revision is shown
	Short            string
	RefNames         []string
	// Revision switcher target: the same view at another revision.
	Action, ActionPath, Permalink string
	Body                          any
	// Query is the current search, shown in the header search box.
	Query string
	// Write mode: forms are shown and carry Token.
	Write bool
	Token string
}

func (p page) at(action, path string) page {
	p.Action, p.ActionPath, p.Permalink = action, path, link(action, "rev", p.ID, "path", path)
	return p
}

type errorBody struct {
	Status        int
	Title, Detail string
}

func (s *Server) fail(w http.ResponseWriter, r *http.Request, err error) {
	var he *httpError
	if !errors.As(err, &he) {
		if errors.Is(err, context.Canceled) {
			return
		}
		// Internal messages can name metadata paths; keep them on the console.
		fmt.Fprintf(s.errs, "pebble web: %s %s: %v\n", r.Method, r.URL.Path, err)
		he = &httpError{http.StatusInternalServerError, "Repository read failed", "Pebble could not read or verify this content. Details were written to the terminal running pebble web; run pebble fsck to check the repository."}
	}
	p := page{Title: he.title, Body: errorBody{he.status, he.title, he.detail}}
	if e := s.renderStatus(w, he.status, "error", p); e != nil {
		http.Error(w, he.title, he.status)
	}
}

// render executes into memory first so a failure never emits half a page.
func (s *Server) render(w http.ResponseWriter, name string, p page) error {
	return s.renderStatus(w, http.StatusOK, name, p)
}

func (s *Server) renderStatus(w http.ResponseWriter, status int, name string, p page) error {
	p.Repo, p.Write, p.Token = s.name, s.write, s.token
	var out bytes.Buffer
	if err := s.tmpl.ExecuteTemplate(&out, name, p); err != nil {
		return err
	}
	w.Header().Set("Content-Type", "text/html; charset=utf-8")
	w.WriteHeader(status)
	_, _ = w.Write(out.Bytes())
	return nil
}

// --- revisions -------------------------------------------------------------

func (s *Server) commitData(id storev2.ID) (storev2.CommitData, error) {
	if c, ok := s.commits[id]; ok {
		return c, nil
	}
	c, err := s.repo.GetCommit(id)
	if err == nil {
		s.commits[id] = c
	}
	return c, err
}

// current returns the verified ref snapshot, held under s.mu.
//
// Pebble verifies the complete object graph whenever it reads the catalog,
// which is far too slow per click. The catalog is therefore read and verified
// once, then reused until the store's cheap change stamp differs. There is no
// timed refresh: it would stall an ordinary request for a full verification.
// Content is still verified by the store on every read.
func (s *Server) current(ctx context.Context) (*snapshot, error) {
	stamp, err := s.repo.BrowseStamp()
	if err != nil {
		return nil, err
	}
	if s.snap != nil && s.snap.stamp == stamp {
		return s.snap, nil
	}
	head, refs, err := s.repo.BrowseState(ctx)
	if err != nil {
		return nil, err
	}
	// The stamp taken before the read is kept: a concurrent update is re-read.
	snap := &snapshot{stamp: stamp, head: head, refs: refs, names: map[string]storev2.ID{}, reach: map[storev2.ID]bool{}}
	var pending []storev2.ID
	for _, ref := range refs {
		snap.names[ref.Name] = ref.ID
		if ref.ID.Kind == storev2.Commit {
			pending = append(pending, ref.ID)
		}
	}
	for len(pending) > 0 {
		if err = ctx.Err(); err != nil {
			return nil, err
		}
		id := pending[len(pending)-1]
		pending = pending[:len(pending)-1]
		if snap.reach[id] {
			continue
		}
		snap.reach[id] = true
		c, err := s.commitData(id)
		if err != nil {
			return nil, err
		}
		pending = append(pending, c.Parents...)
	}
	s.snap = snap
	return snap, nil
}

type revision struct {
	Rev    string // expression as requested ("HEAD" when omitted)
	ID     storev2.ID
	Commit storev2.CommitData
}

var errUnborn = errors.New("unborn repository")

// resolve maps a revision expression to a commit that a branch or tag reaches.
// Unreachable or non-commit objects are reported exactly like missing ones.
func (s *Server) resolve(ctx context.Context, rev string) (revision, *snapshot, error) {
	if rev == "" {
		rev = "HEAD"
	}
	if len(rev) > maxRevisionText || strings.ContainsFunc(rev, func(r rune) bool { return r < 0x20 || r == 0x7f }) {
		return revision{}, nil, badRequest("The revision is not valid text.")
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	snap, err := s.current(ctx)
	if err != nil {
		return revision{}, nil, err
	}
	if len(snap.reach) == 0 {
		return revision{}, snap, errUnborn
	}
	id, ok, err := s.lookup(snap, rev)
	if err != nil {
		return revision{}, nil, err
	}
	if !ok {
		return revision{}, snap, notFound("Revision not found", fmt.Sprintf("No commit reachable from a branch or tag matches %q. Use HEAD, a branch or tag name, a full pv2:commit:sha256:… ID, or one of those followed by ~n or ^n.", rev))
	}
	c, err := s.commitData(id)
	return revision{rev, id, c}, snap, err
}

// lookup applies repository.ResolveRevision's grammar to the verified snapshot:
// HEAD, a full commit ID, an exact heads/ or tags/ ref, or an unambiguous short
// name, followed by any ~n / ^n parent steps. Unlike ResolveRevision it accepts
// only commits the snapshot's refs reach, and never re-verifies the graph.
func (s *Server) lookup(snap *snapshot, rev string) (storev2.ID, bool, error) {
	base := rev
	if i := strings.IndexAny(base, "~^"); i >= 0 {
		base = base[:i]
	}
	var id storev2.ID
	switch {
	case base == "HEAD":
		id = snap.names[snap.head]
	case strings.HasPrefix(base, "pv2:"):
		parsed, err := storev2.ParseID(base)
		if err != nil {
			return id, false, nil
		}
		id = parsed
	default:
		names := []string{"heads/" + base, "tags/" + base}
		if strings.HasPrefix(base, "heads/") || strings.HasPrefix(base, "tags/") {
			names = []string{base}
		}
		matches := 0
		for _, name := range names {
			if target, ok := snap.names[name]; ok {
				id = target
				matches++
			}
		}
		if matches != 1 {
			return id, false, nil
		}
	}
	if id.Kind != storev2.Commit || !snap.reach[id] {
		return id, false, nil
	}
	for suffix := rev[len(base):]; suffix != ""; {
		op := suffix[0]
		suffix = suffix[1:]
		digits := 0
		for digits < len(suffix) && suffix[digits] >= '0' && suffix[digits] <= '9' {
			digits++
		}
		count := uint64(1)
		if digits > 0 {
			n, err := strconv.ParseUint(suffix[:digits], 10, 32)
			if err != nil {
				return id, false, nil
			}
			count = n
		}
		suffix = suffix[digits:]
		if op != '~' && op != '^' || count > storev2.MaxGraphObjects {
			return id, false, nil
		}
		steps, parent := count, uint64(1)
		if op == '^' {
			parent = count
			if count > 0 {
				steps = 1
			}
		}
		for ; steps > 0; steps-- {
			c, err := s.commitData(id)
			if err != nil {
				return id, false, err
			}
			if parent > uint64(len(c.Parents)) {
				return id, false, nil
			}
			id = c.Parents[parent-1]
		}
	}
	return id, true, nil
}

func (s *Server) page(title, nav string, rev revision, snap *snapshot) page {
	p := page{Title: title, Nav: nav, Rev: rev.Rev}
	if rev.ID != (storev2.ID{}) {
		p.ID, p.Short = rev.ID.String(), short(rev.ID)
	}
	if snap != nil {
		for _, ref := range snap.refs {
			if ref.ID.Kind == storev2.Commit {
				p.RefNames = append(p.RefNames, displayRef(ref.Name))
			}
		}
	}
	return p
}

// displayRef is the short spelling when it is unambiguous for ResolveRevision.
func displayRef(name string) string { return strings.TrimPrefix(name, "heads/") }

func short(id storev2.ID) string { return fmt.Sprintf("%x", id.Digest[:5]) }

type commitView struct {
	ID, Short       string
	Subject, Body   string
	Author, Email   string
	Committer       string
	CommitterEmail  string
	When            string
	Parents         []parentView
	Tree            string
	DifferentCommit bool
}
type parentView struct{ ID, Short string }

func viewCommit(id storev2.ID, c storev2.CommitData) commitView {
	subject, body, _ := strings.Cut(c.Message, "\n")
	v := commitView{ID: id.String(), Short: short(id), Subject: subject, Body: strings.Trim(body, "\n"), Author: c.Author, Email: c.Email, Tree: c.Tree.String()}
	if c.Committer != "" && (c.Committer != c.Author || c.CommitterEmail != c.Email) {
		v.Committer, v.CommitterEmail, v.DifferentCommit = c.Committer, c.CommitterEmail, true
	}
	v.When = time.Unix(c.Seconds, int64(c.Nanoseconds)).UTC().Format("2006-01-02 15:04") + " UTC"
	if zone, err := time.Parse("-0700", c.Offset); err == nil {
		_, offset := zone.Zone()
		v.When = time.Unix(c.Seconds, int64(c.Nanoseconds)).In(time.FixedZone(c.Offset, offset)).Format("2006-01-02 15:04 ") + c.Offset
	}
	for _, p := range c.Parents {
		v.Parents = append(v.Parents, parentView{p.String(), short(p)})
	}
	return v
}

// --- paths and content -----------------------------------------------------

// treePath validates a repository-relative path parameter ("" is the root).
// It is only ever compared with verified tree entries, never opened on disk.
func treePath(r *http.Request) (string, error) {
	p := r.URL.Query().Get("path")
	if p == "" {
		return "", nil
	}
	if repository.ValidTreePath(p) != nil {
		return "", badRequest("The path is not a valid repository-relative path.")
	}
	return p, nil
}

type crumb struct{ Name, Path string }

func crumbs(path string) []crumb {
	var out []crumb
	if path == "" {
		return out
	}
	parts := strings.Split(path, "/")
	for i, part := range parts {
		out = append(out, crumb{part, strings.Join(parts[:i+1], "/")})
	}
	return out
}

func find(entries []storev2.TreeEntry, path string) (storev2.TreeEntry, bool) {
	for _, e := range entries {
		if e.Path == path {
			return e, true
		}
	}
	return storev2.TreeEntry{}, false
}

func hasDirectory(entries []storev2.TreeEntry, path string) bool {
	for _, e := range entries {
		if strings.HasPrefix(e.Path, path+"/") {
			return true
		}
	}
	return false
}

func kind(e storev2.TreeEntry) string {
	switch {
	case e.DirectoryLink:
		return "directory link"
	case e.Symlink:
		return "symlink"
	case e.Executable:
		return "executable"
	}
	return ""
}

func isText(b []byte) bool { return utf8.Valid(b) && bytes.IndexByte(b, 0) < 0 }

// read returns an entry's verified bytes when it is at most limit bytes long.
func (s *Server) read(ctx context.Context, e storev2.TreeEntry, limit uint64) (data []byte, size uint64, sum [32]byte, err error) {
	size, sum, err = s.repo.FileInfo(ctx, e)
	if err != nil || size > limit {
		return nil, size, sum, err
	}
	var b bytes.Buffer
	b.Grow(int(size))
	if err = s.repo.CopyEntry(ctx, e, &b); err != nil {
		return nil, size, sum, err
	}
	if b.Bytes() == nil {
		return []byte{}, size, sum, nil
	}
	return b.Bytes(), size, sum, nil
}

type treeRow struct {
	Name, Path, Kind string
	Dir              bool
	Size             uint64
}
type treeBody struct {
	Path       string
	Crumbs     []crumb
	Parent     string
	HasParent  bool
	Rows       []treeRow
	Latest     commitView
	Unborn     bool
	Files      int
	ReadmeName string
	Readme     []textLine
}

func (s *Server) tree(w http.ResponseWriter, r *http.Request) error {
	path, err := treePath(r)
	if err != nil {
		return err
	}
	rev, snap, err := s.resolve(r.Context(), r.URL.Query().Get("rev"))
	if errors.Is(err, errUnborn) {
		p := s.page("Files", "files", revision{}, snap)
		p.Body = treeBody{Unborn: true}
		return s.render(w, "tree", p)
	}
	if err != nil {
		return err
	}
	entries, err := s.repo.CommitEntries(r.Context(), rev.ID)
	if err != nil {
		return err
	}
	if path != "" {
		if _, ok := find(entries, path); ok {
			http.Redirect(w, r, link("/file", "rev", rev.Rev, "path", path), http.StatusFound)
			return nil
		}
		if !hasDirectory(entries, path) {
			return notFound("Path not found", fmt.Sprintf("%q does not exist at revision %s.", path, short(rev.ID)))
		}
	}
	prefix := ""
	if path != "" {
		prefix = path + "/"
	}
	body := treeBody{Path: path, Crumbs: crumbs(path), Latest: viewCommit(rev.ID, rev.Commit), Files: len(entries)}
	if i := strings.LastIndexByte(path, '/'); path != "" {
		body.HasParent = true
		if i >= 0 {
			body.Parent = path[:i]
		}
	}
	seen := map[string]bool{}
	for _, e := range entries {
		if !strings.HasPrefix(e.Path, prefix) {
			continue
		}
		rest := e.Path[len(prefix):]
		if name, _, nested := strings.Cut(rest, "/"); nested {
			if !seen[name] {
				seen[name] = true
				body.Rows = append(body.Rows, treeRow{Name: name, Path: prefix + name, Dir: true})
			}
			continue
		}
		size, _, err := s.repo.FileInfo(r.Context(), e)
		if err != nil {
			return err
		}
		body.Rows = append(body.Rows, treeRow{Name: rest, Path: e.Path, Kind: kind(e), Size: size})
		if lower := strings.ToLower(rest); body.ReadmeName == "" && !e.Symlink && (lower == "readme.md" || lower == "readme.txt" || lower == "readme") && size <= maxReadmeBytes {
			data, _, _, err := s.read(r.Context(), e, maxReadmeBytes)
			if err != nil {
				return err
			}
			if isText(data) && len(data) > 0 {
				body.ReadmeName = rest
				body.Readme, _ = numbered(data)
			}
		}
	}
	sort.SliceStable(body.Rows, func(i, j int) bool {
		if body.Rows[i].Dir != body.Rows[j].Dir {
			return body.Rows[i].Dir
		}
		return body.Rows[i].Name < body.Rows[j].Name
	})
	title := "Files"
	if path != "" {
		title = path
	}
	p := s.page(title, "files", rev, snap).at("/tree", path)
	p.Body = body
	return s.render(w, "tree", p)
}

type textLine struct {
	N    int
	Text string
}

// lineEndings names a text's terminator style: "LF", "CRLF", "mixed" or "".
func lineEndings(lines []string) string {
	lf, crlf := false, false
	for _, l := range lines {
		if strings.HasSuffix(l, "\r\n") {
			crlf = true
		} else if strings.HasSuffix(l, "\n") {
			lf = true
		}
	}
	switch {
	case lf && crlf:
		return "mixed"
	case crlf:
		return "CRLF"
	case lf:
		return "LF"
	}
	return ""
}

// shown is a line's display text. The carriage return of a uniformly CRLF file
// is part of its terminator and is reported once as the file's style; any other
// carriage return stays in the text, where visible() draws it.
func shown(line, style string) string {
	line = strings.TrimSuffix(line, "\n")
	if style == "CRLF" {
		line = strings.TrimSuffix(line, "\r")
	}
	return line
}

func numbered(data []byte) ([]textLine, string) {
	lines := splitLines(data)
	style := lineEndings(lines)
	out := make([]textLine, len(lines))
	for i, l := range lines {
		out[i] = textLine{i + 1, shown(l, style)}
	}
	return out, style
}

type fileBody struct {
	Path     string
	Crumbs   []crumb
	Kind     string
	Size     uint64
	SHA256   string
	State    string // "text", "empty", "binary", "large", "link"
	Lines    []textLine
	NoEOL    bool
	EOL      string
	Target   string
	MaxBytes uint64
}

// entry resolves rev+path to one file entry of a reachable commit.
func (s *Server) entry(r *http.Request) (revision, *snapshot, storev2.TreeEntry, error) {
	path, err := treePath(r)
	if err != nil {
		return revision{}, nil, storev2.TreeEntry{}, err
	}
	if path == "" {
		return revision{}, nil, storev2.TreeEntry{}, badRequest("A file path is required.")
	}
	rev, snap, err := s.resolve(r.Context(), r.URL.Query().Get("rev"))
	if errors.Is(err, errUnborn) {
		err = notFound("No commits yet", "This repository has no committed files to show.")
	}
	if err != nil {
		return revision{}, nil, storev2.TreeEntry{}, err
	}
	entries, err := s.repo.CommitEntries(r.Context(), rev.ID)
	if err != nil {
		return revision{}, nil, storev2.TreeEntry{}, err
	}
	e, ok := find(entries, path)
	if !ok {
		if hasDirectory(entries, path) {
			return rev, snap, storev2.TreeEntry{}, &httpError{http.StatusFound, "directory", link("/tree", "rev", rev.Rev, "path", path)}
		}
		return revision{}, nil, storev2.TreeEntry{}, notFound("Path not found", fmt.Sprintf("%q does not exist at revision %s.", path, short(rev.ID)))
	}
	return rev, snap, e, nil
}

func (s *Server) file(w http.ResponseWriter, r *http.Request) error {
	rev, snap, e, err := s.entry(r)
	var he *httpError
	if errors.As(err, &he) && he.status == http.StatusFound {
		http.Redirect(w, r, he.detail, http.StatusFound)
		return nil
	}
	if err != nil {
		return err
	}
	data, size, sum, err := s.read(r.Context(), e, s.inlineBytes)
	if err != nil {
		return err
	}
	body := fileBody{Path: e.Path, Crumbs: crumbs(e.Path), Kind: kind(e), Size: size, SHA256: fmt.Sprintf("%x", sum), MaxBytes: s.inlineBytes}
	switch {
	case e.Symlink && data != nil && isText(data):
		body.State, body.Target = "link", string(data)
	case data == nil:
		body.State = "large"
	case len(data) == 0:
		body.State = "empty"
	case !isText(data):
		body.State = "binary"
	default:
		body.State, body.NoEOL = "text", data[len(data)-1] != '\n'
		body.Lines, body.EOL = numbered(data)
	}
	p := s.page(e.Path, "files", rev, snap).at("/file", e.Path)
	p.Body = body
	return s.render(w, "file", p)
}

// raw sends literal bytes as inert content: plain text or an opaque download,
// never a type a browser would render or execute.
func (s *Server) raw(w http.ResponseWriter, r *http.Request) error {
	_, _, e, err := s.entry(r)
	var he *httpError
	if errors.As(err, &he) && he.status == http.StatusFound {
		return notFound("Not a file", "Raw content is only available for files.")
	}
	if err != nil {
		return err
	}
	download := false
	switch r.URL.Query().Get("download") {
	case "":
	case "1":
		download = true
	default:
		return badRequest("download must be 1 when given.")
	}
	data, size, sum, err := s.read(r.Context(), e, s.bufferedRaw)
	if err != nil {
		return err
	}
	h := w.Header()
	h.Set("Content-Security-Policy", "default-src 'none'; sandbox")
	h.Set("Content-Length", strconv.FormatUint(size, 10))
	// The stored whole-file checksum; the body is verified against it.
	h.Set("X-Pebble-SHA256", fmt.Sprintf("%x", sum))
	name := e.Path[strings.LastIndexByte(e.Path, '/')+1:]
	if data != nil && isText(data) && !download {
		h.Set("Content-Type", "text/plain; charset=utf-8")
		h.Set("Content-Disposition", "inline; filename*=UTF-8''"+url.PathEscape(name))
	} else {
		h.Set("Content-Type", "application/octet-stream")
		h.Set("Content-Disposition", "attachment; filename*=UTF-8''"+url.PathEscape(name))
	}
	if r.Method == http.MethodHead {
		return nil
	}
	if data != nil {
		_, _ = w.Write(data)
		return nil
	}
	// Too large to verify in memory first: stream, and cut the connection if
	// verification fails so a short body can never pass for the whole file.
	if err = s.repo.CopyEntry(r.Context(), e, w); err != nil {
		fmt.Fprintf(s.errs, "pebble web: raw %q aborted: %v\n", e.Path, err)
		panic(http.ErrAbortHandler)
	}
	return nil
}

// --- history ---------------------------------------------------------------

type logBody struct {
	Commits    []commitView
	Page       int
	Prev, Next int
	Total      int
	Unborn     bool
}

func (s *Server) log(w http.ResponseWriter, r *http.Request) error {
	number := 1
	if v := r.URL.Query().Get("page"); v != "" {
		n, err := strconv.Atoi(v)
		if err != nil || n < 1 || n > storev2.MaxGraphObjects {
			return badRequest("The page number is not valid.")
		}
		number = n
	}
	rev, snap, err := s.resolve(r.Context(), r.URL.Query().Get("rev"))
	if errors.Is(err, errUnborn) {
		p := s.page("History", "history", revision{}, snap)
		p.Body = logBody{Unborn: true}
		return s.render(w, "log", p)
	}
	if err != nil {
		return err
	}
	// Same order as pebble log: depth-first, first parent first.
	s.mu.Lock()
	var order []storev2.ID
	seen := map[storev2.ID]bool{}
	pending := []storev2.ID{rev.ID}
	for len(pending) > 0 {
		id := pending[len(pending)-1]
		pending = pending[:len(pending)-1]
		if seen[id] {
			continue
		}
		seen[id] = true
		order = append(order, id)
		c, e := s.commitData(id)
		if e != nil {
			s.mu.Unlock()
			return e
		}
		for i := len(c.Parents) - 1; i >= 0; i-- {
			pending = append(pending, c.Parents[i])
		}
	}
	body := logBody{Page: number, Total: len(order)}
	start := (number - 1) * logPageSize
	if start >= len(order) {
		s.mu.Unlock()
		return notFound("Page not found", "This history has fewer pages.")
	}
	end := start + logPageSize
	if end > len(order) {
		end = len(order)
	}
	for _, id := range order[start:end] {
		body.Commits = append(body.Commits, viewCommit(id, s.commits[id]))
	}
	s.mu.Unlock()
	if number > 1 {
		body.Prev = number - 1
	}
	if end < len(order) {
		body.Next = number + 1
	}
	p := s.page("History", "history", rev, snap).at("/log", "")
	p.Body = body
	return s.render(w, "log", p)
}

type refRow struct {
	Name, Rev, Kind string
	Current         bool
	Browsable       bool
	Commit          commitView
}
type refsBody struct {
	Head   string
	Rows   []refRow
	Unborn bool
}

func (s *Server) refs(w http.ResponseWriter, r *http.Request) error {
	s.mu.Lock()
	snap, err := s.current(r.Context())
	if err != nil {
		s.mu.Unlock()
		return err
	}
	body := refsBody{Head: displayRef(snap.head), Unborn: len(snap.refs) == 0}
	for _, ref := range snap.refs {
		row := refRow{Name: displayRef(ref.Name), Rev: displayRef(ref.Name), Kind: "branch", Current: ref.Name == snap.head}
		if strings.HasPrefix(ref.Name, "tags/") {
			row.Name, row.Rev, row.Kind = strings.TrimPrefix(ref.Name, "tags/"), ref.Name, "tag"
		}
		if ref.ID.Kind == storev2.Commit {
			if c, e := s.commitData(ref.ID); e == nil {
				row.Browsable, row.Commit = true, viewCommit(ref.ID, c)
			}
		}
		body.Rows = append(body.Rows, row)
	}
	s.mu.Unlock()
	p := s.page("Branches", "refs", revision{}, snap)
	p.Body = body
	return s.render(w, "refs", p)
}

// --- comparison ------------------------------------------------------------

type sideInfo struct {
	Present bool
	Kind    string
	Size    uint64
	SHA256  string
}
type fileDiff struct {
	Path   string
	Anchor string
	Single string // link to this file's diff alone
	Status string // added, deleted, modified, moved
	From   string // for moved: the old path (Path is the new one)
	// Ambiguous lists the other removed or added paths with identical bytes
	// when they prevent a unique move from being reported.
	Ambiguous []string
	Old, New  sideInfo
	State     string // text, binary, large, omitted, mode, moved
	Hunks     []diffHunk
	Added     int
	Removed   int
	Fallback  bool
	SameBytes bool
	// Line-ending style of each text side; a difference is reported in words
	// because the terminator itself is not drawn on every line.
	OldEOL, NewEOL string
}
type compareBody struct {
	Form                     bool
	Base, Head               string
	BaseView, HeadView       commitView
	EmptyBase                bool
	Path                     string
	Files                    []fileDiff
	Added, Deleted, Modified int
	Moved                    int
	Identical                bool
	Changed, Omitted         int
	AllURL                   string
	Problem                  string
	Unborn                   bool
	MaxBytes                 uint64
}

func modeName(e storev2.TreeEntry) string {
	if k := kind(e); k != "" {
		return k
	}
	return "regular file"
}

// diffTrees compares two flat trees. Renames are not inferred: a moved file is
// a deletion plus an addition. only limits rendering to one path.
func (s *Server) diffTrees(ctx context.Context, before, after []storev2.TreeEntry, only string, single func(path string) string, body *compareBody) error {
	old, next := map[string]storev2.TreeEntry{}, map[string]storev2.TreeEntry{}
	names := map[string]bool{}
	for _, e := range before {
		old[e.Path], names[e.Path] = e, true
	}
	for _, e := range after {
		next[e.Path], names[e.Path] = e, true
	}
	ordered := make([]string, 0, len(names))
	for name := range names {
		a, aok := old[name]
		b, bok := next[name]
		if aok && bok && a == b {
			continue
		}
		ordered = append(ordered, name)
	}
	sort.Strings(ordered)
	movedTo, movedFrom, ambiguous, err := s.moves(ctx, ordered, old, next)
	if err != nil {
		return err
	}
	lines := 0
	for i, name := range ordered {
		if err := ctx.Err(); err != nil {
			return err
		}
		if movedFrom[name] {
			continue // shown at its new path
		}
		a, aok := old[name]
		b, bok := next[name]
		d := fileDiff{Path: name, Anchor: "f" + strconv.Itoa(i+1), Status: "modified", Single: single(name), Ambiguous: ambiguous[name]}
		from, moved := movedTo[name]
		switch {
		case moved:
			d.Status, d.From = "moved", from
			a, aok = old[from]
			body.Moved++
		case !aok:
			d.Status = "added"
			body.Added++
		case !bok:
			d.Status = "deleted"
			body.Deleted++
		default:
			body.Modified++
		}
		if only != "" && only != name && only != d.From {
			continue
		}
		render := only == "" && len(body.Files)-body.Omitted < maxDiffFiles && lines < maxDiffLines || only != "" && (only == name || only == d.From)
		limit := s.inlineBytes
		if !render || moved {
			limit = 0 // metadata only
		}
		var ad, bd []byte
		var err error
		if aok {
			var sum [32]byte
			ad, d.Old.Size, sum, err = s.read(ctx, a, limit)
			if err != nil {
				return err
			}
			d.Old = sideInfo{true, modeName(a), d.Old.Size, fmt.Sprintf("%x", sum)}
		}
		if bok {
			var sum [32]byte
			bd, d.New.Size, sum, err = s.read(ctx, b, limit)
			if err != nil {
				return err
			}
			d.New = sideInfo{true, modeName(b), d.New.Size, fmt.Sprintf("%x", sum)}
		}
		d.SameBytes = aok && bok && d.Old.SHA256 == d.New.SHA256 && d.Old.Size == d.New.Size
		switch {
		case moved:
			d.State = "moved"
		case d.SameBytes:
			d.State = "mode"
		case !render:
			d.State = "omitted"
			body.Omitted++
		case aok && ad == nil && d.Old.Size > 0 || bok && bd == nil && d.New.Size > 0:
			d.State = "large"
		case !isText(ad) || !isText(bd):
			d.State = "binary"
		default:
			lines += textDiff(&d, ad, bd)
		}
		body.Files = append(body.Files, d)
	}
	body.Identical, body.Changed, body.AllURL = len(ordered) == 0, len(ordered)-len(movedFrom), single("")
	if only != "" && len(body.Files) == 0 {
		body.Problem = fmt.Sprintf("%q is the same on both sides, or absent from both.", only)
	}
	return nil
}

// textDiff fills d with the line diff of two texts and returns its line count.
func textDiff(d *fileDiff, ad, bd []byte) int {
	al, bl := splitLines(ad), splitLines(bd)
	script, minimal := editScript(al, bl)
	d.OldEOL, d.NewEOL = lineEndings(al), lineEndings(bl)
	for i := range script {
		l := &script[i]
		style := d.OldEOL
		if l.Kind == '+' {
			style = d.NewEOL
			d.Added++
		} else if l.Kind == '-' {
			d.Removed++
		}
		if style == "CRLF" {
			l.Text = strings.TrimSuffix(l.Text, "\r")
		}
	}
	d.State, d.Fallback, d.Hunks = "text", !minimal, hunks(script)
	lines := 0
	for _, h := range d.Hunks {
		lines += len(h.Lines)
	}
	return lines
}

// moves pairs removed and added paths whose entries have identical bytes and
// type. A pair is a move only when that content occurs exactly once among the
// removed paths and exactly once among the added paths; otherwise every such
// path is reported as ambiguous and left as a plain addition or removal.
func (s *Server) moves(ctx context.Context, ordered []string, old, next map[string]storev2.TreeEntry) (movedTo map[string]string, movedFrom map[string]bool, ambiguous map[string][]string, err error) {
	type content struct {
		size uint64
		sum  [32]byte
		kind string
	}
	removed, added := map[content][]string{}, map[content][]string{}
	for _, name := range ordered {
		a, aok := old[name]
		b, bok := next[name]
		if aok == bok {
			continue
		}
		e, side := a, removed
		if bok {
			e, side = b, added
		}
		size, sum, err := s.repo.FileInfo(ctx, e)
		if err != nil {
			return nil, nil, nil, err
		}
		c := content{size, sum, modeName(e)}
		side[c] = append(side[c], name)
	}
	movedTo, movedFrom, ambiguous = map[string]string{}, map[string]bool{}, map[string][]string{}
	for c, from := range removed {
		to := added[c]
		switch {
		case len(to) == 0:
		case len(from) == 1 && len(to) == 1:
			movedTo[to[0]], movedFrom[from[0]] = from[0], true
		default:
			all := append(append([]string(nil), from...), to...)
			sort.Strings(all)
			for _, p := range all {
				for _, other := range all {
					if other != p {
						ambiguous[p] = append(ambiguous[p], other)
					}
				}
			}
		}
	}
	return movedTo, movedFrom, ambiguous, nil
}

func (s *Server) compare(w http.ResponseWriter, r *http.Request) error {
	q := r.URL.Query()
	base, head := q.Get("base"), q.Get("head")
	path, err := treePath(r)
	if err != nil {
		return err
	}
	if base == "" || head == "" {
		// Both sides are always chosen explicitly; nothing is compared by default.
		_, snap, err := s.resolve(r.Context(), "HEAD")
		if err != nil && !errors.Is(err, errUnborn) {
			return err
		}
		p := s.page("Compare", "compare", revision{}, snap)
		p.Body = compareBody{Form: true, Base: base, Head: head, Unborn: errors.Is(err, errUnborn)}
		return s.render(w, "compare", p)
	}
	var revs [2]revision
	var snap *snapshot
	for i, rev := range []string{base, head} {
		revs[i], snap, err = s.resolve(r.Context(), rev)
		if errors.Is(err, errUnborn) {
			return notFound("No commits yet", "This repository has no revisions to compare.")
		}
		var he *httpError
		if errors.As(err, &he) && he.status == http.StatusNotFound {
			p := s.page("Compare", "compare", revision{}, snap)
			side := "base"
			if i == 1 {
				side = "head"
			}
			p.Body = compareBody{Form: true, Base: base, Head: head, Problem: "The " + side + " revision was not found. " + he.detail}
			return s.renderStatus(w, http.StatusNotFound, "compare", p)
		}
		if err != nil {
			return err
		}
	}
	before, err := s.repo.CommitEntries(r.Context(), revs[0].ID)
	if err != nil {
		return err
	}
	after, err := s.repo.CommitEntries(r.Context(), revs[1].ID)
	if err != nil {
		return err
	}
	body := compareBody{Base: base, Head: head, Path: path, BaseView: viewCommit(revs[0].ID, revs[0].Commit), HeadView: viewCommit(revs[1].ID, revs[1].Commit), MaxBytes: s.inlineBytes}
	single := func(name string) string { return link("/compare", "base", base, "head", head, "path", name) }
	if err = s.diffTrees(r.Context(), before, after, path, single, &body); err != nil {
		return err
	}
	p := s.page("Compare", "compare", revision{}, snap)
	p.Body = body
	return s.render(w, "compare", p)
}

type commitBody struct {
	Commit commitView
	Diff   compareBody
	Issues []issues.Issue // issues that link this commit
}

// commit inspects one revision and its change against the first parent (or the
// empty tree for a root commit).
func (s *Server) commit(w http.ResponseWriter, r *http.Request) error {
	rev, snap, err := s.resolve(r.Context(), r.URL.Query().Get("rev"))
	if errors.Is(err, errUnborn) {
		return notFound("No commits yet", "This repository has no revisions to inspect.")
	}
	if err != nil {
		return err
	}
	path, err := treePath(r)
	if err != nil {
		return err
	}
	after, err := s.repo.CommitEntries(r.Context(), rev.ID)
	if err != nil {
		return err
	}
	body := commitBody{Commit: viewCommit(rev.ID, rev.Commit), Issues: s.linkedIssues(rev.ID)}
	body.Diff = compareBody{Head: rev.ID.String(), HeadView: body.Commit, Path: path, EmptyBase: true, MaxBytes: s.inlineBytes}
	var before []storev2.TreeEntry
	if len(rev.Commit.Parents) > 0 {
		parent := rev.Commit.Parents[0]
		if before, err = s.repo.CommitEntries(r.Context(), parent); err != nil {
			return err
		}
		body.Diff.Base, body.Diff.EmptyBase = parent.String(), false
	}
	single := func(name string) string { return link("/commit", "rev", rev.ID.String(), "path", name) }
	if err = s.diffTrees(r.Context(), before, after, path, single, &body.Diff); err != nil {
		return err
	}
	p := s.page(body.Commit.Subject, "history", rev, snap)
	p.Body = body
	return s.render(w, "commit", p)
}

// --- text presentation -----------------------------------------------------

// visible makes characters that would otherwise be invisible or reorder the
// surrounding text (controls, bidirectional overrides) explicit. HTML escaping
// is separate and always done by html/template.
func visible(s string) string {
	plain := true
	for _, r := range s {
		if r != '\t' && (r < 0x20 || r == 0x7f || r >= 0x80 && hidden(r)) {
			plain = false
			break
		}
	}
	if plain {
		return s
	}
	var b strings.Builder
	for _, r := range s {
		switch {
		case r == '\t':
			b.WriteRune(r)
		case r < 0x20:
			b.WriteRune(0x2400 + r) // control pictures
		case r == 0x7f:
			b.WriteRune(0x2421)
		case hidden(r):
			fmt.Fprintf(&b, "⟨U+%04X⟩", r)
		default:
			b.WriteRune(r)
		}
	}
	return b.String()
}

// visibleText is visible for multi-line text: line breaks stay line breaks.
func visibleText(text string) string {
	lines := strings.Split(text, "\n")
	for i, line := range lines {
		lines[i] = visible(line)
	}
	return strings.Join(lines, "\n")
}

func hidden(r rune) bool {
	return r >= 0x80 && r <= 0x9f || r >= 0x200b && r <= 0x200f || r >= 0x202a && r <= 0x202e || r >= 0x2066 && r <= 0x2069 || r == 0xfeff
}

func humanSize(n uint64) string {
	switch {
	case n < 1024:
		return fmt.Sprintf("%d B", n)
	case n < 1<<20:
		return fmt.Sprintf("%.1f KiB", float64(n)/1024)
	case n < 1<<30:
		return fmt.Sprintf("%.1f MiB", float64(n)/(1<<20))
	}
	return fmt.Sprintf("%.1f GiB", float64(n)/(1<<30))
}
