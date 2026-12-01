// Package measure records the cost of local snapshots and checkouts on
// repeatable workloads, and proves every run restored exactly what was
// committed. Results are for comparing Pebble with itself over time (before
// and after a storage or write-order change); they are not a cross-tool
// benchmark.
package measure

import (
	"bytes"
	"context"
	"crypto/sha256"
	"errors"
	"fmt"
	"io/fs"
	"os"
	"path/filepath"
	"sort"
	"strings"
	"time"

	"github.com/suttonwilliamd/pebble/internal/repository"
	"github.com/suttonwilliamd/pebble/internal/testfixture"
)

// Phases in the order a run performs them.
var Phases = []string{"snapshot-first", "snapshot-second", "checkout-older", "checkout-newer", "fsck"}

// Workload is two revisions of a working tree, generated deterministically.
type Workload struct {
	Name, Description string
	Older, Newer      []testfixture.File
}

// Sample is one measured phase of one run.
type Sample struct {
	Workload string        `json:"workload"`
	Run      int           `json:"run"`
	Phase    string        `json:"phase"`
	Elapsed  time.Duration `json:"elapsed_ns"`
	IO       Counters      `json:"io"`
}

// Counters are this process's I/O during a phase. What they count depends on
// the platform; Source says which counter was read.
type Counters struct {
	Source     string `json:"source"`
	ReadBytes  uint64 `json:"read_bytes"`
	WriteBytes uint64 `json:"write_bytes"`
	ReadOps    uint64 `json:"read_ops"`
	WriteOps   uint64 `json:"write_ops"`
}

func (c Counters) minus(before Counters) Counters {
	return Counters{Source: c.Source, ReadBytes: c.ReadBytes - before.ReadBytes, WriteBytes: c.WriteBytes - before.WriteBytes, ReadOps: c.ReadOps - before.ReadOps, WriteOps: c.WriteOps - before.WriteOps}
}

func text(seed, n int) []byte {
	var b bytes.Buffer
	for i := 0; b.Len() < n; i++ {
		fmt.Fprintf(&b, "file %d line %d: deterministic text for measurement\n", seed, i)
	}
	return b.Bytes()[:n]
}

// Workloads returns the named workloads. "tiny" exists for quick self-tests.
func Workloads() ([]Workload, error) {
	mixed, err := testfixture.Mixed(1 << 20)
	if err != nil {
		return nil, err
	}
	revisions := testfixture.Revisions(1 << 20)
	older := append(append([]testfixture.File(nil), mixed...), revisions[0].File)
	newer := append([]testfixture.File(nil), mixed[1:]...) // deletes "empty"
	newer = append(newer, revisions[3].File, testfixture.File{Path: "text/added.txt", Data: text(1, 3000)})
	for i := range newer {
		if newer[i].Path == "text/readme.txt" {
			newer[i] = testfixture.File{Path: newer[i].Path, Data: append(bytes.Clone(newer[i].Data), "appended line\n"...)}
		}
	}

	var small, smallNewer []testfixture.File
	for i := 0; i < 200; i++ {
		f := testfixture.File{Path: fmt.Sprintf("src/pkg%02d/file%04d.txt", i%20, i), Data: text(i, 1024+(i*37)%3072)}
		small = append(small, f)
		switch {
		case i%20 == 0: // 5% deleted
		case i%10 == 1: // 10% edited
			smallNewer = append(smallNewer, testfixture.File{Path: f.Path, Data: append(bytes.Clone(f.Data), "edited\n"...)})
		default:
			smallNewer = append(smallNewer, f)
		}
	}
	for i := 0; i < 10; i++ {
		smallNewer = append(smallNewer, testfixture.File{Path: fmt.Sprintf("src/new/file%03d.txt", i), Data: text(5000+i, 2048)})
	}

	big := testfixture.Noise(8 << 20)
	inserted := append(append(bytes.Clone(big[:3<<20+7]), []byte("inserted block that shifts every later byte\n")...), big[3<<20+7:]...)

	return []Workload{
		{Name: "mixed", Description: "text, Unicode paths, duplicates, images, archives and 1 MiB binaries; an edit, an insertion, an append, a deletion and an addition", Older: older, Newer: newer},
		{Name: "many-small", Description: "200 text files of 1-4 KiB in 20 directories; 10% edited, 5% deleted, 10 added", Older: small, Newer: smallNewer},
		{Name: "large-binary", Description: "one 8 MiB high-entropy file with 44 bytes inserted at 3 MiB", Older: []testfixture.File{{Path: "media/asset.bin", Data: big}, {Path: "README.txt", Data: text(0, 200)}}, Newer: []testfixture.File{{Path: "media/asset.bin", Data: inserted}, {Path: "README.txt", Data: text(0, 200)}}},
		{Name: "tiny", Description: "three small files; for self-tests", Older: []testfixture.File{{Path: "a.txt", Data: []byte("a\n")}, {Path: "dir/b.bin", Data: []byte{0, 1, 2}}, {Path: "c.txt", Data: []byte("c\n")}},
			Newer: []testfixture.File{{Path: "a.txt", Data: []byte("a2\n")}, {Path: "dir/b.bin", Data: []byte{0, 1, 2}}, {Path: "d.txt", Data: []byte("d\n")}}},
	}, nil
}

var identity = repository.Identity{Author: "Measure", Email: "measure@example.invalid", Committer: "Measure", CommitterEmail: "measure@example.invalid"}

