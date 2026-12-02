package main

import (
	"bufio"
	"bytes"
	"crypto/sha256"
	"fmt"
	"io"
	"io/fs"
	"os"
	"os/exec"
	"path/filepath"
	"reflect"
	"regexp"
	"strings"
	"testing"

	"github.com/suttonwilliamd/pebble/internal/repository"
)

// treeState records every path under root, .pebble included (except the
// process guard), with bytes and modification time.
func treeState(t *testing.T, root string) map[string]string {
	t.Helper()
	out := map[string]string{}
	err := filepath.WalkDir(root, func(p string, d fs.DirEntry, err error) error {
		if err != nil || d.Name() == "worktree.guard" {
			return err
		}
		rel, _ := filepath.Rel(root, p)
		if d.IsDir() {
			out[rel] = "dir"
			return nil
		}
		info, err := d.Info()
		if err != nil {
			return err
		}
		data, err := os.ReadFile(p)
		if err != nil {
			return err
		}
		out[rel] = fmt.Sprintf("%d %x", info.ModTime().UnixNano(), sha256.Sum256(data))
		return nil
	})
	if err != nil {
		t.Fatal(err)
	}
	return out
}

var savedIDLine = regexp.MustCompile(`Saved \d+ path\(s\) as (\S+);`)

// The shipped CLI, noninteractive: refuses by default, saves or discards only
// when told, and the saved edits outlive the process that made them.
func TestSavedCheckoutEditsCLI(t *testing.T) {
	bin := buildPebble(t)
	root := t.TempDir()
	env := append(isolatedIdentityEnv(t), "PEBBLE_AUTHOR=Saved", "PEBBLE_EMAIL=saved@example.invalid")
	run := func(ok bool, args ...string) string {
		t.Helper()
		cmd := exec.Command(bin, args...)
		cmd.Dir, cmd.Env = root, env
		cmd.Stdin = strings.NewReader("s\n") // not a terminal: must never be read
		out, err := cmd.CombinedOutput()
		if (err == nil) != ok {
			t.Fatalf("pebble %v: %v\n%s", args, err, out)
		}
		return string(out)
	}
	put := func(name string, data []byte) {
		t.Helper()
		p := filepath.Join(root, filepath.FromSlash(name))
		if err := os.MkdirAll(filepath.Dir(p), 0755); err != nil {
			t.Fatal(err)
		}
		if err := os.WriteFile(p, data, 0644); err != nil {
			t.Fatal(err)
		}
	}
	get := func(name string) []byte {
		t.Helper()
		data, err := os.ReadFile(filepath.Join(root, filepath.FromSlash(name)))
		if err != nil {
			t.Fatal(err)
		}
		return data
	}
	run(true, "init")
	put("doc.txt", []byte("line one\nline two\n"))
	put("art.bin", []byte{0, 1, 2, 3})
	run(true, "add", ".")
	run(true, "commit", "-m", "old")
	run(true, "branch", "old")
	put("doc.txt", []byte("line one\nline two on main\n"))
	put("art.bin", []byte{0, 1, 2, 4})
	run(true, "add", ".")
	run(true, "commit", "-m", "newer")

	edit := []byte("line one\nmy unsaved line\n")
	binary := []byte{0xff, 0, 0xfe, 7, 7}
	put("doc.txt", edit)
	put("art.bin", binary)
	before := treeState(t, root)
	out := run(false, "checkout", "old")
	if !strings.Contains(out, "doc.txt (edited; checkout would replace it)") || !strings.Contains(out, "--save") || !strings.Contains(out, "--discard") {
		t.Fatalf("noninteractive refusal:\n%s", out)
	}
	if after := treeState(t, root); !reflect.DeepEqual(before, after) {
		t.Fatal("noninteractive refusal wrote something")
	}

	out = run(true, "checkout", "--save", "old")
	m := savedIDLine.FindStringSubmatch(out)
	if m == nil || !strings.Contains(out, "Switched to branch: old") {
		t.Fatalf("save and continue:\n%s", out)
	}
	id := m[1]
	if string(get("doc.txt")) != "line one\nline two\n" {
		t.Fatal("checkout did not happen")
	}
	// New processes: list and preview, which must not write.
	before = treeState(t, root)
	list := run(true, "saved")
	show := run(true, "saved", "show", id)
	if after := treeState(t, root); !reflect.DeepEqual(before, after) {
		t.Fatal("saved list or show wrote something")
	}
	if !strings.Contains(list, id) || !strings.Contains(list, "from main before checkout of old") || !strings.Contains(list, "doc.txt") {
		t.Fatalf("list:\n%s", list)
	}
	for _, want := range []string{"-line two on main\n", "+my unsaved line\n", "binary size=5"} {
		if !strings.Contains(show, want) {
			t.Fatalf("show lacks %q:\n%s", want, show)
		}
	}

	// Restore on the other branch: newer work is refused, a copy is not.
	put("doc.txt", []byte("newer work on old\n"))
	out = run(false, "saved", "restore", id, "doc.txt")
	if !strings.Contains(out, "use --copy") || string(get("doc.txt")) != "newer work on old\n" {
		t.Fatalf("restore over newer work:\n%s", out)
	}
	out = run(true, "saved", "restore", "--copy", id, "doc.txt")
	if !bytes.Equal(get("doc.txt.saved-"+id), edit) {
		t.Fatalf("copy:\n%s", out)
	}
	run(true, "saved", "restore", id, "art.bin") // clean committed version: replaced
	if !bytes.Equal(get("art.bin"), binary) {
		t.Fatal("restored binary bytes differ")
	}

	// Discard, then drop the record.
	run(true, "restore", "art.bin")
	run(true, "restore", "doc.txt")
	put("doc.txt", []byte("throwaway\n"))
	out = run(true, "checkout", "--discard", "main")
	if !strings.Contains(out, "Discarded") || string(get("doc.txt")) != "line one\nline two on main\n" {
		t.Fatalf("discard:\n%s", out)
	}
	if list = run(true, "saved"); strings.Count(list, "before checkout of") != 1 {
		t.Fatalf("discard kept a record:\n%s", list)
	}
	run(true, "saved", "drop", id)
	if list = run(true, "saved"); !strings.Contains(list, "No saved edits.") {
		t.Fatalf("after drop:\n%s", list)
	}
	run(true, "fsck")
}

