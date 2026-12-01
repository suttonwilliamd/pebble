package repository

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"path"
	"path/filepath"
	"sort"
	"strings"
	"unicode/utf8"

	"github.com/suttonwilliamd/pebble/internal/gitobj"
	"github.com/suttonwilliamd/pebble/internal/storev2"
)

// GitImportResult summarizes an import.
type GitImportResult struct {
	Head           string            `json:"head"`
	Branches       map[string]string `json:"branches"`        // heads/<name> -> Pebble commit ID
	Tags           map[string]string `json:"tags"`            // tags/<name> -> Pebble commit ID
	Commits        map[string]string `json:"commits"`         // Git commit -> Pebble commit ID
	DroppedHeaders int               `json:"dropped_headers"` // signatures, encodings, mergetags
	// CommitterTimesDropped counts commits whose committer time differed
	// from the author time; Pebble keeps the author time for both.
	CommitterTimesDropped int      `json:"committer_times_dropped"`
	AnnotatedTags         int      `json:"annotated_tags_imported_as_lightweight"`
	SkippedTags           []string `json:"skipped_tags,omitempty"`
	IgnoredOtherRefs      int      `json:"ignored_other_refs"`
	FilesystemEntries     bool     `json:"symlinks"`
}

func representable(s string, message bool) bool {
	if !utf8.ValidString(s) || len(s) > 65535 {
		return false
	}
	for _, r := range s {
		if (r < 32 || r >= 127 && r <= 159) && !(message && (r == '\n' || r == '\t')) {
			return false
		}
	}
	return true
}

type gitImport struct {
	git     *gitobj.Repo
	repo    *Repository
	commits map[gitobj.Hash]storev2.ID
	blobs   map[gitobj.Hash]storev2.ID
	trees   map[gitobj.Hash][]storev2.TreeEntry // flat, relative to that tree
	probed  map[[32]byte]bool                   // path sets already checked on this filesystem
	result  *GitImportResult
	links   bool
}

