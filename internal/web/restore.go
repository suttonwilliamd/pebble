package web

import (
	"errors"
	"fmt"
	"net/http"

	"github.com/suttonwilliamd/pebble/internal/repository"
)

type restoreRow struct {
	repository.RestoreChange
	WorkingSHA, TargetSHA string
	Anchor                string
}

type restoreBody struct {
	Rev, Path, Label string // Path is "." for the whole working tree
	Source           commitView
	Rows             []restoreRow
	Count            int // files that would change
	Fingerprint      string
	Blocked, Changed bool
	Diff             compareBody
	Problem          string
	Done             bool
	Restored         []restoreRow
}

// restorePath reads the selection shared by preview and confirmation.
func restorePath(values func(string) string) (string, error) {
	path := values("path")
	if path == "" || path == "." {
		return ".", nil
	}
	if repository.ValidTreePath(path) != nil {
		return "", badRequest("The path is not a valid repository-relative path.")
	}
	return path, nil
}

// planRestore resolves rev among published commits and previews the restore.
func (s *Server) planRestore(r *http.Request, rev, path string) (restoreBody, revision, *snapshot, error) {
	resolved, snap, err := s.resolve(r.Context(), rev)
	if errors.Is(err, errUnborn) {
		err = notFound("No commits yet", "There is nothing to restore from until the first commit.")
	}
	if err != nil {
		return restoreBody{}, revision{}, nil, err
	}
	preview, err := s.repo.PreviewRestore(r.Context(), resolved.ID.String(), path)
	if err != nil {
		fmt.Fprintf(s.errs, "pebble web: restore preview %q: %v\n", path, err)
		return restoreBody{}, revision{}, nil, &httpError{http.StatusConflict, "Cannot preview this restore",
			"Pebble cannot plan a restore of this path from this commit: it may be absent from the commit, HEAD and the index, or an interrupted operation needs pebble recover. Details were written to the terminal running pebble web."}
	}
	body := restoreBody{Rev: rev, Path: path, Label: path, Source: viewCommit(resolved.ID, resolved.Commit), Fingerprint: preview.Fingerprint, Blocked: preview.Blocked(), Changed: preview.Changed()}
	if path == "." {
		body.Label = "the whole working tree"
	}
	body.Diff = compareBody{Head: resolved.ID.String(), MaxBytes: s.inlineBytes, AllURL: link("/restore", "rev", resolved.ID.String(), "path", path)}
	for i, c := range preview.Changes {
		row := restoreRow{RestoreChange: c, Anchor: fmt.Sprintf("f%d", i+1)}
		if c.Working != nil {
			row.WorkingSHA = fmt.Sprintf("%x", c.Working.Sum)
		}
		if c.Target != nil {
			row.TargetSHA = fmt.Sprintf("%x", c.TargetSum)
		}
		body.Rows = append(body.Rows, row)
		if c.Action == "unchanged" || c.Action == "blocked" {
			continue
		}
		body.Count++
		d := fileDiff{Path: c.Path, Anchor: row.Anchor, Status: map[string]string{"replace": "modified", "create": "added", "delete": "deleted"}[c.Action]}
		var ad, bd []byte
		if c.Working != nil {
			d.Old = sideInfo{true, workingKind(c.Working), c.Working.Size, row.WorkingSHA}
			if c.Working.Size <= s.inlineBytes && !c.Working.Symlink {
				if ad, err = s.repo.WorkingBytes(c.Path, s.inlineBytes); err != nil {
					return restoreBody{}, revision{}, nil, err
				}
			}
		}
		if c.Target != nil {
			d.New = sideInfo{true, modeName(*c.Target), c.TargetSize, row.TargetSHA}
			if bd, _, _, err = s.read(r.Context(), *c.Target, s.inlineBytes); err != nil {
				return restoreBody{}, revision{}, nil, err
			}
		}
		switch {
		case c.Working != nil && (ad == nil && c.Working.Size > 0 || c.Working.Symlink) || c.Target != nil && bd == nil && c.TargetSize > 0:
			d.State = "large"
		case !isText(ad) || !isText(bd):
			d.State = "binary"
		default:
			textDiff(&d, ad, bd)
		}
		switch d.Status {
		case "added":
			body.Diff.Added++
		case "deleted":
			body.Diff.Deleted++
		default:
			body.Diff.Modified++
		}
		body.Diff.Files = append(body.Diff.Files, d)
	}
	body.Diff.Changed = body.Count
	return body, resolved, snap, nil
}

// restorePreview shows exactly what a restore would change. It never writes.
func (s *Server) restorePreview(w http.ResponseWriter, r *http.Request) error {
	if !s.write {
		return forbidden("Read-only", "This viewer is read-only. Restores can only be previewed and confirmed from a local pebble web --write session.")
	}
	q := r.URL.Query()
	path, err := restorePath(q.Get)
	if err != nil {
		return err
	}
	body, resolved, snap, err := s.planRestore(r, q.Get("rev"), path)
	if err != nil {
		return err
	}
	p := s.page("Restore preview", "files", resolved, snap)
	p.Body = body
	return s.render(w, "restore", p)
}

// restoreConfirm applies a previewed restore only if the working files still
// match the preview, then verifies that the restored paths match the source.
// localWrite has already admitted the request.
func (s *Server) restoreConfirm(w http.ResponseWriter, r *http.Request) error {
	form := r.PostForm
	path, err := restorePath(form.Get)
	if err != nil {
		return err
	}
	body, resolved, snap, err := s.planRestore(r, form.Get("rev"), path)
	if err != nil {
		return err
	}
	p := s.page("Restore", "files", resolved, snap)
	switch {
	case form.Get("fingerprint") != body.Fingerprint:
		body.Problem = "The working files changed after the preview was made, so nothing was restored. Review the updated preview below and confirm again."
		p.Body = body
		return s.renderStatus(w, http.StatusConflict, "restore", p)
	case body.Blocked:
		body.Problem = "This restore would be refused, so nothing was restored. Resolve the blocked paths first."
		p.Body = body
		return s.renderStatus(w, http.StatusConflict, "restore", p)
	case !body.Changed:
		body.Problem = "The working files already match the source; nothing was restored."
		p.Body = body
		return s.render(w, "restore", p)
	}
	if err = s.repo.RestoreFromContext(r.Context(), resolved.ID.String(), path); err != nil {
		fmt.Fprintf(s.errs, "pebble web: restore %q from %s: %v\n", path, resolved.ID, err)
		return &httpError{http.StatusConflict, "Restore did not complete",
			"Pebble refused or could not finish this restore. Run pebble status, and pebble recover if it reports an interrupted operation. Details were written to the terminal running pebble web."}
	}
	after, err := s.repo.PreviewRestore(r.Context(), resolved.ID.String(), path)
	if err != nil {
		return err
	}
	if after.Changed() {
		fmt.Fprintf(s.errs, "pebble web: restore %q from %s finished but files still differ\n", path, resolved.ID)
		return &httpError{http.StatusInternalServerError, "Restore not verified", "The restore finished, but some files still differ from the source. Run pebble status. Details were written to the terminal running pebble web."}
	}
	body.Done = true
	for _, row := range body.Rows {
		if row.Action != "unchanged" {
			body.Restored = append(body.Restored, row)
		}
	}
	p.Body = body
	return s.render(w, "restore", p)
}

// workingKind names a working file's type as modeName names a tree entry's.
func workingKind(f *repository.FileState) string {
	switch {
	case f.Symlink:
		return "symlink"
	case f.Executable:
		return "executable"
	}
	return "regular file"
}
