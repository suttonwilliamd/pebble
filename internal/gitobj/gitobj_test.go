package gitobj

import (
	"bytes"
	"compress/zlib"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestHashObjectMatchesGit(t *testing.T) {
	// Well-known names: `git hash-object` of an empty blob and of "hello\n".
	for _, c := range []struct{ data, want string }{{"", "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391"}, {"hello\n", "ce013625030ba8dba906f756967f9e9ca394464a"}} {
		if got := HashObject("blob", []byte(c.data)).String(); got != c.want {
			t.Fatalf("hash of %q: %s want %s", c.data, got, c.want)
		}
	}
	// The empty tree.
	if got := HashObject("tree", EncodeTree(nil)).String(); got != "4b825dc642cb6eb9a060e54bf8d69288fbee4904" {
		t.Fatalf("empty tree: %s", got)
	}
}

func TestTreeOrderTreatsDirectoriesAsSlashTerminated(t *testing.T) {
	var h Hash
	entries := []TreeEntry{{"40000", "a", h}, {"100644", "a.txt", h}, {"100644", "a-b", h}, {"100644", "b", h}}
	parsed, err := ParseTree(EncodeTree(entries))
	if err != nil {
		t.Fatal(err)
	}
	var names []string
	for _, e := range parsed {
		names = append(names, e.Name)
	}
	// '-' (0x2d) < '.' (0x2e) < '/' (0x2f): the directory "a" sorts as "a/".
	if strings.Join(names, ",") != "a-b,a.txt,a,b" {
		t.Fatalf("order: %v", names)
	}
}

func TestParseCommitKeepsMessageAndReportsExtraHeaders(t *testing.T) {
	raw := "tree 4b825dc642cb6eb9a060e54bf8d69288fbee4904\nparent ce013625030ba8dba906f756967f9e9ca394464a\n" +
		"author A U Thor <a@example.invalid> 1767000000 +0130\ncommitter C <c@example.invalid> 1767000001 -0700\n" +
		"gpgsig -----BEGIN-----\n line\n -----END-----\nencoding UTF-8\n\nsubject\n\nbody\n"
	c, err := ParseCommit([]byte(raw))
	if err != nil {
		t.Fatal(err)
	}
	if c.Author.Name != "A U Thor" || c.Author.Email != "a@example.invalid" || c.Author.Seconds != 1767000000 || c.Author.Offset != "+0130" ||
		c.Committer.Offset != "-0700" || len(c.Parents) != 1 || c.Message != "subject\n\nbody\n" || strings.Join(c.Extra, ",") != "gpgsig,encoding" {
		t.Fatalf("parsed: %+v", c)
	}
	// Without extra headers, encoding reproduces the original bytes exactly.
	plain := "tree 4b825dc642cb6eb9a060e54bf8d69288fbee4904\nauthor A <a@example.invalid> 1 +0000\ncommitter A <a@example.invalid> 1 +0000\n\nm\n"
	c, err = ParseCommit([]byte(plain))
	if err != nil || string(c.Encode()) != plain {
		t.Fatalf("round trip: %q %v", c.Encode(), err)
	}
	for _, bad := range []string{"", "tree x\n\nm", "tree 4b825dc642cb6eb9a060e54bf8d69288fbee4904\nauthor broken\ncommitter A <a@b> 1 +0000\n\nm"} {
		if _, err := ParseCommit([]byte(bad)); err == nil {
			t.Fatalf("accepted malformed commit %q", bad)
		}
	}
}

func TestDeltaApplicationIsBoundsChecked(t *testing.T) {
	base := []byte("0123456789")
	// size 10 -> 7: copy offset 2 length 3, insert "abcd".
	delta := []byte{10, 7, 0x80 | 0x01 | 0x10, 2, 3, 4, 'a', 'b', 'c', 'd'}
	out, err := applyDelta(base, delta)
	if err != nil || string(out) != "234abcd" {
		t.Fatalf("delta: %q %v", out, err)
	}
	for name, bad := range map[string][]byte{
		"base size":       {9, 7, 0x91, 2, 3, 4, 'a', 'b', 'c', 'd'},
		"copy past end":   {10, 3, 0x91, 9, 3},
		"result size":     {10, 9, 0x91, 2, 3},
		"insert past end": {10, 4, 4, 'a'},
		"reserved opcode": {10, 0, 0},
	} {
		if _, err := applyDelta(base, bad); err == nil {
			t.Fatalf("%s: accepted a malformed delta", name)
		}
	}
}

func TestCorruptLooseObjectIsRejected(t *testing.T) {
	dir := t.TempDir()
	w, err := Create(dir)
	if err != nil {
		t.Fatal(err)
	}
	h, err := w.Write("blob", []byte("hello\n"))
	if err != nil {
		t.Fatal(err)
	}
	if err = w.SetHead("refs/heads/main"); err != nil {
		t.Fatal(err)
	}
	r, err := Open(dir)
	if err != nil {
		t.Fatal(err)
	}
	if kind, data, err := r.Read(h); err != nil || kind != "blob" || string(data) != "hello\n" {
		t.Fatalf("read back: %s %q %v", kind, data, err)
	}
	// Replace the object's bytes with a different blob under the same name.
	var b bytes.Buffer
	z := zlib.NewWriter(&b)
	z.Write([]byte("blob 6\x00HELLO\n"))
	z.Close()
	p := filepath.Join(dir, "objects", h.String()[:2], h.String()[2:])
	os.Chmod(p, 0644)
	if err = os.WriteFile(p, b.Bytes(), 0644); err != nil {
		t.Fatal(err)
	}
	if _, _, err = r.Read(h); err == nil || !strings.Contains(err.Error(), "corrupt") {
		t.Fatalf("corrupt object accepted: %v", err)
	}
	var missing Hash
	if _, _, err = r.Read(missing); err == nil {
		t.Fatal("missing object read")
	}
}
