package main

import (
	"bytes"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"runtime"
	"strconv"
	"strings"
	"testing"
)

// gitTool runs stock Git (only in tests) with an isolated configuration and
// fixed identity and dates, so commit hashes are reproducible.
type gitTool struct {
	t   *testing.T
	env []string
}

func newGitTool(t *testing.T) *gitTool {
	t.Helper()
	if _, err := exec.LookPath("git"); err != nil {
		t.Skip("git is not installed; the round-trip test needs stock Git")
	}
	home := t.TempDir()
	empty := filepath.Join(home, "gitconfig")
	if err := os.WriteFile(empty, nil, 0600); err != nil {
		t.Fatal(err)
	}
	env := []string{}
	for _, e := range os.Environ() {
		key := strings.ToUpper(strings.SplitN(e, "=", 2)[0])
		if strings.HasPrefix(key, "GIT_") || key == "HOME" || key == "USERPROFILE" || key == "XDG_CONFIG_HOME" {
			continue
		}
		env = append(env, e)
	}
	env = append(env, "HOME="+home, "USERPROFILE="+home, "GIT_CONFIG_GLOBAL="+empty, "GIT_CONFIG_NOSYSTEM=1",
		"GIT_AUTHOR_NAME=Round Trip", "GIT_AUTHOR_EMAIL=round@example.invalid", "GIT_COMMITTER_NAME=Round Trip", "GIT_COMMITTER_EMAIL=round@example.invalid")
	return &gitTool{t: t, env: env}
}

func (g *gitTool) run(dir string, stdin []byte, args ...string) string {
	g.t.Helper()
	cmd := exec.Command("git", append([]string{"-c", "core.autocrlf=false", "-c", "core.fileMode=false", "-c", "core.symlinks=false", "-c", "gc.auto=0", "-c", "commit.gpgSign=false", "-c", "tag.gpgSign=false"}, args...)...)
	cmd.Dir, cmd.Env = dir, g.env
	if stdin != nil {
		cmd.Stdin = bytes.NewReader(stdin)
	}
	out, err := cmd.Output()
	if err != nil {
		stderr := ""
		if exit, ok := err.(*exec.ExitError); ok {
			stderr = string(exit.Stderr)
		}
		g.t.Fatalf("git %v: %v\n%s%s", args, err, out, stderr)
	}
	return string(out)
}

// commit makes a commit with author and committer at the same fixed time.
func (g *gitTool) commit(dir, message string, when int) {
	g.t.Helper()
	date := strconv.Itoa(1767000000+when*3600) + " +0130"
	g.env = append(g.env, "GIT_AUTHOR_DATE="+date, "GIT_COMMITTER_DATE="+date)
	g.run(dir, nil, "commit", "-q", "-m", message)
}

func writeTree(t *testing.T, root string, files map[string][]byte) {
	t.Helper()
	for name, data := range files {
		p := filepath.Join(root, filepath.FromSlash(name))
		if err := os.MkdirAll(filepath.Dir(p), 0755); err != nil {
			t.Fatal(err)
		}
		if err := os.WriteFile(p, data, 0644); err != nil {
			t.Fatal(err)
		}
	}
}

// longTempDir resolves Windows 8.3 short names: Pebble refuses alias paths
// for new repositories, as migrate-v1 does.
func longTempDir(t *testing.T) string {
	t.Helper()
	dir, err := filepath.EvalSymlinks(t.TempDir())
	if err != nil {
		t.Fatal(err)
	}
	return dir
}

func buildPebble(t *testing.T) string {
	t.Helper()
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
	return bin
}

