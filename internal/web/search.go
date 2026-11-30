package web

import (
	"errors"
	"net/http"
	"strings"
	"unicode"
	"unicode/utf8"

	"github.com/suttonwilliamd/pebble/internal/storev2"
)

const (
	maxQuery         = 200
	maxFileResults   = 200
	maxCommitResults = 100
)

// part is a piece of displayed text; Match marks the searched-for text.
type part struct {
	Text  string
	Match bool
}

// highlight splits text around case-insensitive occurrences of query.
func highlight(text, query string) []part {
	lower, q := strings.ToLower(text), strings.ToLower(query)
	// ToLower can change byte lengths; fall back to no highlighting then.
	if len(lower) != len(text) || q == "" {
		return []part{{Text: text}}
	}
	var out []part
	for {
		i := strings.Index(lower, q)
		if i < 0 {
			break
		}
		if i > 0 {
			out = append(out, part{Text: text[:i]})
		}
		out = append(out, part{Text: text[i : i+len(q)], Match: true})
		text, lower = text[i+len(q):], lower[i+len(q):]
	}
	if text != "" {
		out = append(out, part{Text: text})
	}
	return out
}

type fileResult struct {
	Path  string
	Parts []part
	Kind  string
	Size  uint64
}

type commitResult struct {
	Commit commitView
	Parts  []part // the matching message line
}

type searchBody struct {
	Query         string
	Files         []fileResult
	Commits       []commitResult
	MoreFiles     int
	MoreCommits   int
	FilesSearched int
	CommitsSeen   int
	Unborn        bool
}

func validQuery(q string) error {
	if !utf8.ValidString(q) || utf8.RuneCountInString(q) > maxQuery || strings.ContainsFunc(q, unicode.IsControl) {
		return badRequest("Search for up to 200 characters of ordinary text.")
	}
	return nil
}

// search matches file paths in the selected revision's tree and the messages
// of the commits reachable from it, case-insensitively. Results link to the
// file at that revision or to the commit.
func (s *Server) search(w http.ResponseWriter, r *http.Request) error {
	q := strings.TrimSpace(r.URL.Query().Get("q"))
	if err := validQuery(q); err != nil {
		return err
	}
	rev, snap, err := s.resolve(r.Context(), r.URL.Query().Get("rev"))
	body := searchBody{Query: q, Unborn: errors.Is(err, errUnborn)}
	if err != nil && !body.Unborn {
		return err
	}
	title := "Search"
	if q != "" {
		title = "Search: " + q
	}
	p := s.page(title, "search", rev, snap)
	p.Query = q
	if q == "" || body.Unborn {
		p.Body = body
		return s.render(w, "search", p)
	}
	p = p.at("/search", "")
	p.Permalink = link("/search", "rev", p.ID, "q", q)
	needle := strings.ToLower(q)

	entries, err := s.repo.CommitEntries(r.Context(), rev.ID)
	if err != nil {
		return err
	}
	body.FilesSearched = len(entries)
	for _, e := range entries {
		if !strings.Contains(strings.ToLower(e.Path), needle) {
			continue
		}
		if len(body.Files) == maxFileResults {
			body.MoreFiles++
			continue
		}
		size, _, err := s.repo.FileInfo(r.Context(), e)
		if err != nil {
			return err
		}
		body.Files = append(body.Files, fileResult{Path: e.Path, Parts: highlight(e.Path, q), Kind: kind(e), Size: size})
	}

	s.mu.Lock()
	order, err := s.ancestry(r.Context(), rev.ID)
	if err != nil {
		s.mu.Unlock()
		return err
	}
	commits := make([]storev2.CommitData, len(order))
	for i, id := range order {
		commits[i] = s.commits[id]
	}
	s.mu.Unlock()
	body.CommitsSeen = len(order)
	for i, id := range order {
		if !strings.Contains(strings.ToLower(commits[i].Message), needle) {
			continue
		}
		if len(body.Commits) == maxCommitResults {
			body.MoreCommits++
			continue
		}
		line := commits[i].Message
		for _, l := range strings.Split(commits[i].Message, "\n") {
			if strings.Contains(strings.ToLower(l), needle) {
				line = l
				break
			}
		}
		body.Commits = append(body.Commits, commitResult{Commit: viewCommit(id, commits[i]), Parts: highlight(visible(line), q)})
	}
	p.Body = body
	return s.render(w, "search", p)
}