// ImportGit creates a new Pebble repository at destination (which must not
// exist) from the branches and tags of the local Git repository at source.
// Git is not run. Paths, modes, bytes, authors, committers, times and messages
// are preserved; anything Pebble cannot represent is refused with the commit
// and path named, never silently changed.
func ImportGit(ctx context.Context, source, destination string) (out *GitImportResult, err error) {
	source, err = filepath.Abs(source)
	if err != nil {
		return nil, err
	}
	destination, err = filepath.Abs(destination)
	if err != nil {
		return nil, err
	}
	parent, err := exactDirectory(filepath.Dir(destination))
	if err != nil {
		return nil, err
	}
	if err = validPath(filepath.Base(destination)); err != nil {
		return nil, err
	}
	if insidePath(source, destination) || insidePath(destination, source) {
		return nil, fmt.Errorf("source/destination overlap")
	}
	if err = absentDestination(destination); err != nil {
		return nil, err
	}
	g, err := gitobj.Open(source)
	if err != nil {
		return nil, err
	}
	refs, headRef, err := g.Refs()
	if err != nil {
		return nil, err
	}
	result := &GitImportResult{Branches: map[string]string{}, Tags: map[string]string{}, Commits: map[string]string{}}
	branches, tags := map[string]gitobj.Hash{}, map[string]gitobj.Hash{}
	for name, h := range refs {
		switch {
		case strings.HasPrefix(name, "refs/heads/"):
			branch := strings.TrimPrefix(name, "refs/heads/")
			if !storev2.ValidBranch(branch) {
				return nil, fmt.Errorf("branch %q cannot be represented in Pebble", branch)
			}
			branches["heads/"+branch] = h
		case strings.HasPrefix(name, "refs/tags/"):
			tags["tags/"+strings.TrimPrefix(name, "refs/tags/")] = h
		default:
			result.IgnoredOtherRefs++
		}
	}
	if len(branches) == 0 {
		return nil, errors.New("the Git repository has no branches to import")
	}
	head := "heads/" + strings.TrimPrefix(headRef, "refs/heads/")
	if _, ok := branches[head]; !ok || !strings.HasPrefix(headRef, "refs/heads/") {
		return nil, errors.New("the Git repository's HEAD is not an existing branch; check out a branch in it first")
	}
	result.Head = head

	stage, err := os.MkdirTemp(parent, ".pebble-git-import-")
	if err != nil {
		return nil, err
	}
	defer func() {
		err = errors.Join(err, os.RemoveAll(stage))
		if err != nil {
			out = nil
		}
	}()
	root := filepath.Join(stage, "repository")
	if err = os.Mkdir(root, 0700); err != nil {
		return nil, err
	}
	repo, err := Init(root)
	if err != nil {
		return nil, err
	}
	// Every imported commit records its committer.
	if err = repo.store.EnableStaging(ctx); err != nil {
		return nil, err
	}
	m := &gitImport{git: g, repo: repo, commits: map[gitobj.Hash]storev2.ID{}, blobs: map[gitobj.Hash]storev2.ID{}, trees: map[gitobj.Hash][]storev2.TreeEntry{}, probed: map[[32]byte]bool{}, result: result}
	names := make([]string, 0, len(branches))
	for name := range branches {
		names = append(names, name)
	}
	sort.Strings(names)
	for _, name := range names {
		id, err := m.commit(ctx, branches[name])
		if err != nil {
			return nil, fmt.Errorf("branch %s: %w", strings.TrimPrefix(name, "heads/"), err)
		}
		if err = repo.store.UpdateRef(ctx, name, nil, id); err != nil {
			return nil, err
		}
		result.Branches[name] = id.String()
	}
	tagNames := make([]string, 0, len(tags))
	for name := range tags {
		tagNames = append(tagNames, name)
	}
	sort.Strings(tagNames)
	for _, name := range tagNames {
		target, annotated, err := m.peel(tags[name])
		if err != nil {
			return nil, fmt.Errorf("tag %s: %w", strings.TrimPrefix(name, "tags/"), err)
		}
		if target == (gitobj.Hash{}) || !storev2.ValidRef(name) {
			result.SkippedTags = append(result.SkippedTags, strings.TrimPrefix(name, "tags/"))
			continue
		}
		if annotated {
			result.AnnotatedTags++
		}
		id, err := m.commit(ctx, target)
		if err != nil {
			return nil, fmt.Errorf("tag %s: %w", strings.TrimPrefix(name, "tags/"), err)
		}
		if err = repo.store.UpdateRef(ctx, name, nil, id); err != nil {
			return nil, err
		}
		result.Tags[name] = id.String()
	}
	if err = repo.store.UpdateHead(ctx, "heads/main", head); err != nil {
		return nil, err
	}
	result.FilesystemEntries = m.links
	for h, id := range m.commits {
		result.Commits[h.String()] = id.String()
	}

	// Reopen and verify everything that was published, then restore HEAD's
	// files into the private working tree with the repository's own guards.
	repo, err = Open(root)
	if err != nil {
		return nil, err
	}
	actual, err := repo.store.ListRefs(ctx)
	if err != nil {
		return nil, err
	}
	if len(actual) != len(result.Branches)+len(result.Tags) {
		return nil, errors.New("imported ref catalog mismatch")
	}
	for name, id := range result.Branches {
		if actual[name].String() != id {
			return nil, fmt.Errorf("imported branch mismatch: %s", name)
		}
	}
	if gotHead, err := repo.GetHead(); err != nil || gotHead != head {
		return nil, errors.Join(errors.New("imported HEAD mismatch"), err)
	}
	if !measuresExecutable {
		entries, err := repo.TreeEntries()
		if err != nil {
			return nil, err
		}
		for _, e := range entries {
			if e.Executable {
				return nil, fmt.Errorf("the Git HEAD (%s) has executable files, starting with %s; this host cannot represent the executable bit, so Pebble cannot check them out here. Nothing was created. Import on Linux or macOS, or check out a branch without executable files in the Git repository first", strings.TrimPrefix(head, "heads/"), e.Path)
			}
		}
	}
	if err = restoreHeadInto(repo, root); err != nil {
		return nil, err
	}
	receipt, err := json.MarshalIndent(result, "", "  ")
	if err != nil {
		return nil, err
	}
	if err = os.WriteFile(filepath.Join(root, ".pebble", "git-import.json"), append(receipt, '\n'), 0600); err != nil {
		return nil, err
	}
	if err = ctx.Err(); err != nil {
		return nil, err
	}
	if err = absentDestination(destination); err != nil {
		return nil, err
	}
	if err = publishMigration(root, destination); err != nil {
		return nil, fmt.Errorf("import publication failed (inspect destination before retry): %w", err)
	}
	return result, nil
}

