package web

import (
	"context"
	"errors"
	"fmt"
	"net/http"
	"strconv"

	"github.com/suttonwilliamd/pebble/internal/storev2"
)

// ancestry lists the commits reachable from id in pebble log order
// (depth-first, first parent first). Callers hold s.mu.
func (s *Server) ancestry(ctx context.Context, id storev2.ID) ([]storev2.ID, error) {
	var order []storev2.ID
	seen := map[storev2.ID]bool{}
	pending := []storev2.ID{id}
	for len(pending) > 0 {
		if err := ctx.Err(); err != nil {
			return nil, err
		}
		id := pending[len(pending)-1]
		pending = pending[:len(pending)-1]
		if seen[id] {
			continue
		}
		seen[id] = true
		order = append(order, id)
		c, err := s.commitData(id)
		if err != nil {
			return nil, err
		}
		for i := len(c.Parents) - 1; i >= 0; i-- {
			pending = append(pending, c.Parents[i])
		}
	}
	return order, nil
}

type fileChange struct {
	Commit  commitView
	Kind    string // added, modified, deleted, type changed
	Present bool   // the file exists after this commit
	Size    uint64
	Type    string
}

type fileHistoryBody struct {
	Path       string
	Crumbs     []crumb
	Changes    []fileChange
	Total      int
	Page       int
	Prev, Next int
}

// fileHistory lists the commits that added, changed, retyped or deleted one
// file, comparing each commit with its first parent as pebble show does.
func (s *Server) fileHistory(w http.ResponseWriter, r *http.Request) error {
	path, err := treePath(r)
	if err != nil {
		return err
	}
	if path == "" {
		return badRequest("A file path is required.")
	}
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
		return notFound("No commits yet", "This repository has no history to show.")
	}
	if err != nil {
		return err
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

	// Trees are immutable: look each one up once per request.
	type lookup struct {
		entry storev2.TreeEntry
		found bool
		dir   bool
	}
	cache := map[storev2.ID]lookup{}
	at := func(id storev2.ID, tree storev2.ID) (lookup, error) {
		if l, ok := cache[tree]; ok {
			return l, nil
		}
		entries, err := s.repo.CommitEntries(r.Context(), id)
		if err != nil {
			return lookup{}, err
		}
		e, found := find(entries, path)
		l := lookup{entry: e, found: found, dir: !found && hasDirectory(entries, path)}
		cache[tree] = l
		return l, nil
	}
	body := fileHistoryBody{Path: path, Crumbs: crumbs(path), Page: number}
	everDirectory := false
	for i, id := range order {
		after, err := at(id, commits[i].Tree)
		if err != nil {
			return err
		}
		everDirectory = everDirectory || after.dir
		before := lookup{}
		if parents := commits[i].Parents; len(parents) > 0 {
			parent, err := s.commitDataLocked(parents[0])
			if err != nil {
				return err
			}
			if before, err = at(parents[0], parent.Tree); err != nil {
				return err
			}
		}
		change := fileChange{Present: after.found}
		switch {
		case !after.found && !before.found:
			continue
		case after.found && before.found && after.entry == before.entry:
			continue
		case !before.found:
			change.Kind = "added"
		case !after.found:
			change.Kind = "deleted"
		case after.entry.Manifest == before.entry.Manifest:
			change.Kind = "type changed"
		default:
			change.Kind = "modified"
		}
		if after.found {
			change.Type = modeName(after.entry)
			if change.Size, _, err = s.repo.FileInfo(r.Context(), after.entry); err != nil {
				return err
			}
		}
		change.Commit = viewCommit(id, commits[i])
		body.Changes = append(body.Changes, change)
	}
	if len(body.Changes) == 0 {
		if everDirectory {
			return notFound("Not a file", fmt.Sprintf("%q is a directory. Choose a file inside it to see its history.", path))
		}
		return notFound("No history", fmt.Sprintf("No commit reachable from %s added, changed or deleted %q.", short(rev.ID), path))
	}
	body.Total = len(body.Changes)
	start := (number - 1) * logPageSize
	if start >= len(body.Changes) {
		return notFound("Page not found", "This history has fewer pages.")
	}
	end := start + logPageSize
	if end > len(body.Changes) {
		end = len(body.Changes)
	}
	if number > 1 {
		body.Prev = number - 1
	}
	if end < len(body.Changes) {
		body.Next = number + 1
	}
	body.Changes = body.Changes[start:end]
	p := s.page("History of "+path, "files", rev, snap).at("/history", path)
	p.Body = body
	return s.render(w, "filehistory", p)
}

// commitDataLocked is commitData for callers that do not hold s.mu.
func (s *Server) commitDataLocked(id storev2.ID) (storev2.CommitData, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.commitData(id)
}