func TestGitImportExportRoundTrip(t *testing.T) {
	g := newGitTool(t)
	bin := buildPebble(t)
	base := longTempDir(t)
	src := filepath.Join(base, "source")
	g.run(base, nil, "init", "-q", "-b", "main", src)

	binary := make([]byte, 70000)
	for i := range binary {
		binary[i] = byte(i * 31)
	}
	binary[100] = 0
	writeTree(t, src, map[string][]byte{
		"a.txt": []byte("alpha\nbeta\n"), "bin/data.bin": binary, "empty.txt": {},
		"dir/ünïcode name.txt": []byte("unicode path\n"), "nested/deep/x.txt": []byte("deep\n"),
	})
	g.run(src, nil, "add", "-A")
	g.commit(src, "first commit", 1)
	g.run(src, nil, "tag", "v1")

	writeTree(t, src, map[string][]byte{"a.txt": []byte("alpha\nbeta, edited\n"), "run.sh": []byte("#!/bin/sh\necho hi\n")})
	g.run(src, nil, "add", "-A")
	g.run(src, nil, "update-index", "--chmod=+x", "run.sh")
	target := strings.TrimSpace(g.run(src, []byte("a.txt"), "hash-object", "-w", "--stdin"))
	g.run(src, nil, "update-index", "--add", "--cacheinfo", "120000,"+target+",link-to-a")
	writeTree(t, src, map[string][]byte{"link-to-a": []byte("a.txt")}) // as Git checks out a link without symlink support
	g.commit(src, "second commit\n\nwith an executable and a symlink", 2)

	g.run(src, nil, "checkout", "-q", "-b", "feature")
	edited := append(bytes.Clone(binary[:30000]), append([]byte("inserted"), binary[30000:]...)...)
	writeTree(t, src, map[string][]byte{"bin/data.bin": edited})
	g.run(src, nil, "add", "-A")
	g.commit(src, "feature work", 3)

	g.run(src, nil, "checkout", "-q", "main")
	g.run(src, nil, "rm", "-q", "link-to-a", "run.sh") // both stay in history and on feature
	writeTree(t, src, map[string][]byte{"nested/deep/x.txt": []byte("deeper\n")})
	g.run(src, nil, "add", "-A")
	g.commit(src, "third commit", 4)
	g.env = append(g.env, "GIT_AUTHOR_DATE=1767020000 +0130", "GIT_COMMITTER_DATE=1767020000 +0130")
	g.run(src, nil, "merge", "-q", "--no-ff", "-m", "merge feature", "feature")
	g.run(src, nil, "tag", "-a", "-m", "release two", "v2")
	g.run(src, nil, "gc", "-q", "--aggressive") // packs, deltas and packed-refs
	writeTree(t, src, map[string][]byte{"after-gc.txt": []byte("loose object after packing\n")})
	g.run(src, nil, "add", "-A")
	g.commit(src, "after packing", 6)

	commits := strings.TrimSpace(g.run(src, nil, "rev-list", "--all", "--count"))
	scratch := t.TempDir()
	dst := filepath.Join(base, "imported")
	pebble := func(dir string, ok bool, args ...string) string {
		t.Helper()
		cmd := exec.Command(bin, args...)
		cmd.Dir = dir
		cmd.Env = []string{"PATH=", "SystemRoot=" + os.Getenv("SystemRoot"), "TEMP=" + scratch, "TMP=" + scratch, "TMPDIR=" + scratch} // Pebble must not need Git
		out, err := cmd.CombinedOutput()
		if (err == nil) != ok {
			t.Fatalf("pebble %v: %v\n%s", args, err, out)
		}
		return string(out)
	}
	out := pebble(base, true, "git", "import", src, dst)
	if !strings.Contains(out, "Imported "+commits+" commits, 2 branches and 2 tags") || !strings.Contains(out, "1 annotated tags were imported as plain tags") {
		t.Fatalf("import summary:\n%s", out)
	}
	if status := pebble(dst, true, "status"); !strings.Contains(status, "On branch main") || !strings.Contains(status, "Working tree clean") {
		t.Fatalf("status after import:\n%s", status)
	}
	pebble(dst, true, "fsck")
	if branches := pebble(dst, true, "branch"); !strings.Contains(branches, "* main") || !strings.Contains(branches, "feature") {
		t.Fatalf("branches:\n%s", branches)
	}
	// Every file of every branch tip has Git's exact bytes, in Pebble and on disk.
	for _, ref := range []string{"main", "feature", "v1", "v2"} {
		for _, path := range strings.Split(g.run(src, nil, "ls-tree", "-r", "--name-only", "-z", ref), "\x00") {
			if path == "" {
				continue
			}
			want := g.run(src, nil, "show", ref+":"+path)
			if got := pebble(dst, true, "show", ref, "--", path); got != want {
				t.Fatalf("%s:%s differs after import (%d vs %d bytes)", ref, path, len(got), len(want))
			}
		}
	}
	if got, _ := os.ReadFile(filepath.Join(dst, "bin", "data.bin")); !bytes.Equal(got, edited) {
		t.Fatal("working file differs from main after import")
	}

	// Export and compare with the original: identical commit hashes.
	exported := filepath.Join(base, "exported.git")
	out = pebble(dst, true, "git", "export", exported)
	if !strings.Contains(out, "Exported "+commits+" commits, 2 branches and 2 tags") {
		t.Fatalf("export summary:\n%s", out)
	}
	g.run(exported, nil, "fsck", "--strict", "--no-dangling")
	for _, ref := range []string{"refs/heads/main", "refs/heads/feature", "refs/tags/v1"} {
		want := strings.TrimSpace(g.run(src, nil, "rev-parse", ref))
		if got := strings.TrimSpace(g.run(exported, nil, "rev-parse", ref)); got != want {
			t.Fatalf("%s: exported %s, original %s", ref, got, want)
		}
	}
	if got, want := strings.TrimSpace(g.run(exported, nil, "rev-parse", "refs/tags/v2")), strings.TrimSpace(g.run(src, nil, "rev-parse", "v2^{commit}")); got != want {
		t.Fatalf("annotated tag target: exported %s, original %s", got, want)
	}
	if head := strings.TrimSpace(g.run(exported, nil, "symbolic-ref", "HEAD")); head != "refs/heads/main" {
		t.Fatalf("exported HEAD: %s", head)
	}
	clone := filepath.Join(base, "clone")
	g.run(base, nil, "clone", "-q", exported, clone)
	if got, _ := os.ReadFile(filepath.Join(clone, "bin", "data.bin")); !bytes.Equal(got, edited) {
		t.Fatal("clone of the export has different bytes")
	}
	// The export is a new directory and nothing else changed.
	if status := pebble(dst, true, "status"); !strings.Contains(status, "Working tree clean") {
		t.Fatalf("export changed the Pebble repository:\n%s", status)
	}
}