// restoreHeadInto writes HEAD's files into an empty working tree.
func restoreHeadInto(repo *Repository, root string) error {
	entries, err := repo.TreeEntries()
	if err != nil {
		return err
	}
	for _, entry := range entries {
		p, err := repo.safePath(entry.Path)
		if err != nil {
			return err
		}
		if err = os.MkdirAll(filepath.Dir(p), 0755); err != nil {
			return err
		}
		temporary, err := repo.stageFile(root, entry)
		if err != nil {
			return err
		}
		if err = os.Rename(temporary, p); err != nil {
			return err
		}
		matches, err := repo.matches(entry)
		if err != nil {
			return err
		}
		if !matches {
			return fmt.Errorf("restored HEAD file mismatch: %s", entry.Path)
		}
	}
	return nil
}

// peel follows annotated tags to a commit; a zero hash means "not a commit".
func (m *gitImport) peel(h gitobj.Hash) (gitobj.Hash, bool, error) {
	annotated := false
	for i := 0; i < 16; i++ {
		kind, data, err := m.git.Read(h)
		if err != nil {
			return gitobj.Hash{}, false, err
		}
		switch kind {
		case "commit":
			return h, annotated, nil
		case "tag":
			t, err := gitobj.ParseTag(data)
			if err != nil {
				return gitobj.Hash{}, false, err
			}
			h, annotated = t.Object, true
		default:
			return gitobj.Hash{}, false, nil
		}
	}
	return gitobj.Hash{}, false, errors.New("tag chain too long")
}

// commit imports h and its ancestry iteratively (histories can be deep).
func (m *gitImport) commit(ctx context.Context, start gitobj.Hash) (storev2.ID, error) {
	type frame struct {
		hash    gitobj.Hash
		commit  *gitobj.Commit
		visited bool
	}
	stack := []frame{{hash: start}}
	active := map[gitobj.Hash]bool{}
	for len(stack) > 0 {
		if err := ctx.Err(); err != nil {
			return storev2.ID{}, err
		}
		top := &stack[len(stack)-1]
		if _, done := m.commits[top.hash]; done {
			stack = stack[:len(stack)-1]
			continue
		}
		if top.commit == nil {
			if active[top.hash] {
				return storev2.ID{}, fmt.Errorf("commit cycle at %s", top.hash)
			}
			if len(m.commits)+len(active) >= storev2.MaxGraphObjects {
				return storev2.ID{}, errors.New("history is larger than Pebble's graph limit")
			}
			kind, data, err := m.git.Read(top.hash)
			if err != nil {
				return storev2.ID{}, err
			}
			if kind != "commit" {
				return storev2.ID{}, fmt.Errorf("%s is a %s, not a commit", top.hash, kind)
			}
			c, err := gitobj.ParseCommit(data)
			if err != nil {
				return storev2.ID{}, fmt.Errorf("commit %s: %w", top.hash, err)
			}
			top.commit = &c
			active[top.hash] = true
		}
		if !top.visited {
			top.visited = true
			c := top.commit
			for i := len(c.Parents) - 1; i >= 0; i-- {
				if _, done := m.commits[c.Parents[i]]; !done {
					stack = append(stack, frame{hash: c.Parents[i]})
				}
			}
			continue
		}
		c, hash := top.commit, top.hash
		stack = stack[:len(stack)-1]
		id, err := m.create(ctx, hash, c)
		if err != nil {
			return storev2.ID{}, err
		}
		m.commits[hash] = id
		delete(active, hash)
	}
	return m.commits[start], nil
}

