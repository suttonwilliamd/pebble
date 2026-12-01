package main

import (
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"
)

// `pebble checkout` keeps edits to files the switch does not change, and
// refuses, naming every path, before overwriting unsaved work.
func TestCheckoutCLIKeepsUnrelatedEditsAndNamesConflicts(t *testing.T) {
	bin := buildPebble(t)
	root := t.TempDir()
	env := append(isolatedIdentityEnv(t), "PEBBLE_AUTHOR=Scope", "PEBBLE_EMAIL=scope@example.invalid")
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
	read := func(name string) string {
		t.Helper()
		data, err := os.ReadFile(filepath.Join(root, filepath.FromSlash(name)))
		if err != nil {
			t.Fatal(err)
		}
		return string(data)
	}
	run(true, "init")
	put("changed.txt", "old\n")
	put("same.txt", "same\n")
	run(true, "add", ".")
	run(true, "commit", "-m", "old")
	run(true, "branch", "old")
	put("changed.txt", "newer\n")
	put("added.txt", "added on main\n")
	run(true, "add", ".")
	run(true, "commit", "-m", "newer")

	// An edit the checkout would overwrite, plus an unrelated edit.
	put("changed.txt", "unsaved\n")
	put("same.txt", "unrelated edit\n")
	out := run(false, "checkout", "old")
	if !strings.Contains(out, "changed.txt (edited; checkout would replace it)") || strings.Contains(out, "same.txt") {
		t.Fatalf("refusal does not name exactly the conflicting path:\n%s", out)
	}
	if read("changed.txt") != "unsaved\n" || read("same.txt") != "unrelated edit\n" || !strings.Contains(run(true, "status"), "On branch main") {
		t.Fatal("refused checkout changed the working tree or HEAD")
	}

	// Without the conflict the switch happens and the unrelated edit stays.
	run(true, "restore", "changed.txt")
	run(true, "checkout", "old")
	if read("changed.txt") != "old\n" || read("same.txt") != "unrelated edit\n" {
		t.Fatalf("checkout result: changed=%q same=%q", read("changed.txt"), read("same.txt"))
	}
	if _, err := os.Lstat(filepath.Join(root, "added.txt")); !os.IsNotExist(err) {
		t.Fatalf("file only on main was kept: %v", err)
	}
	if status := run(true, "status"); !strings.Contains(status, "On branch old") || !strings.Contains(status, " M same.txt") {
		t.Fatalf("unrelated edit not visible in status:\n%s", status)
	}
	run(true, "fsck")
}
