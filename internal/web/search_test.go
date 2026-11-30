package web

import (
	"html"
	"net/http"
	"net/url"
	"path/filepath"
	"regexp"
	"strings"
	"testing"
)

var fileResultLink = regexp.MustCompile(`<td><a href="/file\?path=(.*?)&amp;rev=([^"]+)">`)
var commitResultLink = regexp.MustCompile(`<a class="subject" href="/commit\?rev=([^"]+)">`)

func searchResults(t *testing.T, f *fixture, target string) (files, commits string) {
	t.Helper()
	body, _ := f.get(target, http.StatusOK)
	var fs, cs []string
	for _, m := range fileResultLink.FindAllStringSubmatch(body, -1) {
		p, _ := url.QueryUnescape(html.UnescapeString(m[1]))
		fs = append(fs, p)
	}
	for _, m := range commitResultLink.FindAllStringSubmatch(body, -1) {
		id, _ := url.QueryUnescape(m[1])
		cs = append(cs, id)
	}
	return strings.Join(fs, ","), strings.Join(cs, ",")
}

func TestSearchFindsFilesAndCommitMessages(t *testing.T) {
	f := newFixture(t)
	first, second := f.first.String(), f.second.String()

	files, commits := searchResults(t, f, "/search?q=MAIN")
	if files != "src/main.go" || commits != "" {
		t.Fatalf("q=MAIN: files %q commits %q", files, commits)
	}
	files, commits = searchResults(t, f, "/search?q=commit")
	if files != "" || commits != second+","+first {
		t.Fatalf("q=commit: files %q commits %q", files, commits)
	}
	// Message bodies are searched; the matching line is shown, highlighted and escaped.
	page := f.contains("/search?q=BOLD", `<mark>bold</mark>&lt;/b&gt; &amp; more`, "second commit")
	if _, commits = searchResults(t, f, "/search?q=BOLD"); commits != second {
		t.Fatalf("q=BOLD: %q (%s)", commits, page)
	}
	// Results are for the selected revision and link there.
	if files, _ = searchResults(t, f, "/search?q=page&rev=feature"); files != "docs/page.html" {
		t.Fatalf("q=page at feature: %q", files)
	}
	if files, _ = searchResults(t, f, "/search?q=page"); files != "" {
		t.Fatalf("q=page at HEAD (deleted there): %q", files)
	}
	f.contains("/search?q=page&rev=feature", `href="/file?path=docs%2Fpage.html&amp;rev=feature"`, `name="q" value="page"`, "permalink")
	if _, commits = searchResults(t, f, "/search?q=second&rev=feature"); commits != "" {
		t.Fatalf("a later commit matched at feature: %q", commits)
	}
	// Following a result opens the matching file or commit.
	f.contains("/file?path=src%2Fmain.go&rev=HEAD", "package main")
	f.contains("/commit?rev="+url.QueryEscape(second), "second commit")

	// Special characters are matched literally and escaped.
	if files, _ = searchResults(t, f, "/search?q="+url.QueryEscape("a&b '")); files != "odd/a&b 'q'.txt" {
		t.Fatalf("q=a&b: %q", files)
	}
	f.contains("/search?q="+url.QueryEscape("<script>"), "Results for “&lt;script&gt;”", "No file path contains", "No commit message contains")
	f.contains("/search", "Type part of a file name")
	f.contains("/search?q=+++", "Type part of a file name")
	f.contains("/", `<form class="search" method="get" action="/search"`)
	for target, status := range map[string]int{
		"/search?q=" + url.QueryEscape(strings.Repeat("x", 201)): http.StatusBadRequest,
		"/search?q=a%00b":      http.StatusBadRequest,
		"/search?q=a%0Ab":      http.StatusBadRequest,
		"/search?q=%FF":        http.StatusBadRequest,
		"/search?q=x&rev=nope": http.StatusNotFound,
		"/search?q=" + url.QueryEscape(f.dangling.String()[:20]) + "&rev=" + url.QueryEscape(f.dangling.String()): http.StatusNotFound,
	} {
		f.get(target, status)
	}
	// Unreferenced commits and untracked files are never searched.
	if body, _ := f.get("/search?q=dangling", http.StatusOK); strings.Contains(body, f.dangling.String()) {
		t.Fatal("an unreferenced commit was searched")
	}
	if files, _ = searchResults(t, f, "/search?q=secret"); files != "" {
		t.Fatalf("an untracked file was searched: %q", files)
	}

	before := capture(t, filepath.Dir(f.root))
	for _, q := range []string{"main", "commit", "<script>", ""} {
		for _, method := range []string{http.MethodGet, http.MethodHead, http.MethodPost} {
			request(f.handler, method, "/search?q="+url.QueryEscape(q), testHost)
		}
	}
	sameState(t, before, capture(t, filepath.Dir(f.root)))
}

func TestHighlightKeepsTextAndMarksMatches(t *testing.T) {
	for _, c := range []struct{ text, q, want string }{
		{"src/Main.go", "main", "src/[Main].go"},
		{"aAa", "a", "[a][A][a]"},
		{"none", "x", "none"},
		{"İstanbul", "i", "İstanbul"}, // case folding changes the byte length: shown unmarked
	} {
		var b strings.Builder
		for _, p := range highlight(c.text, c.q) {
			if p.Match {
				b.WriteString("[" + p.Text + "]")
			} else {
				b.WriteString(p.Text)
			}
		}
		if b.String() != c.want {
			t.Errorf("highlight(%q, %q) = %q want %q", c.text, c.q, b.String(), c.want)
		}
	}
}