func (m *gitImport) create(ctx context.Context, hash gitobj.Hash, c *gitobj.Commit) (storev2.ID, error) {
	where := "commit " + hash.String()
	switch {
	case len(c.Parents) > 64:
		return storev2.ID{}, fmt.Errorf("%s has more than 64 parents", where)
	case !representable(c.Author.Name, false) || !representable(c.Author.Email, false) || c.Author.Name == "" || c.Author.Email == "":
		return storev2.ID{}, fmt.Errorf("%s: author %q cannot be represented in Pebble (empty, too long, or contains control characters)", where, c.Author.String())
	case !representable(c.Committer.Name, false) || !representable(c.Committer.Email, false) || c.Committer.Name == "" || c.Committer.Email == "":
		return storev2.ID{}, fmt.Errorf("%s: committer %q cannot be represented in Pebble", where, c.Committer.String())
	case !representable(c.Message, true):
		return storev2.ID{}, fmt.Errorf("%s: its message is not UTF-8 text without control characters (for example carriage returns), or is over 64 KiB", where)
	}
	if len(c.Extra) > 0 {
		m.result.DroppedHeaders++
	}
	// Pebble records one commit time: the author's. A different committer
	// time is not representable and is counted, not silently kept.
	if c.Author.Seconds != c.Committer.Seconds || c.Author.Offset != c.Committer.Offset {
		m.result.CommitterTimesDropped++
	}
	tree, err := m.tree(ctx, c.Tree)
	if err != nil {
		return storev2.ID{}, fmt.Errorf("%s: %w", where, err)
	}
	parents := make([]storev2.ID, len(c.Parents))
	for i, p := range c.Parents {
		parents[i] = m.commits[p]
	}
	return m.repo.store.CreateCommit(ctx, storev2.CommitData{Tree: tree, Parents: parents, Author: c.Author.Name, Email: c.Author.Email,
		Seconds: c.Author.Seconds, Offset: c.Author.Offset, Message: c.Message, Committer: c.Committer.Name, CommitterEmail: c.Committer.Email})
}

// flat lists every file under the Git tree h with paths relative to it.
func (m *gitImport) flat(ctx context.Context, h gitobj.Hash, depth int) ([]storev2.TreeEntry, error) {
	if entries, ok := m.trees[h]; ok {
		return entries, nil
	}
	if depth > storev2.MaxGraphDepth {
		return nil, errors.New("directory nesting too deep")
	}
	kind, data, err := m.git.Read(h)
	if err != nil {
		return nil, err
	}
	if kind != "tree" {
		return nil, fmt.Errorf("%s is a %s, not a tree", h, kind)
	}
	items, err := gitobj.ParseTree(data)
	if err != nil {
		return nil, err
	}
	var out []storev2.TreeEntry
	for _, item := range items {
		if err = ctx.Err(); err != nil {
			return nil, err
		}
		switch item.Mode {
		case "40000", "040000":
			sub, err := m.flat(ctx, item.Hash, depth+1)
			if err != nil {
				return nil, err
			}
			for _, e := range sub {
				e.Path = item.Name + "/" + e.Path
				out = append(out, e)
			}
		case "100644", "100664", "100755", "120000":
			id, err := m.blob(ctx, item.Hash)
			if err != nil {
				return nil, fmt.Errorf("%s: %w", item.Name, err)
			}
			e := storev2.TreeEntry{Path: item.Name, Executable: item.Mode == "100755", Symlink: item.Mode == "120000", Manifest: id}
			if e.Symlink && !m.links {
				if err = m.repo.store.EnableFilesystem(ctx); err != nil {
					return nil, err
				}
				m.links = true
			}
			out = append(out, e)
		case "160000":
			return nil, fmt.Errorf("%s is a submodule; Pebble does not import submodules", item.Name)
		default:
			return nil, fmt.Errorf("%s has unsupported mode %s", item.Name, item.Mode)
		}
	}
	m.trees[h] = out
	return out, nil
}

func (m *gitImport) tree(ctx context.Context, h gitobj.Hash) (storev2.ID, error) {
	entries, err := m.flat(ctx, h, 0)
	if err != nil {
		return storev2.ID{}, err
	}
	entries = append([]storev2.TreeEntry(nil), entries...)
	sort.Slice(entries, func(i, j int) bool { return entries[i].Path < entries[j].Path })
	if err = validateEntries(entries); err != nil {
		return storev2.ID{}, err
	}
	// The host check depends only on which paths exist together, which changes
	// far less often than the trees themselves.
	names := sha256.New()
	for _, e := range entries {
		names.Write([]byte(e.Path))
		names.Write([]byte{0})
	}
	var key [32]byte
	copy(key[:], names.Sum(nil))
	if !m.probed[key] {
		probe, err := os.MkdirTemp(filepath.Dir(m.repo.root), "probe-")
		if err != nil {
			return storev2.ID{}, err
		}
		err = errors.Join(preflightFilesystemPaths(probe, entries), os.RemoveAll(probe))
		if err != nil {
			return storev2.ID{}, err
		}
		m.probed[key] = true
	}
	return m.repo.store.CreateTree(ctx, entries)
}

