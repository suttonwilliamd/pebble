package main

import (
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"strings"
	"testing"
	"time"
)

// The behaviours proposed for the legacy engine in PR #5 ("useful working-tree
// status and shared ignore handling"), checked against the format-2 CLI that
// replaced it: content-hash change detection, branch-correct status, refusal
// to create or repair metadata, strict errors for damaged refs, shared ignore
// rules that never hide tracked files, and failed writes that never move HEAD.
func TestStatusScenariosFromLegacyPR5(t *testing.T) {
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
	env := append(isolatedIdentityEnv(t), "PEBBLE_AUTHOR=Status Fixture", "PEBBLE_EMAIL=status@example.invalid")
	run := func(dir string, ok bool, args ...string) string {
		t.Helper()
		cmd := exec.Command(bin, args...)
		cmd.Dir, cmd.Env = dir, env
		out, err := cmd.CombinedOutput()
		if (err == nil) != ok {
			t.Fatalf("pebble %v: %v\n%s", args, err, out)
		}
		return string(out)
	}
	put := func(dir, name string, data []byte) {
		t.Helper()
		p := filepath.Join(dir, filepath.FromSlash(name))
		if err := os.MkdirAll(filepath.Dir(p), 0755); err != nil {
			t.Fatal(err)
		}
		if err := os.WriteFile(p, data, 0644); err != nil {
			t.Fatal(err)
		}
	}
	lines := func(out string) map[string]bool {
		set := map[string]bool{}
		for _, line := range strings.Split(strings.ReplaceAll(out, "\r\n", "\n"), "\n") {
			set[line] = true
		}
		return set
	}
	expect := func(out string, present []string, absent ...string) {
		t.Helper()
		got := lines(out)
		for _, want := range present {
			if !got[want] {
				t.Fatalf("missing %q in status:\n%s", want, out)
			}
		}
		for _, not := range absent {
			if strings.Contains(out, not) {
				t.Fatalf("unexpected %q in status:\n%s", not, out)
			}
		}
	}

	t.Run("added, modified, deleted and same-size binary edits", func(t *testing.T) {
		dir := t.TempDir()
		run(dir, true, "init")
		put(dir, "asset.bin", []byte{0, 255, 1})
		put(dir, "remove.txt", []byte("gone"))
		put(dir, "debug.log", []byte("ignored by the default .pebbleignore"))
		expect(run(dir, true, "status"), []string{"On branch main", "?? asset.bin", "?? remove.txt", "?? .pebbleignore"}, "debug.log")
		run(dir, true, "add", ".")
		run(dir, true, "commit", "-m", "initial snapshot")
		expect(run(dir, true, "status"), []string{"Working tree clean"})

		// Same size, same modification time: only the content hash differs.
		info, err := os.Stat(filepath.Join(dir, "asset.bin"))
		if err != nil {
			t.Fatal(err)
		}
		put(dir, "asset.bin", []byte{0, 255, 2})
		if err = os.Chtimes(filepath.Join(dir, "asset.bin"), info.ModTime(), info.ModTime()); err != nil {
			t.Fatal(err)
		}
		put(dir, "nested/new.txt", []byte("new"))
		if err = os.Remove(filepath.Join(dir, "remove.txt")); err != nil {
			t.Fatal(err)
		}
		expect(run(dir, true, "status"), []string{" M asset.bin", "?? nested/new.txt", " D remove.txt"})
		run(dir, true, "add", ".")
		run(dir, true, "commit", "-m", "updated binary and files")
		expect(run(dir, true, "status"), []string{"Working tree clean"})
	})

	t.Run("status follows the checked-out branch", func(t *testing.T) {
		dir := t.TempDir()
		run(dir, true, "init")
		put(dir, "file.txt", []byte("main"))
		run(dir, true, "add", ".")
		run(dir, true, "commit", "-m", "main")
		run(dir, true, "branch", "feature")
		run(dir, true, "checkout", "feature")
		put(dir, "file.txt", []byte("feature"))
		run(dir, true, "commit", "--all", "-m", "feature")
		expect(run(dir, true, "status"), []string{"On branch feature", "Working tree clean"})
		// Unlike the legacy proposal, checkout restores the branch's files.
		run(dir, true, "checkout", "main")
		expect(run(dir, true, "status"), []string{"On branch main", "Working tree clean"})
		if got, _ := os.ReadFile(filepath.Join(dir, "file.txt")); string(got) != "main" {
			t.Fatalf("checkout main left %q", got)
		}
	})

	t.Run("no metadata is created or repaired, and damage is an error", func(t *testing.T) {
		dir := t.TempDir()
		run(dir, false, "status")
		run(dir, false, "commit", "-m", "must not initialize")
		run(dir, false, "add", ".")
		if _, err := os.Lstat(filepath.Join(dir, ".pebble")); !os.IsNotExist(err) {
			t.Fatalf("status/commit/add created metadata: %v", err)
		}
		run(dir, true, "init")
		put(dir, "file.txt", []byte("data"))
		run(dir, true, "add", ".")
		run(dir, true, "commit", "-m", "fixture")
		refs, err := filepath.Glob(filepath.Join(dir, ".pebble", "refs", "*.ref"))
		if err != nil || len(refs) == 0 {
			t.Fatalf("ref files: %v %v", refs, err)
		}
		for _, ref := range refs {
			if err = os.WriteFile(ref, []byte("bad\n"), 0644); err != nil {
				t.Fatal(err)
			}
		}
		if out := run(dir, false, "status"); strings.Contains(out, "Working tree clean") || strings.Contains(out, "No commits yet") {
			t.Fatalf("damaged ref reported as a normal state:\n%s", out)
		}
		run(dir, false, "status", "unexpected")
	})

	t.Run("ignore rules never hide tracked files and agree with commit", func(t *testing.T) {
		dir := t.TempDir()
		run(dir, true, "init")
		put(dir, "build/tracked.bin", []byte{1})
		run(dir, true, "add", ".")
		run(dir, true, "commit", "-m", "tracked before ignore")
		put(dir, ".pebbleignore", []byte("build/\n*.log\n**/secret\n"))
		put(dir, "build/tracked.bin", []byte{2})
		put(dir, "build/untracked.bin", []byte{3})
		put(dir, "debug.log", []byte("ignored"))
		put(dir, "deep/er/secret", []byte("ignored by a ** rule"))
		expect(run(dir, true, "status"), []string{" M build/tracked.bin", " M .pebbleignore"}, "untracked.bin", "debug.log", "secret")
		run(dir, true, "add", ".")
		run(dir, true, "commit", "-m", "same rules as status")
		expect(run(dir, true, "status"), []string{"Working tree clean"})
	})

	t.Run("a failed object write does not move HEAD", func(t *testing.T) {
		dir := t.TempDir()
		run(dir, true, "init")
		put(dir, "file.bin", []byte("first"))
		run(dir, true, "add", ".")
		run(dir, true, "commit", "-m", "first")
		before := run(dir, true, "log")
		put(dir, "file.bin", []byte("second, must not be committed"))
		objects := filepath.Join(dir, ".pebble", "objects")
		moved := filepath.Join(dir, ".pebble", "objects-away")
		if err := os.Rename(objects, moved); err != nil {
			t.Fatal(err)
		}
		if out := run(dir, false, "commit", "--all", "-m", "must fail"); !strings.Contains(out, "Error:") {
			t.Fatalf("commit failure was not reported:\n%s", out)
		}
		if err := os.Rename(moved, objects); err != nil {
			t.Fatal(err)
		}
		time.Sleep(10 * time.Millisecond)
		if after := run(dir, true, "log"); after != before {
			t.Fatalf("a failed commit changed history:\n%s\n%s", before, after)
		}
		expect(run(dir, true, "status"), []string{" M file.bin"})
	})
}
