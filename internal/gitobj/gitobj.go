// Package gitobj reads and writes Git's on-disk object format natively, so
// Pebble can import from and export to Git repositories without running Git.
//
// Reading supports loose objects, pack files (index v2, OFS and REF deltas),
// loose refs, packed-refs and symbolic HEAD, for SHA-1 repositories without
// alternates. Every object read is verified against its SHA-1 name. Writing
// produces loose objects and refs for a new bare repository.
package gitobj

import (
	"bytes"
	"compress/zlib"
	"crypto/sha1"
	"encoding/hex"
	"errors"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"sort"
	"strconv"
	"strings"
)

// MaxObjectBytes bounds one object held in memory.
const MaxObjectBytes = 1 << 30

// Hash is a SHA-1 object name.
type Hash [20]byte

func (h Hash) String() string { return hex.EncodeToString(h[:]) }

// ParseHash parses 40 lowercase or uppercase hexadecimal digits.
func ParseHash(s string) (Hash, error) {
	var h Hash
	if len(s) != 40 {
		return h, fmt.Errorf("invalid object name %q", s)
	}
	if _, err := hex.Decode(h[:], []byte(s)); err != nil {
		return h, fmt.Errorf("invalid object name %q", s)
	}
	return h, nil
}

// HashObject computes the name of an object of kind with data.
func HashObject(kind string, data []byte) Hash {
	h := sha1.New()
	fmt.Fprintf(h, "%s %d\x00", kind, len(data))
	h.Write(data)
	var out Hash
	copy(out[:], h.Sum(nil))
	return out
}

// Repo is a Git repository opened for reading.
type Repo struct {
	dir   string // the git directory (".git" or a bare repository)
	packs []*pack
}

// Open opens the Git repository at path: a working tree containing .git, or a
// bare repository. Linked worktrees, alternates and SHA-256 repositories are
// refused rather than partially read.
func Open(path string) (*Repo, error) {
	dir := path
	if info, err := os.Stat(filepath.Join(path, ".git")); err == nil {
		if !info.IsDir() {
			return nil, fmt.Errorf("%s/.git is a file (a linked worktree or submodule); import the main repository instead", path)
		}
		dir = filepath.Join(path, ".git")
	}
	for _, name := range []string{"HEAD", "objects", "refs"} {
		if _, err := os.Stat(filepath.Join(dir, name)); err != nil {
			return nil, fmt.Errorf("%s is not a Git repository (missing %s)", path, name)
		}
	}
	if config, err := os.ReadFile(filepath.Join(dir, "config")); err == nil {
		lower := strings.ToLower(string(config))
		if strings.Contains(lower, "objectformat") && strings.Contains(lower, "sha256") {
			return nil, errors.New("SHA-256 Git repositories are not supported")
		}
	}
	if _, err := os.Stat(filepath.Join(dir, "objects", "info", "alternates")); err == nil {
		return nil, errors.New("repositories that borrow objects through alternates are not supported; run git repack -a -d first")
	}
	r := &Repo{dir: dir}
	idx, err := filepath.Glob(filepath.Join(dir, "objects", "pack", "pack-*.idx"))
	if err != nil {
		return nil, err
	}
	sort.Strings(idx)
	for _, name := range idx {
		p, err := openPack(strings.TrimSuffix(name, ".idx"))
		if err != nil {
			return nil, fmt.Errorf("%s: %w", filepath.Base(name), err)
		}
		r.packs = append(r.packs, p)
	}
	return r, nil
}

// ErrMissing means an object is in neither a loose file nor a pack.
var ErrMissing = errors.New("object not found")

// Read returns an object's kind and contents, verified against h.
func (r *Repo) Read(h Hash) (string, []byte, error) {
	kind, data, err := r.read(h)
	if err != nil {
		return "", nil, err
	}
	if HashObject(kind, data) != h {
		return "", nil, fmt.Errorf("object %s is corrupt (content does not match its name)", h)
	}
	return kind, data, nil
}

func (r *Repo) read(h Hash) (string, []byte, error) {
	hex := h.String()
	f, err := os.Open(filepath.Join(r.dir, "objects", hex[:2], hex[2:]))
	if err == nil {
		defer f.Close()
		return readLoose(f)
	}
	if !errors.Is(err, os.ErrNotExist) {
		return "", nil, err
	}
	for _, p := range r.packs {
		if offset, ok := p.find(h); ok {
			return p.object(r, offset, 0)
		}
	}
	return "", nil, fmt.Errorf("%w: %s", ErrMissing, h)
}

func readLoose(f io.Reader) (string, []byte, error) {
	z, err := zlib.NewReader(f)
	if err != nil {
		return "", nil, err
	}
	defer z.Close()
	data, err := io.ReadAll(io.LimitReader(z, MaxObjectBytes+64))
	if err != nil {
		return "", nil, err
	}
	nul := bytes.IndexByte(data, 0)
	if nul < 0 {
		return "", nil, errors.New("malformed loose object header")
	}
	kind, size, ok := strings.Cut(string(data[:nul]), " ")
	n, err := strconv.Atoi(size)
	if !ok || err != nil || n != len(data)-nul-1 {
		return "", nil, errors.New("malformed loose object header")
	}
	return kind, data[nul+1:], nil
}