func (m *gitImport) blob(ctx context.Context, h gitobj.Hash) (storev2.ID, error) {
	if id, ok := m.blobs[h]; ok {
		return id, nil
	}
	kind, data, err := m.git.Read(h)
	if err != nil {
		return storev2.ID{}, err
	}
	if kind != "blob" {
		return storev2.ID{}, fmt.Errorf("%s is a %s, not a blob", h, kind)
	}
	id, err := m.repo.store.IngestFile(ctx, bytes.NewReader(data), nil)
	if err == nil {
		m.blobs[h] = id
	}
	return id, err
}

// GitExportResult summarizes an export.
type GitExportResult struct {
	Head        string
	Branches    map[string]string // refs/heads/<name> -> Git commit
	Tags        map[string]string // refs/tags/<name> -> Git commit
	Commits     int
	LossyTimes  int      // commits whose sub-second time Git cannot record
	SkippedTags []string // tags that do not point at commits
}

// ExportGit writes every branch and tag of r as a new bare Git repository at
// destination (which must not exist, nor be inside r's working tree).
func (r *Repository) ExportGit(ctx context.Context, destination string) (out *GitExportResult, err error) {
	destination, err = filepath.Abs(destination)
	if err != nil {
		return nil, err
	}
	parent, err := exactDirectory(filepath.Dir(destination))
	if err != nil {
		return nil, err
	}
	if insidePath(r.root, destination) {
		return nil, errors.New("export destination must be outside the repository's working tree")
	}
	if err = absentDestination(destination); err != nil {
		return nil, err
	}
	head, refs, err := r.BrowseState(ctx)
	if err != nil {
		return nil, err
	}
	if len(refs) == 0 {
		return nil, errors.New("nothing to export: the repository has no commits")
	}
	stage, err := os.MkdirTemp(parent, ".pebble-git-export-")
	if err != nil {
		return nil, err
	}
	defer func() {
		if err != nil {
			err = errors.Join(err, os.RemoveAll(stage))
			out = nil
		}
	}()
	w, err := gitobj.Create(stage)
	if err != nil {
		return nil, err
	}
	x := &gitExport{repo: r, w: w, commits: map[storev2.ID]gitobj.Hash{}, blobs: map[storev2.ID]gitobj.Hash{}}
	result := &GitExportResult{Branches: map[string]string{}, Tags: map[string]string{}}
	for _, ref := range refs {
		if ref.ID.Kind != storev2.Commit {
			result.SkippedTags = append(result.SkippedTags, strings.TrimPrefix(ref.Name, "tags/"))
			continue
		}
		h, err := x.commit(ctx, ref.ID)
		if err != nil {
			return nil, err
		}
		gitRef := "refs/" + ref.Name
		if err = w.SetRef(gitRef, h); err != nil {
			return nil, err
		}
		if strings.HasPrefix(ref.Name, "heads/") {
			result.Branches[gitRef] = h.String()
		} else {
			result.Tags[gitRef] = h.String()
		}
	}
	if err = w.SetHead("refs/" + head); err != nil {
		return nil, err
	}
	result.Head, result.Commits, result.LossyTimes = "refs/"+head, len(x.commits), x.lossy
	if err = ctx.Err(); err != nil {
		return nil, err
	}
	if err = absentDestination(destination); err != nil {
		return nil, err
	}
	if err = os.Rename(stage, destination); err != nil {
		return nil, err
	}
	return result, nil
}

type gitExport struct {
	repo    *Repository
	w       *gitobj.Writer
	commits map[storev2.ID]gitobj.Hash
	blobs   map[storev2.ID]gitobj.Hash
	lossy   int
}

