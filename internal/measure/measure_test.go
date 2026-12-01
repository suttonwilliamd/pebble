package measure

import (
	"context"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"strings"
	"testing"

	"github.com/suttonwilliamd/pebble/internal/repository"
	"github.com/suttonwilliamd/pebble/internal/testfixture"
)

func workload(t *testing.T, name string) Workload {
	t.Helper()
	all, err := Workloads()
	if err != nil {
		t.Fatal(err)
	}
	for _, w := range all {
		if w.Name == name {
			return w
		}
	}
	t.Fatalf("no workload %s", name)
	return Workload{}
}

func TestRunMeasuresEveryPhaseAndCleansUp(t *testing.T) {
	dir := t.TempDir()
	samples, err := Run(context.Background(), workload(t, "tiny"), 2, dir)
	if err != nil {
		t.Fatal(err)
	}
	if len(samples) != 2*len(Phases) {
		t.Fatalf("samples: %d", len(samples))
	}
	for i, s := range samples {
		if s.Phase != Phases[i%len(Phases)] || s.Run != i/len(Phases)+1 || s.Elapsed <= 0 || s.IO.Source == "" {
			t.Fatalf("sample %d: %+v", i, s)
		}
	}
	// Windows and Linux attribute the snapshot's writes to this process.
	// getrusage block counts (macOS) can stay zero while writes sit in the
	// cache, so there only the source is checked.
	if (runtime.GOOS == "windows" || runtime.GOOS == "linux") && samples[0].IO.WriteOps == 0 && samples[0].IO.WriteBytes == 0 {
		t.Fatalf("first snapshot recorded no writes: %+v", samples[0].IO)
	}
	if entries, err := os.ReadDir(dir); err != nil || len(entries) != 0 {
		t.Fatalf("disposable repositories left behind: %v %v", entries, err)
	}
}

func TestWorkloadsAreDeterministic(t *testing.T) {
	a, err := Workloads()
	if err != nil {
		t.Fatal(err)
	}
	b, _ := Workloads()
	for i := range a {
		if len(a[i].Older) != len(b[i].Older) || len(a[i].Newer) != len(b[i].Newer) {
			t.Fatalf("%s: sizes differ", a[i].Name)
		}
		for j := range a[i].Newer {
			if a[i].Newer[j].Path != b[i].Newer[j].Path || string(a[i].Newer[j].Data) != string(b[i].Newer[j].Data) {
				t.Fatalf("%s: %s differs between generations", a[i].Name, a[i].Newer[j].Path)
			}
		}
	}
}

// Verify must reject any difference, so a faster storage or write order that
// restores the wrong paths, bytes or tracked metadata cannot pass unnoticed.
func TestVerifyRejectsAnyInexactCheckout(t *testing.T) {
	w := workload(t, "tiny")
	setup := func(t *testing.T) (string, *repository.Repository) {
		root := t.TempDir()
		if err := testfixture.Materialize(root, w.Older); err != nil {
			t.Fatal(err)
		}
		repo, err := repository.Init(root)
		if err != nil {
			t.Fatal(err)
		}
		if err = repo.Stage([]string{"."}); err != nil {
			t.Fatal(err)
		}
		if _, err = repo.Commit("fixture", identity, false); err != nil {
			t.Fatal(err)
		}
		if err = Verify(root, repo, w.Older); err != nil {
			t.Fatalf("exact checkout rejected: %v", err)
		}
		return root, repo
	}
	cases := map[string]func(root string) []testfixture.File{
		"changed bytes": func(root string) []testfixture.File {
			os.WriteFile(filepath.Join(root, "a.txt"), []byte("A\n"), 0644)
			return w.Older
		},
		"missing file": func(root string) []testfixture.File {
			os.Remove(filepath.Join(root, "c.txt"))
			return w.Older
		},
		"extra file": func(root string) []testfixture.File {
			os.WriteFile(filepath.Join(root, "extra.txt"), []byte("x"), 0644)
			return w.Older
		},
		"tracked metadata differs": func(root string) []testfixture.File {
			return append(append([]testfixture.File(nil), w.Older...), testfixture.File{Path: "untracked-expected.txt", Data: []byte("u")})
		},
	}
	for name, change := range cases {
		t.Run(name, func(t *testing.T) {
			root, repo := setup(t)
			want := change(root)
			if name == "tracked metadata differs" {
				if err := testfixture.Materialize(root, want[len(want)-1:]); err != nil {
					t.Fatal(err)
				}
			}
			err := Verify(root, repo, want)
			if err == nil || !strings.Contains(err.Error(), "not exact") {
				t.Fatalf("accepted an inexact checkout: %v", err)
			}
		})
	}
}

func TestRunGitMeasuresTheSameWorkflow(t *testing.T) {
	if _, err := exec.LookPath("git"); err != nil {
		t.Skip("git is not installed")
	}
	samples, err := RunGit(context.Background(), workload(t, "tiny"), 1, t.TempDir())
	if err != nil {
		t.Fatal(err)
	}
	if len(samples) != len(Phases) {
		t.Fatalf("samples: %+v", samples)
	}
	for i, s := range samples {
		if s.Phase != Phases[i] || s.Elapsed <= 0 || s.IO.Source != gitSource {
			t.Fatalf("sample %d: %+v", i, s)
		}
	}
}
