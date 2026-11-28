package main

import (
	"bufio"
	"io"
	"net"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"strings"
	"testing"
	"time"
)

// Runs the real binary the way a user does: `pebble web <repository>` from an
// unrelated directory, with an empty PATH so no Git (or any other program) can
// be started, then talks to it over a real socket.
func TestWebCommandServesExplicitRepositoryOnLoopbackOnly(t *testing.T) {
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
	root, elsewhere := filepath.Join(t.TempDir(), "served repo"), t.TempDir()
	if err := os.MkdirAll(filepath.Join(root, "sub"), 0755); err != nil {
		t.Fatal(err)
	}
	env := append(isolatedIdentityEnv(t), "PEBBLE_AUTHOR=Web Fixture", "PEBBLE_EMAIL=web@example.invalid")
	invoke := func(dir string, ok bool, args ...string) string {
		t.Helper()
		cmd := exec.Command(bin, args...)
		cmd.Dir, cmd.Env = dir, env
		out, err := cmd.CombinedOutput()
		if (err == nil) != ok {
			t.Fatalf("%v: %v\n%s", args, err, out)
		}
		return string(out)
	}
	invoke(root, true, "init")
	if err := os.WriteFile(filepath.Join(root, "sub", "hello.txt"), []byte("hello from pebble\n"), 0644); err != nil {
		t.Fatal(err)
	}
	invoke(root, true, "add", "sub/hello.txt")
	invoke(root, true, "commit", "-m", "served commit")

	// The repository is always an explicit argument and must be an exact root.
	for _, args := range [][]string{{"web"}, {"web", elsewhere}, {"web", filepath.Join(root, "sub")}, {"web", "--host", "0.0.0.0", root}, {"web", "--port", "70000", root}, {"web", root, root}} {
		if out := invoke(root, false, args...); !strings.Contains(out, "Error:") {
			t.Fatalf("%v: %s", args, out)
		}
	}

	server := exec.Command(bin, "web", "--port", "0", root)
	server.Dir = elsewhere
	server.Env = []string{"PATH=", "SystemRoot=" + os.Getenv("SystemRoot")}
	stdout, err := server.StdoutPipe()
	if err != nil {
		t.Fatal(err)
	}
	if err = server.Start(); err != nil {
		t.Fatal(err)
	}
	defer func() { _ = server.Process.Kill(); _ = server.Wait() }()
	base := ""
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
	case base = <-found:
	case <-time.After(30 * time.Second):
	}
	if !strings.HasPrefix(base, "http://127.0.0.1:") {
		t.Fatalf("server did not announce a loopback address: %q", base)
	}
	client := &http.Client{Timeout: 30 * time.Second}
	fetch := func(method, target, host string) (int, string) {
		t.Helper()
		req, err := http.NewRequest(method, base+target, nil)
		if err != nil {
			t.Fatal(err)
		}
		if host != "" {
			req.Host = host
		}
		resp, err := client.Do(req)
		if err != nil {
			t.Fatal(err)
		}
		defer resp.Body.Close()
		body, err := io.ReadAll(resp.Body)
		if err != nil {
			t.Fatal(err)
		}
		return resp.StatusCode, string(body)
	}
	if status, body := fetch("GET", "/", ""); status != 200 || !strings.Contains(body, "served commit") || !strings.Contains(body, "sub/") || !strings.Contains(body, "served repo") {
		t.Fatalf("home page: %d\n%s", status, body)
	}
	if status, body := fetch("GET", "/raw?path=sub/hello.txt", ""); status != 200 || body != "hello from pebble\n" {
		t.Fatalf("raw: %d %q", status, body)
	}
	if status, body := fetch("GET", "/raw?path=.pebble/format", ""); status != 400 || strings.Contains(body, "pebble-format") {
		t.Fatalf("metadata request: %d %q", status, body)
	}
	if status, _ := fetch("POST", "/", ""); status != 405 {
		t.Fatalf("POST: %d", status)
	}
	if status, body := fetch("GET", "/", "evil.example"); status != 403 || strings.Contains(body, "served commit") {
		t.Fatalf("foreign Host: %d", status)
	}

	// Not reachable through any non-loopback address of this machine.
	port := base[strings.LastIndexByte(base, ':')+1:]
	addrs, err := net.InterfaceAddrs()
	if err != nil {
		t.Fatal(err)
	}
	for _, addr := range addrs {
		network, ok := addr.(*net.IPNet)
		if !ok || network.IP.IsLoopback() || network.IP.To4() == nil {
			continue
		}
		conn, err := net.DialTimeout("tcp4", net.JoinHostPort(network.IP.String(), port), 2*time.Second)
		if err == nil {
			conn.Close()
			t.Fatalf("viewer accepted a connection on non-loopback address %s", network.IP)
		}
	}
}