// Refs returns every branch and tag (loose and packed) and HEAD's symbolic
// target, such as "refs/heads/main" (empty when HEAD is detached).
func (r *Repo) Refs() (map[string]Hash, string, error) {
	refs := map[string]Hash{}
	if data, err := os.ReadFile(filepath.Join(r.dir, "packed-refs")); err == nil {
		for _, line := range strings.Split(strings.ReplaceAll(string(data), "\r\n", "\n"), "\n") {
			if line == "" || line[0] == '#' || line[0] == '^' {
				continue
			}
			hash, name, ok := strings.Cut(line, " ")
			if !ok {
				return nil, "", fmt.Errorf("malformed packed-refs line %q", line)
			}
			h, err := ParseHash(hash)
			if err != nil {
				return nil, "", err
			}
			refs[name] = h
		}
	} else if !errors.Is(err, os.ErrNotExist) {
		return nil, "", err
	}
	for _, space := range []string{"heads", "tags"} {
		base := filepath.Join(r.dir, "refs", space)
		err := filepath.WalkDir(base, func(p string, d os.DirEntry, err error) error {
			if errors.Is(err, os.ErrNotExist) && p == base {
				return filepath.SkipDir
			}
			if err != nil || d.IsDir() {
				return err
			}
			data, err := os.ReadFile(p)
			if err != nil {
				return err
			}
			rel, err := filepath.Rel(r.dir, p)
			if err != nil {
				return err
			}
			value := strings.TrimSpace(string(data))
			if strings.HasPrefix(value, "ref: ") {
				return nil // symbolic refs are not branches
			}
			h, err := ParseHash(value)
			if err != nil {
				return fmt.Errorf("ref %s: %w", filepath.ToSlash(rel), err)
			}
			refs[filepath.ToSlash(rel)] = h // loose refs override packed ones
			return nil
		})
		if err != nil {
			return nil, "", err
		}
	}
	data, err := os.ReadFile(filepath.Join(r.dir, "HEAD"))
	if err != nil {
		return nil, "", err
	}
	head := strings.TrimSpace(string(data))
	if target, ok := strings.CutPrefix(head, "ref: "); ok {
		return refs, target, nil
	}
	return refs, "", nil
}

// Signature is an author or committer line.
type Signature struct {
	Name, Email string
	Seconds     int64
	Offset      string // "+0100", exactly as recorded
}

func parseSignature(s string) (Signature, error) {
	lt := strings.Index(s, " <")
	gt := strings.LastIndex(s, "> ")
	if lt < 0 || gt < lt {
		return Signature{}, fmt.Errorf("malformed signature %q", s)
	}
	fields := strings.Fields(s[gt+2:])
	if len(fields) != 2 || len(fields[1]) != 5 || fields[1][0] != '+' && fields[1][0] != '-' {
		return Signature{}, fmt.Errorf("malformed signature time %q", s)
	}
	seconds, err := strconv.ParseInt(fields[0], 10, 64)
	if err != nil {
		return Signature{}, fmt.Errorf("malformed signature time %q", s)
	}
	return Signature{Name: s[:lt], Email: s[lt+2 : gt], Seconds: seconds, Offset: fields[1]}, nil
}

func (s Signature) String() string {
	return fmt.Sprintf("%s <%s> %d %s", s.Name, s.Email, s.Seconds, s.Offset)
}

// Commit is a parsed commit object.
type Commit struct {
	Tree              Hash
	Parents           []Hash
	Author, Committer Signature
	// Extra holds any other header (gpgsig, encoding, mergetag ...) by name.
	Extra   []string
	Message string
}

// ParseCommit parses a commit object's contents.
func ParseCommit(data []byte) (Commit, error) {
	var c Commit
	header, message, ok := bytes.Cut(data, []byte("\n\n"))
	if !ok {
		header, message = bytes.TrimSuffix(data, []byte("\n")), nil
	}
	c.Message = string(message)
	seenTree, seenAuthor, seenCommitter := false, false, false
	for _, line := range strings.Split(string(header), "\n") {
		if strings.HasPrefix(line, " ") {
			continue // continuation of the previous (extra) header
		}
		key, value, _ := strings.Cut(line, " ")
		var err error
		switch key {
		case "tree":
			c.Tree, err = ParseHash(value)
			seenTree = true
		case "parent":
			var p Hash
			p, err = ParseHash(value)
			c.Parents = append(c.Parents, p)
		case "author":
			c.Author, err = parseSignature(value)
			seenAuthor = true
		case "committer":
			c.Committer, err = parseSignature(value)
			seenCommitter = true
		default:
			c.Extra = append(c.Extra, key)
		}
		if err != nil {
			return c, err
		}
	}
	if !seenTree || !seenAuthor || !seenCommitter {
		return c, errors.New("commit is missing tree, author or committer")
	}
	return c, nil
}