// Run measures runs fresh repositories of w under dir and removes each one.
func Run(ctx context.Context, w Workload, runs int, dir string) ([]Sample, error) {
	var samples []Sample
	for run := 1; run <= runs; run++ {
		got, err := runOnce(ctx, w, run, dir)
		if err != nil {
			return samples, fmt.Errorf("%s run %d: %w", w.Name, run, err)
		}
		samples = append(samples, got...)
	}
	return samples, nil
}

func runOnce(ctx context.Context, w Workload, run int, dir string) (samples []Sample, err error) {
	root, err := os.MkdirTemp(dir, "pebble-measure-")
	if err != nil {
		return nil, err
	}
	defer func() { err = errors.Join(err, os.RemoveAll(root)) }()
	if err = testfixture.Materialize(root, w.Older); err != nil {
		return nil, err
	}
	var repo *repository.Repository
	measure := func(phase string, op func() error) error {
		if err := ctx.Err(); err != nil {
			return err
		}
		before, err := ioCounters()
		if err != nil {
			return err
		}
		start := time.Now()
		if err = op(); err != nil {
			return fmt.Errorf("%s: %w", phase, err)
		}
		elapsed := time.Since(start)
		after, err := ioCounters()
		if err != nil {
			return err
		}
		samples = append(samples, Sample{Workload: w.Name, Run: run, Phase: phase, Elapsed: elapsed, IO: after.minus(before)})
		return nil
	}
	commitAll := func() error {
		if err := repo.Stage([]string{"."}); err != nil {
			return err
		}
		_, err := repo.Commit("measure", identity, false)
		return err
	}
	if err = measure("snapshot-first", func() error {
		if repo, err = repository.Init(root); err != nil {
			return err
		}
		return commitAll()
	}); err != nil {
		return nil, err
	}
	if err = repo.CreateBranch("older"); err != nil {
		return nil, err
	}
	if err = Verify(root, repo, w.Older); err != nil {
		return nil, fmt.Errorf("after first snapshot: %w", err)
	}
	if err = apply(root, w.Older, w.Newer); err != nil {
		return nil, err
	}
	if err = measure("snapshot-second", commitAll); err != nil {
		return nil, err
	}
	if err = Verify(root, repo, w.Newer); err != nil {
		return nil, fmt.Errorf("after second snapshot: %w", err)
	}
	if err = measure("checkout-older", func() error { return repo.Checkout("older") }); err != nil {
		return nil, err
	}
	if err = Verify(root, repo, w.Older); err != nil {
		return nil, fmt.Errorf("after checkout of the older revision: %w", err)
	}
	if err = measure("checkout-newer", func() error { return repo.Checkout("main") }); err != nil {
		return nil, err
	}
	if err = Verify(root, repo, w.Newer); err != nil {
		return nil, fmt.Errorf("after checkout of the newer revision: %w", err)
	}
	err = measure("fsck", func() error { _, err := repo.Verify(); return err })
	return samples, err
}

// apply turns a working tree of from into to (outside .pebble).
func apply(root string, from, to []testfixture.File) error {
	keep := map[string]bool{}
	for _, f := range to {
		keep[f.Path] = true
	}
	for _, f := range from {
		if !keep[f.Path] {
			if err := os.Remove(filepath.Join(root, filepath.FromSlash(f.Path))); err != nil {
				return err
			}
		}
	}
	return testfixture.Materialize(root, to)
}

// Verify proves the working tree and HEAD's tracked entries are exactly want:
// the same paths, the same bytes, regular non-executable files, nothing else.
func Verify(root string, repo *repository.Repository, want []testfixture.File) error {
	expected := map[string][32]byte{}
	for _, f := range want {
		expected[f.Path] = sha256.Sum256(f.Data)
	}
	var problems []string
	seen := map[string]bool{}
	err := filepath.WalkDir(root, func(p string, d fs.DirEntry, err error) error {
		if err != nil {
			return err
		}
		if d.IsDir() {
			if d.Name() == ".pebble" || d.Name() == ".git" {
				return filepath.SkipDir
			}
			return nil
		}
		rel, err := filepath.Rel(root, p)
		if err != nil {
			return err
		}
		name := filepath.ToSlash(rel)
		seen[name] = true
		sum, ok := expected[name]
		if !ok {
			problems = append(problems, "unexpected file "+name)
			return nil
		}
		if !d.Type().IsRegular() {
			problems = append(problems, "not a regular file: "+name)
			return nil
		}
		data, err := os.ReadFile(p)
		if err != nil {
			return err
		}
		if sha256.Sum256(data) != sum {
			problems = append(problems, "wrong bytes: "+name)
		}
		return nil
	})
	if err != nil {
		return err
	}
	for name := range expected {
		if !seen[name] {
			problems = append(problems, "missing file "+name)
		}
	}
	if repo != nil { // nil for Git comparison runs: working tree only
		entries, err := repo.TreeEntries()
		if err != nil {
			return err
		}
		tracked := map[string]bool{}
		for _, e := range entries {
			tracked[e.Path] = true
			if _, ok := expected[e.Path]; !ok {
				problems = append(problems, "unexpected tracked path "+e.Path)
			}
			if e.Executable || e.Symlink || e.DirectoryLink {
				problems = append(problems, "unexpected tracked type: "+e.Path)
			}
		}
		for name := range expected {
			if !tracked[name] {
				problems = append(problems, "untracked expected path "+name)
			}
		}
	}
	if len(problems) > 0 {
		sort.Strings(problems)
		return fmt.Errorf("checkout is not exact: %s", strings.Join(problems, "; "))
	}
	return nil
}
