package web

import (
	"crypto/sha256"
	"fmt"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"regexp"
	"strings"
	"testing"

	"github.com/suttonwilliamd/pebble/internal/repository"
	"github.com/suttonwilliamd/pebble/internal/storev2"
)

type historyFixture struct {
	*fixture
	commits []storev2.ID // c1..c5
}

// a.txt is added (c1), modified (c2), untouched (c3), deleted (c4) and added
// again with CRLF bytes (c5), while data.bin changes only in c5.
func newHistoryFixture(t *testing.T) *historyFixture {
	t.Helper()
	root := filepath.Join(t.TempDir(), "history-repo")
	if err := os.Mkdir(root, 0755); err != nil {
		t.Fatal(err)
	}
	r, err := repository.Init(root)
	if err != nil {
		t.Fatal(err)
	}
	h := &historyFixture{}
	binary := func(seed byte) []byte {
		b := make([]byte, 4099)
		for i := range b {
			b[i] = byte(i*7) ^ seed
		}
		b[10] = 0
		return b
	}
	put(t, root, "a.txt", []byte("one\n"))
	put(t, root, "dir/keep.txt", []byte("keep\n"))
	put(t, root, "data.bin", binary(1))
	h.commits = append(h.commits, commitAll(t, r, "c1 add a"))
	put(t, root, "a.txt", []byte("two\n"))
	h.commits = append(h.commits, commitAll(t, r, "c2 change a"))
	put(t, root, "dir/keep.txt", []byte("kept\n"))
	h.commits = append(h.commits, commitAll(t, r, "c3 other file"))
	if err = os.Remove(filepath.Join(root, "a.txt")); err != nil {
		t.Fatal(err)
	}
	h.commits = append(h.commits, commitAll(t, r, "c4 delete a"))
	put(t, root, "a.txt", []byte("back\r\n"))
	put(t, root, "data.bin", binary(2))
	h.commits = append(h.commits, commitAll(t, r, "c5 restore a"))
	repo, handler := serve(t, root)
	h.fixture = &fixture{t: t, root: root, repo: repo, handler: handler}
	return h
}

var historyRow = regexp.MustCompile(`<span class="st st-[a-z]+">([a-z ]+)</span> <a class="subject" href="/commit\?rev=([^"]+)">([^<]+)</a>`)

func (h *historyFixture) rows(target string) string {
	h.t.Helper()
	body, _ := h.get(target, http.StatusOK)
	var out []string
	for _, m := range historyRow.FindAllStringSubmatch(body, -1) {
		out = append(out, m[1]+":"+strings.Fields(m[3])[0])
	}
	return strings.Join(out, ",")
}

func TestFileHistoryListsEveryChangeWithDiffs(t *testing.T) {
	h := newHistoryFixture(t)
	id := func(i int) string { return h.commits[i-1].String() }
	q := url.QueryEscape

	if got := h.rows("/history?path=a.txt"); got != "added:c5,deleted:c4,modified:c2,added:c1" {
		t.Fatalf("history of a.txt: %s", got)
	}
	if got := h.rows("/history?rev=" + q(id(3)) + "&path=a.txt"); got != "modified:c2,added:c1" {
		t.Fatalf("history at c3: %s", got)
	}
	if got := h.rows("/history?rev=HEAD~2&path=dir/keep.txt"); got != "modified:c3,added:c1" {
		t.Fatalf("history of dir/keep.txt: %s", got)
	}
	if got := h.rows("/history?path=data.bin"); got != "modified:c5,added:c1" {
		t.Fatalf("history of data.bin: %s", got)
	}
	page := h.contains("/history?path=a.txt", "4 changes", `href="/commit?path=a.txt&amp;rev=`+q(id(2))+`">diff</a>`,
		`href="/raw?download=1&amp;path=a.txt&amp;rev=`+q(id(5))+`">download</a>`, `href="/file?path=a.txt&amp;rev=`+q(id(2))+`">view</a>`)
	if strings.Contains(page, `href="/raw?download=1&amp;path=a.txt&amp;rev=`+q(id(4))) {
		t.Fatal("a deleted version offers a download")
	}
	// Each change's diff is the single-file commit diff.
	h.contains("/commit?rev="+q(id(2))+"&path=a.txt", "Showing only", `<td class="s">-</td><td class="t">one</td>`, `<td class="s">&#43;</td><td class="t">two</td>`)
	h.contains("/commit?rev="+q(id(4))+"&path=a.txt", "deleted", `<td class="s">-</td><td class="t">two</td>`)

	for target, status := range map[string]int{
		"/history":                       http.StatusBadRequest,
		"/history?path=../a.txt":         http.StatusBadRequest,
		"/history?path=.pebble/format":   http.StatusBadRequest,
		"/history?path=missing.txt":      http.StatusNotFound,
		"/history?path=dir":              http.StatusNotFound,
		"/history?path=a.txt&page=2":     http.StatusNotFound,
		"/history?path=a.txt&page=0":     http.StatusBadRequest,
		"/history?path=a.txt&rev=nope":   http.StatusNotFound,
		"/history?path=a.txt&rev=HEAD~9": http.StatusNotFound,
	} {
		h.get(target, status)
	}
	if body, _ := h.get("/history?path=dir", http.StatusNotFound); !strings.Contains(body, "is a directory") {
		t.Fatal("directory history should explain that it is a directory")
	}
}

