package main

import (
	"bufio"
	"io"
	"net/http"
	"net/url"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"runtime"
	"strings"
	"testing"
	"time"
)

// webProcess is one `pebble web` process started the way a user starts it.
type webProcess struct {
	t      *testing.T
	cmd    *exec.Cmd
	base   string
	client *http.Client
}

func startWeb(t *testing.T, bin, dir string, args ...string) *webProcess {
	t.Helper()
	cmd := exec.Command(bin, append([]string{"web", "--port", "0"}, args...)...)
	cmd.Dir = dir
	cmd.Env = []string{"PATH=", "SystemRoot=" + os.Getenv("SystemRoot")} // no Git, nothing else to run
	stdout, err := cmd.StdoutPipe()
	if err != nil {
		t.Fatal(err)
	}
	if err = cmd.Start(); err != nil {
		t.Fatal(err)
	}
	p := &webProcess{t: t, cmd: cmd, client: &http.Client{Timeout: 30 * time.Second, CheckRedirect: func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse }}}
	t.Cleanup(p.kill)
	found := make(chan string, 1)
	go func() {
		scanner := bufio.NewScanner(stdout)
		for scanner.Scan() {
			if line := scanner.Text(); strings.HasPrefix(line, "Open http://") {
				found <- strings.TrimSuffix(strings.TrimPrefix(line, "Open "), "/")
			}
		}
		close(found)
	}()
	select {
	case p.base = <-found:
	case <-time.After(30 * time.Second):
	}
	if !strings.HasPrefix(p.base, "http://127.0.0.1:") {
		t.Fatalf("server did not announce a loopback address: %q", p.base)
	}
	return p
}

// kill ends the process abruptly, as a crash or a closed terminal would.
func (p *webProcess) kill() {
	if p.cmd.ProcessState == nil {
		_ = p.cmd.Process.Kill()
		_ = p.cmd.Wait()
	}
}

func (p *webProcess) do(method, target string, form url.Values) (int, http.Header, string) {
	p.t.Helper()
	var body io.Reader
	if form != nil {
		body = strings.NewReader(form.Encode())
	}
	req, err := http.NewRequest(method, p.base+target, body)
	if err != nil {
		p.t.Fatal(err)
	}
	if form != nil {
		req.Header.Set("Content-Type", "application/x-www-form-urlencoded")
		req.Header.Set("Origin", p.base)
	}
	resp, err := p.client.Do(req)
	if err != nil {
		p.t.Fatal(err)
	}
	defer resp.Body.Close()
	data, err := io.ReadAll(resp.Body)
	if err != nil {
		p.t.Fatal(err)
	}
	return resp.StatusCode, resp.Header, string(data)
}

var formToken = regexp.MustCompile(`name="token" value="([0-9a-f]{64})"`)

func (p *webProcess) token() string {
	p.t.Helper()
	status, _, body := p.do("GET", "/issues/new", nil)
	m := formToken.FindStringSubmatch(body)
	if status != 200 || m == nil {
		p.t.Fatalf("new issue form: %d\n%s", status, body)
	}
	return m[1]
}