// Encode serializes a commit without extra headers.
func (c Commit) Encode() []byte {
	var b bytes.Buffer
	fmt.Fprintf(&b, "tree %s\n", c.Tree)
	for _, p := range c.Parents {
		fmt.Fprintf(&b, "parent %s\n", p)
	}
	fmt.Fprintf(&b, "author %s\ncommitter %s\n\n%s", c.Author, c.Committer, c.Message)
	return b.Bytes()
}

// TreeEntry is one entry of a tree object.
type TreeEntry struct {
	Mode string // "100644", "100755", "120000", "40000" or "160000"
	Name string
	Hash Hash
}

// ParseTree parses a tree object's contents.
func ParseTree(data []byte) ([]TreeEntry, error) {
	var out []TreeEntry
	for len(data) > 0 {
		space := bytes.IndexByte(data, ' ')
		nul := bytes.IndexByte(data, 0)
		if space < 0 || nul < space || len(data) < nul+21 {
			return nil, errors.New("malformed tree")
		}
		e := TreeEntry{Mode: string(data[:space]), Name: string(data[space+1 : nul])}
		copy(e.Hash[:], data[nul+1:nul+21])
		out = append(out, e)
		data = data[nul+21:]
	}
	return out, nil
}

// EncodeTree serializes entries in Git's canonical order (a directory sorts
// as if its name ended with "/").
func EncodeTree(entries []TreeEntry) []byte {
	sorted := append([]TreeEntry(nil), entries...)
	key := func(e TreeEntry) string {
		if e.Mode == "40000" {
			return e.Name + "/"
		}
		return e.Name
	}
	sort.Slice(sorted, func(i, j int) bool { return key(sorted[i]) < key(sorted[j]) })
	var b bytes.Buffer
	for _, e := range sorted {
		fmt.Fprintf(&b, "%s %s\x00", e.Mode, e.Name)
		b.Write(e.Hash[:])
	}
	return b.Bytes()
}

// Tag is a parsed annotated tag object.
type Tag struct {
	Object Hash
	Type   string
}

// ParseTag parses the target of an annotated tag.
func ParseTag(data []byte) (Tag, error) {
	var t Tag
	header, _, _ := bytes.Cut(data, []byte("\n\n"))
	for _, line := range strings.Split(string(header), "\n") {
		key, value, _ := strings.Cut(line, " ")
		switch key {
		case "object":
			h, err := ParseHash(value)
			if err != nil {
				return t, err
			}
			t.Object = h
		case "type":
			t.Type = value
		}
	}
	if t.Type == "" {
		return t, errors.New("malformed tag")
	}
	return t, nil
}

// Writer writes a new bare repository.
type Writer struct{ dir string }

// Create makes a new bare repository in the empty or absent directory dir.
func Create(dir string) (*Writer, error) {
	for _, d := range []string{"objects/info", "objects/pack", "refs/heads", "refs/tags"} {
		if err := os.MkdirAll(filepath.Join(dir, filepath.FromSlash(d)), 0755); err != nil {
			return nil, err
		}
	}
	config := "[core]\n\trepositoryformatversion = 0\n\tfilemode = true\n\tbare = true\n"
	if err := os.WriteFile(filepath.Join(dir, "config"), []byte(config), 0644); err != nil {
		return nil, err
	}
	return &Writer{dir: dir}, nil
}

// Write stores an object (if not already present) and returns its name.
func (w *Writer) Write(kind string, data []byte) (Hash, error) {
	h := HashObject(kind, data)
	hex := h.String()
	p := filepath.Join(w.dir, "objects", hex[:2], hex[2:])
	if _, err := os.Stat(p); err == nil {
		return h, nil
	}
	if err := os.MkdirAll(filepath.Dir(p), 0755); err != nil {
		return h, err
	}
	var b bytes.Buffer
	z := zlib.NewWriter(&b)
	fmt.Fprintf(z, "%s %d\x00", kind, len(data))
	z.Write(data)
	if err := z.Close(); err != nil {
		return h, err
	}
	tmp := p + ".tmp"
	if err := os.WriteFile(tmp, b.Bytes(), 0444); err != nil {
		return h, err
	}
	return h, os.Rename(tmp, p)
}

// SetRef points ref (for example "refs/heads/main") at h.
func (w *Writer) SetRef(ref string, h Hash) error {
	p := filepath.Join(w.dir, filepath.FromSlash(ref))
	if err := os.MkdirAll(filepath.Dir(p), 0755); err != nil {
		return err
	}
	return os.WriteFile(p, []byte(h.String()+"\n"), 0644)
}

// SetHead makes HEAD a symbolic ref to ref.
func (w *Writer) SetHead(ref string) error {
	return os.WriteFile(filepath.Join(w.dir, "HEAD"), []byte("ref: "+ref+"\n"), 0644)
}