// The interactive prompt: Cancel (and end of input) changes nothing; Save
// keeps the work; unknown answers ask again.
func TestCheckoutPromptChoices(t *testing.T) {
	for _, tc := range []struct {
		input string
		want  repository.UnsavedWork
	}{{"\n", repository.RefuseUnsaved}, {"", repository.RefuseUnsaved}, {"what\nS\n", repository.SaveUnsaved}, {"d\n", repository.DiscardUnsaved}} {
		var out bytes.Buffer
		got, err := askUnsaved(&repository.CheckoutConflictError{Branch: "b", Conflicts: []repository.PathConflict{{Path: "x", Reason: "edited"}}}, bufio.NewReader(strings.NewReader(tc.input)), &out)
		if err != nil || got != tc.want || !strings.Contains(out.String(), "x (edited)") {
			t.Fatalf("%q: %v %v\n%s", tc.input, got, err, out.String())
		}
	}

	home := t.TempDir()
	for _, k := range []string{"HOME", "USERPROFILE", "XDG_CONFIG_HOME"} {
		t.Setenv(k, home)
	}
	t.Setenv("PEBBLE_AUTHOR", "Prompt")
	t.Setenv("PEBBLE_EMAIL", "prompt@example.invalid")
	root := t.TempDir()
	cli := func(args ...string) (string, error) {
		var out bytes.Buffer
		err := run(args, root, &out)
		return out.String(), err
	}
	must := func(args ...string) {
		t.Helper()
		if out, err := cli(args...); err != nil {
			t.Fatalf("%v: %v\n%s", args, err, out)
		}
	}
	must("init")
	if err := os.WriteFile(filepath.Join(root, "f.txt"), []byte("old\n"), 0644); err != nil {
		t.Fatal(err)
	}
	must("add", "f.txt")
	must("commit", "-m", "old")
	must("branch", "old")
	if err := os.WriteFile(filepath.Join(root, "f.txt"), []byte("new\n"), 0644); err != nil {
		t.Fatal(err)
	}
	must("commit", "--all", "-m", "new")
	if err := os.WriteFile(filepath.Join(root, "f.txt"), []byte("unsaved\n"), 0644); err != nil {
		t.Fatal(err)
	}
	saved := promptUnsaved
	defer func() { promptUnsaved = saved }()
	answer := repository.RefuseUnsaved
	asked := 0
	promptUnsaved = func(c *repository.CheckoutConflictError, w io.Writer) (repository.UnsavedWork, error) {
		asked++
		return answer, nil
	}
	before := treeState(t, root)
	out, err := cli("checkout", "old")
	if err == nil || asked != 1 || !strings.Contains(err.Error(), "checkout cancelled; nothing was changed") {
		t.Fatalf("cancel: %v %d\n%s", err, asked, out)
	}
	if after := treeState(t, root); !reflect.DeepEqual(before, after) {
		t.Fatal("cancel wrote something")
	}
	answer = repository.SaveUnsaved
	if out, err = cli("checkout", "old"); err != nil || !strings.Contains(out, "Saved 1 path(s)") {
		t.Fatalf("save via prompt: %v\n%s", err, out)
	}
	// Explicit flags never prompt.
	if err := os.WriteFile(filepath.Join(root, "f.txt"), []byte("unsaved again\n"), 0644); err != nil {
		t.Fatal(err)
	}
	asked = 0
	if out, err = cli("checkout", "--discard", "main"); err != nil || asked != 0 {
		t.Fatalf("explicit discard prompted: %v %d\n%s", err, asked, out)
	}
}