func TestWebWriteModeKeepsIssuesAcrossRestart(t *testing.T) {
	suffix := ""
	if runtime.GOOS == "windows" {
		suffix = ".exe"
	}
	bin := filepath.Join(t.TempDir(), "pebble"+suffix)
	build := exec.Command(filepath.Join(runtime.GOROOT(), "bin", "go"+suffix), "build", "-o", bin, ".")
	build.Env = append(os.Environ(), "GOTOOLCHAIN=local")
	if out, err := build.CombinedOutput(); err != nil {
		t.Fatalf("build actual CLI: %v\n%s", err, out)
	}
	root, elsewhere := filepath.Join(t.TempDir(), "issue repo"), t.TempDir()
	if err := os.Mkdir(root, 0755); err != nil {
		t.Fatal(err)
	}
	env := append(isolatedIdentityEnv(t), "PEBBLE_AUTHOR=Issue Fixture", "PEBBLE_EMAIL=issues@example.invalid")
	invoke := func(args ...string) string {
		t.Helper()
		cmd := exec.Command(bin, args...)
		cmd.Dir, cmd.Env = root, env
		out, err := cmd.CombinedOutput()
		if err != nil {
			t.Fatalf("%v: %v\n%s", args, err, out)
		}
		return string(out)
	}
	invoke("init")
	if err := os.WriteFile(filepath.Join(root, "notes.txt"), []byte("tracked\n"), 0644); err != nil {
		t.Fatal(err)
	}
	invoke("add", "notes.txt", ".pebbleignore")
	invoke("commit", "-m", "baseline")
	logBefore := invoke("log")

	web := startWeb(t, bin, elsewhere, "--write", root)
	create := func(p *webProcess, token, title string) (int, string) {
		t.Helper()
		status, h, _ := p.do("POST", "/issues/new", url.Values{"token": {token}, "title": {title}, "body": {"Filed from the CLI test.\nSecond line."}})
		return status, h.Get("Location")
	}
	firstToken := web.token()
	if status, location := create(web, firstToken, "Crash when opening <large> files"); status != http.StatusSeeOther || location != "/issues/1" {
		t.Fatalf("create: %d %q", status, location)
	}
	if status, _, body := web.do("GET", "/issues/1", nil); status != 200 || !strings.Contains(body, "Crash when opening &lt;large&gt; files") || !strings.Contains(body, "Second line.") {
		t.Fatalf("issue page: %d\n%s", status, body)
	}

	web.kill()
	web = startWeb(t, bin, elsewhere, "--write", root)
	if status, _, body := web.do("GET", "/issues/1", nil); status != 200 || !strings.Contains(body, "Crash when opening &lt;large&gt; files") || !strings.Contains(body, "Filed from the CLI test.\nSecond line.") {
		t.Fatalf("issue after restart: %d\n%s", status, body)
	}
	if status, _ := create(web, firstToken, "replayed form"); status != http.StatusForbidden {
		t.Fatalf("form from the previous process accepted: %d", status)
	}
	if status, location := create(web, web.token(), "Second"); status != http.StatusSeeOther || location != "/issues/2" {
		t.Fatalf("numbering after restart: %d %q", status, location)
	}

	// Link the fix commit, close, restart, and the link still opens its diff.
	head := regexp.MustCompile(`commit (pv2:commit:sha256:[0-9a-f]{64})`).FindStringSubmatch(logBefore)[1]
	revisionOf := func(p *webProcess) string {
		_, _, body := p.do("GET", "/issues/1", nil)
		return regexp.MustCompile(`name="revision" value="(\d+)"`).FindStringSubmatch(body)[1]
	}
	token := web.token()
	if status, _, body := web.do("POST", "/issues/1/link", url.Values{"token": {token}, "revision": {revisionOf(web)}, "rev": {"HEAD"}}); status != http.StatusSeeOther {
		t.Fatalf("link: %d\n%s", status, body)
	}
	if status, _, _ := web.do("POST", "/issues/1/close", url.Values{"token": {token}, "revision": {revisionOf(web)}}); status != http.StatusSeeOther {
		t.Fatalf("close: %d", status)
	}
	web.kill()
	web = startWeb(t, bin, elsewhere, "--write", root)
	diffLink := `href="/commit?rev=` + url.QueryEscape(head) + `"`
	if status, _, body := web.do("GET", "/issues/1", nil); status != 200 || !strings.Contains(body, diffLink) || !strings.Contains(body, "baseline") || !strings.Contains(body, "Closed") {
		t.Fatalf("linked issue after restart: %d\n%s", status, body)
	}
	if status, _, body := web.do("GET", "/commit?rev="+url.QueryEscape(head), nil); status != 200 || !strings.Contains(body, "notes.txt") || !strings.Contains(body, `href="/issues/1"`) {
		t.Fatalf("diff page from the issue: %d\n%s", status, body)
	}
	web.kill()

	// The default viewer shows issues but never accepts a change.
	viewer := startWeb(t, bin, elsewhere, root)
	if status, _, body := viewer.do("GET", "/issues", nil); status != 200 || !strings.Contains(body, "Second") || strings.Contains(body, `method="post"`) {
		t.Fatalf("read-only list: %d\n%s", status, body)
	}
	if status, _ := create(viewer, firstToken, "read-only write"); status != http.StatusMethodNotAllowed {
		t.Fatalf("read-only viewer accepted a write: %d", status)
	}
	viewer.kill()

	// History is untouched and the repository still verifies.
	if logAfter := invoke("log"); logAfter != logBefore {
		t.Fatalf("log changed:\n%s\n%s", logBefore, logAfter)
	}
	if out := invoke("status"); !strings.Contains(out, "Working tree clean") {
		t.Fatalf("status: %s", out)
	}
	invoke("fsck")
}
