package main

import (
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"strings"
	"testing"
)

// A real operating-system failure during `pebble checkout` must be reported
// with the step and path that failed and the state it left, and the repository
// must then be recoverable (or untouched and retryable).
func TestCheckoutFailureExplainsStepAndRecovers(t *testing.T) {
	if runtime.GOOS != "windows" && os.Geteuid() == 0 {
		t.Skip("root ignores directory permissions; the failure cannot be provoked")
	}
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
	root := t.TempDir()
	env := append(isolatedIdentityEnv(t), "PEBBLE_AUTHOR=Diagnostics", "PEBBLE_EMAIL=diagnostics@example.invalid")
	run := func(ok bool, args ...string) string {
		t.Helper()
		cmd := exec.Command(bin, args...)
		cmd.Dir, cmd.Env = root, env
		out, err := cmd.CombinedOutput()
		if (err == nil) != ok {
			t.Fatalf("pebble %v: %v\n%s", args, err, out)
		}
		return string(out)
	}
	put := func(name, data string) {
		t.Helper()
		p := filepath.Join(root, filepath.FromSlash(name))
		if err := os.MkdirAll(filepath.Dir(p), 0755); err != nil {
			t.Fatal(err)
		}
		if err := os.WriteFile(p, []byte(data), 0644); err != nil {
			t.Fatal(err)
		}
	}
	run(true, "init")
	put("dir/a.txt", "before\n")
	put("keep.txt", "keep\n")
	run(true, "add", ".")
	run(true, "commit", "-m", "before")
	run(true, "branch", "before")
	put("dir/a.txt", "after\n")
	run(true, "commit", "--all", "-m", "after")

	// Provoke a real failure on the file checkout must replace.
	target := filepath.Join(root, "dir", "a.txt")
	release := func() {}
	if runtime.GOOS == "windows" {
		held, err := os.Open(target) // no delete sharing: the file cannot be moved aside
		if err != nil {
			t.Fatal(err)
		}
		release = func() { held.Close() }
	} else {
		dir := filepath.Dir(target)
		if err := os.Chmod(dir, 0555); err != nil {
			t.Fatal(err)
		}
		release = func() { os.Chmod(dir, 0755) }
	}
	out := run(false, "checkout", "before")
	release()
	// Windows reports the held file; POSIX permission preflight refuses the
	// read-only directory before anything is touched. Either way the path is named.
	if !strings.Contains(out, "Error: checkout before: failed while ") || !strings.Contains(out, "dir/a.txt") && !strings.Contains(out, "directory dir ") {
		t.Fatalf("checkout error does not name the step and path:\n%s", out)
	}
	switch {
	case strings.Contains(out, "no working files were changed"):
		if got, _ := os.ReadFile(target); string(got) != "after\n" {
			t.Fatalf("reported untouched, but dir/a.txt is %q", got)
		}
		if status := run(true, "status"); !strings.Contains(status, "On branch main") || !strings.Contains(status, "Working tree clean") {
			t.Fatalf("status after a clean failure:\n%s", status)
		}
		run(true, "checkout", "before") // retry once the cause is gone
	case strings.Contains(out, "run pebble recover"):
		if status := run(false, "status"); !strings.Contains(status, "recover") {
			t.Fatalf("status does not point to recovery:\n%s", status)
		}
		run(true, "recover")
	default:
		t.Fatalf("checkout error does not say what state it left:\n%s", out)
	}
	status := run(true, "status")
	got, _ := os.ReadFile(target)
	switch {
	case strings.Contains(status, "On branch before") && string(got) == "before\n":
	case strings.Contains(status, "On branch main") && string(got) == "after\n":
	default:
		t.Fatalf("inconsistent state: %s with dir/a.txt %q", status, got)
	}
	if !strings.Contains(status, "Working tree clean") {
		t.Fatalf("working tree not clean:\n%s", status)
	}
	run(true, "fsck")
	t.Logf("reported: %s", strings.TrimSpace(out))
}