func TestDownloadReturnsExactBytesOfTheSelectedRevision(t *testing.T) {
	h := newHistoryFixture(t)
	q := url.QueryEscape
	head := h.commits[4].String()
	// The file page's Download link pins the resolved commit, even for HEAD.
	h.contains("/file?path=a.txt", `href="/history?path=a.txt&amp;rev=HEAD">History</a>`, `href="/raw?download=1&amp;path=a.txt&amp;rev=`+q(head)+`"`)
	h.contains("/file?path=data.bin", `href="/raw?download=1&amp;path=data.bin&amp;rev=`+q(head)+`"`)

	expect := func(target string, want []byte) {
		t.Helper()
		body, header := h.get(target, http.StatusOK)
		sum := fmt.Sprintf("%x", sha256.Sum256(want))
		if body != string(want) || header.Get("Content-Type") != "application/octet-stream" || !strings.HasPrefix(header.Get("Content-Disposition"), "attachment;") ||
			header.Get("X-Pebble-SHA256") != sum || header.Get("Content-Length") != fmt.Sprint(len(want)) {
			t.Fatalf("%s: %d bytes %q, headers %v", target, len(body), body[:min(len(body), 20)], header)
		}
	}
	expect("/raw?rev="+q(head)+"&path=a.txt&download=1", []byte("back\r\n"))
	expect("/raw?rev="+q(h.commits[1].String())+"&path=a.txt&download=1", []byte("two\n"))
	expect("/raw?rev="+q(h.commits[0].String())+"&path=a.txt&download=1", []byte("one\n"))
	data, err := os.ReadFile(filepath.Join(h.root, "data.bin"))
	if err != nil {
		t.Fatal(err)
	}
	expect("/raw?rev="+q(head)+"&path=data.bin&download=1", data)
	// Raw text without download stays inline plain text, with the same checksum.
	body, header := h.get("/raw?path=a.txt", http.StatusOK)
	if body != "back\r\n" || header.Get("Content-Type") != "text/plain; charset=utf-8" || header.Get("X-Pebble-SHA256") != fmt.Sprintf("%x", sha256.Sum256([]byte(body))) {
		t.Fatalf("inline raw: %q %v", body, header)
	}
	h.get("/raw?path=a.txt&download=yes", http.StatusBadRequest)
	h.get("/raw?rev="+q(h.commits[3].String())+"&path=a.txt&download=1", http.StatusNotFound) // deleted at c4
}

func TestFileHistoryAndDownloadNeverModifyRepository(t *testing.T) {
	h := newHistoryFixture(t)
	before := capture(t, filepath.Dir(h.root))
	for _, target := range []string{"/history?path=a.txt", "/history?path=data.bin&page=1", "/history?path=dir", "/raw?path=data.bin&download=1", "/file?path=a.txt"} {
		for _, method := range []string{http.MethodGet, http.MethodHead, http.MethodPost} {
			request(h.handler, method, target, testHost)
		}
	}
	sameState(t, before, capture(t, filepath.Dir(h.root)))
}