func TestGitImportRefusesWhatItCannotRepresent(t *testing.T) {
	g := newGitTool(t)
	bin := buildPebble(t)
	base := longTempDir(t)
	pebble := func(ok bool, args ...string) string {
		t.Helper()
		cmd := exec.Command(bin, args...)
		cmd.Dir = base
		out, err := cmd.CombinedOutput()
		if (err == nil) != ok {
			t.Fatalf("pebble %v: %v\n%s", args, err, out)
		}
		return string(out)
	}
	for _, url := range []string{"https://example.com/repo.git", "git@example.com:owner/repo.git", "ssh://example.com/repo"} {
		if out := pebble(false, "git", "import", url, filepath.Join(base, "x")); !strings.Contains(out, "never fetches over the network") {
			t.Fatalf("URL %s: %s", url, out)
		}
	}
	src := filepath.Join(base, "source")
	g.run(base, nil, "init", "-q", "-b", "main", src)
	writeTree(t, src, map[string][]byte{"ok.txt": []byte("ok\n"), ".pebble/inside.txt": []byte("not representable\n")})
	g.run(src, nil, "add", "-A")
	g.commit(src, "has a .pebble directory", 1)
	dst := filepath.Join(base, "dst")
	if out := pebble(false, "git", "import", src, dst); !strings.Contains(out, ".pebble/inside.txt") {
		t.Fatalf("unrepresentable path not named:\n%s", out)
	}
	if _, err := os.Lstat(dst); !os.IsNotExist(err) {
		t.Fatalf("a refused import left a destination: %v", err)
	}
	if entries, _ := filepath.Glob(filepath.Join(base, ".pebble-git-import-*")); len(entries) != 0 {
		t.Fatalf("a refused import left staging directories: %v", entries)
	}

	// An executable file at HEAD: Windows cannot check it out, so the import
	// is refused clearly there; elsewhere the bit is restored.
	exe := filepath.Join(base, "executable")
	g.run(base, nil, "init", "-q", "-b", "main", exe)
	writeTree(t, exe, map[string][]byte{"run.sh": []byte("#!/bin/sh\n")})
	g.run(exe, nil, "add", "-A")
	g.run(exe, nil, "update-index", "--chmod=+x", "run.sh")
	g.commit(exe, "script", 1)
	exeDst := filepath.Join(base, "executable-pebble")
	if runtime.GOOS == "windows" {
		if out := pebble(false, "git", "import", exe, exeDst); !strings.Contains(out, "cannot represent the executable bit") || !strings.Contains(out, "run.sh") || !strings.Contains(out, "Nothing was created") {
			t.Fatalf("executable HEAD on Windows:\n%s", out)
		}
		if _, err := os.Lstat(exeDst); !os.IsNotExist(err) {
			t.Fatalf("refused import left a destination: %v", err)
		}
	} else {
		pebble(true, "git", "import", exe, exeDst)
		if info, err := os.Stat(filepath.Join(exeDst, "run.sh")); err != nil || info.Mode()&0111 == 0 {
			t.Fatalf("executable bit not restored: %v", err)
		}
	}

	// A commit with an extra header (here a signature) imports with a note.
	clean := filepath.Join(base, "signed")
	g.run(base, nil, "init", "-q", "-b", "main", clean)
	writeTree(t, clean, map[string][]byte{"a.txt": []byte("a\n")})
	g.run(clean, nil, "add", "-A")
	g.commit(clean, "plain", 1)
	tree := strings.TrimSpace(g.run(clean, nil, "rev-parse", "HEAD^{tree}"))
	parent := strings.TrimSpace(g.run(clean, nil, "rev-parse", "HEAD"))
	raw := "tree " + tree + "\nparent " + parent + "\nauthor A <a@example.invalid> 1767000000 +0000\ncommitter A <a@example.invalid> 1767000000 +0000\ngpgsig -----BEGIN PGP SIGNATURE-----\n \n fake\n -----END PGP SIGNATURE-----\n\nsigned\n"
	signed := strings.TrimSpace(g.run(clean, []byte(raw), "hash-object", "-t", "commit", "-w", "--stdin"))
	g.run(clean, nil, "update-ref", "refs/heads/main", signed)
	out := pebble(true, "git", "import", clean, filepath.Join(base, "signed-pebble"))
	if !regexp.MustCompile(`Note: 1 commits had signatures or other extra headers`).MatchString(out) {
		t.Fatalf("dropped signature not reported:\n%s", out)
	}
	// Existing destinations are never overwritten.
	if out := pebble(false, "git", "import", clean, filepath.Join(base, "signed-pebble")); !strings.Contains(out, "destination must not exist") {
		t.Fatalf("existing destination: %s", out)
	}
}