func (x *gitExport) commit(ctx context.Context, start storev2.ID) (gitobj.Hash, error) {
	type frame struct {
		id      storev2.ID
		data    *storev2.CommitData
		visited bool
	}
	stack := []frame{{id: start}}
	for len(stack) > 0 {
		if err := ctx.Err(); err != nil {
			return gitobj.Hash{}, err
		}
		top := &stack[len(stack)-1]
		if _, done := x.commits[top.id]; done {
			stack = stack[:len(stack)-1]
			continue
		}
		if top.data == nil {
			c, err := x.repo.store.ReadCommit(ctx, top.id)
			if err != nil {
				return gitobj.Hash{}, err
			}
			top.data = &c
		}
		if !top.visited {
			top.visited = true
			for i := len(top.data.Parents) - 1; i >= 0; i-- {
				if _, done := x.commits[top.data.Parents[i]]; !done {
					stack = append(stack, frame{id: top.data.Parents[i]})
				}
			}
			continue
		}
		c, id := *top.data, top.id
		stack = stack[:len(stack)-1]
		tree, err := x.tree(ctx, id)
		if err != nil {
			return gitobj.Hash{}, err
		}
		out := gitobj.Commit{Tree: tree, Message: c.Message,
			Author: gitobj.Signature{Name: c.Author, Email: c.Email, Seconds: c.Seconds, Offset: c.Offset}}
		out.Committer = out.Author
		if c.Committer != "" {
			out.Committer.Name, out.Committer.Email = c.Committer, c.CommitterEmail
		}
		if c.Nanoseconds != 0 {
			x.lossy++
		}
		for _, p := range c.Parents {
			out.Parents = append(out.Parents, x.commits[p])
		}
		h, err := x.w.Write("commit", out.Encode())
		if err != nil {
			return gitobj.Hash{}, err
		}
		x.commits[id] = h
	}
	return x.commits[start], nil
}

// tree writes the nested Git trees for commit id's flat file list.
func (x *gitExport) tree(ctx context.Context, id storev2.ID) (gitobj.Hash, error) {
	entries, err := x.repo.CommitEntries(ctx, id)
	if err != nil {
		return gitobj.Hash{}, err
	}
	dirs := map[string][]gitobj.TreeEntry{"": nil}
	var names []string
	for _, e := range entries {
		blob, ok := x.blobs[e.Manifest]
		if !ok {
			var b bytes.Buffer
			if err = x.repo.CopyEntry(ctx, e, &b); err != nil {
				return gitobj.Hash{}, err
			}
			if blob, err = x.w.Write("blob", b.Bytes()); err != nil {
				return gitobj.Hash{}, err
			}
			x.blobs[e.Manifest] = blob
		}
		mode := "100644"
		switch {
		case e.Symlink:
			mode = "120000"
		case e.Executable:
			mode = "100755"
		}
		dir, name := path.Split(e.Path)
		dir = strings.TrimSuffix(dir, "/")
		dirs[dir] = append(dirs[dir], gitobj.TreeEntry{Mode: mode, Name: name, Hash: blob})
		for d := dir; d != ""; d = path.Dir(d) {
			if _, ok := dirs[d]; !ok {
				dirs[d] = nil
			}
			if path.Dir(d) == "." {
				break
			}
		}
	}
	for d := range dirs {
		names = append(names, d)
	}
	// Deepest directories first, so each parent sees its finished children.
	sort.Strings(names)
	sort.SliceStable(names, func(i, j int) bool {
		di, dj := depth(names[i]), depth(names[j])
		return di > dj
	})
	hashes := map[string]gitobj.Hash{}
	for _, d := range names {
		h, err := x.w.Write("tree", gitobj.EncodeTree(dirs[d]))
		if err != nil {
			return gitobj.Hash{}, err
		}
		hashes[d] = h
		if d == "" {
			continue
		}
		parent, name := path.Split(d)
		parent = strings.TrimSuffix(parent, "/")
		dirs[parent] = append(dirs[parent], gitobj.TreeEntry{Mode: "40000", Name: name, Hash: h})
	}
	return hashes[""], nil
}

// depth orders directories: "" (the root) is shallowest.
func depth(d string) int {
	if d == "" {
		return -1
	}
	return strings.Count(d, "/")
}
