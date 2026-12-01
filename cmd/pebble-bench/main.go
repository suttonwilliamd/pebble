// Command pebble-bench compares the storage footprint and commit time of
// Pebble, Git and Git LFS on seeded binary datasets with revision histories.
// Git and Git LFS are comparison subjects run as external tools; Pebble is
// measured through its own repository engine and never runs Git.
//
//	go run ./cmd/pebble-bench [-dataset all|small|medium|large|tiny] [-tools pebble,git,lfs] [-json FILE]
package main

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"io/fs"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"sort"
	"strings"
	"time"

	"github.com/suttonwilliamd/pebble/internal/repository"
	"github.com/suttonwilliamd/pebble/internal/testfixture"
)

func main() {
	if err := run(os.Args[1:], os.Stdout); err != nil {
		fmt.Fprintln(os.Stderr, "Error:", err)
		os.Exit(1)
	}
}

// Dataset is a first revision and a sequence of edits, all deterministic.
type Dataset struct {
	Name, Description string
	Revisions         [][]testfixture.File // each is the complete set of files
}

func noise(seed, size int) []byte {
	// Distinct deterministic content per seed, derived from the shared generator.
	base := testfixture.Noise(size)
	out := bytes.Clone(base)
	for i := range out {
		out[i] ^= byte(seed*131 + i/4096)
	}
	return out
}

func insert(data []byte, at int, text string) []byte {
	return append(append(bytes.Clone(data[:at]), text...), data[at:]...)
}

// Datasets returns the benchmark datasets. Each revision inserts a few bytes
// into existing binaries (the case where whole-file storage costs most) or
// adds a file.
func Datasets() []Dataset {
	build := func(name, desc string, files, size, revisions int) Dataset {
		current := make([]testfixture.File, files)
		for i := range current {
			current[i] = testfixture.File{Path: fmt.Sprintf("assets/file%02d.bin", i), Data: noise(i, size)}
		}
		d := Dataset{Name: name, Description: desc, Revisions: [][]testfixture.File{current}}
		for r := 1; r < revisions; r++ {
			next := append([]testfixture.File(nil), current...)
			i := (r - 1) % files
			next[i] = testfixture.File{Path: next[i].Path, Data: insert(next[i].Data, size/3+r*7, fmt.Sprintf("revision %d edit\n", r))}
			if r%2 == 0 {
				next = append(next, testfixture.File{Path: fmt.Sprintf("assets/added%02d.bin", r), Data: noise(100+r, size/4)})
			}
			d.Revisions = append(d.Revisions, next)
			current = next
		}
		return d
	}
	return []Dataset{
		build("small", "20 binaries of 64 KiB; 5 revisions inserting bytes or adding a file", 20, 64<<10, 5),
		build("medium", "4 binaries of 4 MiB; 5 revisions inserting bytes or adding a file", 4, 4<<20, 5),
		build("large", "2 binaries of 16 MiB; 4 revisions inserting bytes or adding a file", 2, 16<<20, 4),
		build("tiny", "2 binaries of 8 KiB; 3 revisions (self-test)", 2, 8<<10, 3),
	}
}

// Result is one tool on one dataset.
type Result struct {
	Dataset, Tool string
	// StoreBytes is the size of the tool's metadata directory after all
	// revisions (.pebble or .git, including .git/lfs). PackedBytes is Git's
	// size after `git gc --aggressive` (Git only).
	StoreBytes, PackedBytes int64
	CommitTimes             []time.Duration
	Note                    string
}

func dirSize(root string) (int64, error) {
	var total int64
	err := filepath.WalkDir(root, func(p string, d fs.DirEntry, err error) error {
		if err != nil {
			return err
		}
		if d.Type().IsRegular() {
			info, err := d.Info()
			if err != nil {
				return err
			}
			total += info.Size()
		}
		return nil
	})
	return total, err
}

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

var identity = repository.Identity{Author: "Bench", Email: "bench@example.invalid", Committer: "Bench", CommitterEmail: "bench@example.invalid"}

func benchPebble(ctx context.Context, d Dataset, dir string) (Result, error) {
	r := Result{Dataset: d.Name, Tool: "pebble"}
	root, err := os.MkdirTemp(dir, "bench-pebble-")
	if err != nil {
		return r, err
	}
	defer os.RemoveAll(root)
	repo, err := repository.Init(root)
	if err != nil {
		return r, err
	}
	var previous []testfixture.File
	for _, files := range d.Revisions {
		if err = apply(root, previous, files); err != nil {
			return r, err
		}
		start := time.Now()
		if err = repo.Stage([]string{"."}); err != nil {
			return r, err
		}
		if _, err = repo.Commit("revision", identity, false); err != nil {
			return r, err
		}
		r.CommitTimes = append(r.CommitTimes, time.Since(start))
		previous = files
		if err = ctx.Err(); err != nil {
			return r, err
		}
	}
	r.StoreBytes, err = dirSize(filepath.Join(root, ".pebble"))
	return r, err
}

type gitRunner struct{ env []string }

func newGitRunner(home string) (*gitRunner, error) {
	empty := filepath.Join(home, "gitconfig")
	if err := os.WriteFile(empty, nil, 0600); err != nil {
		return nil, err
	}
	env := []string{}
	for _, e := range os.Environ() {
		key := strings.ToUpper(strings.SplitN(e, "=", 2)[0])
		if !strings.HasPrefix(key, "GIT_") && key != "HOME" && key != "USERPROFILE" {
			env = append(env, e)
		}
	}
	env = append(env, "HOME="+home, "USERPROFILE="+home, "GIT_CONFIG_GLOBAL="+empty, "GIT_CONFIG_NOSYSTEM=1",
		"GIT_AUTHOR_NAME=Bench", "GIT_AUTHOR_EMAIL=bench@example.invalid", "GIT_COMMITTER_NAME=Bench", "GIT_COMMITTER_EMAIL=bench@example.invalid")
	return &gitRunner{env: env}, nil
}

func (g *gitRunner) run(dir string, args ...string) (string, error) {
	cmd := exec.Command("git", append([]string{"-c", "core.autocrlf=false", "-c", "gc.auto=0", "-c", "commit.gpgSign=false"}, args...)...)
	cmd.Dir, cmd.Env = dir, g.env
	out, err := cmd.CombinedOutput()
	if err != nil {
		return string(out), fmt.Errorf("git %v: %w: %s", args, err, out)
	}
	return string(out), nil
}

func benchGit(ctx context.Context, d Dataset, dir string, lfs bool) (Result, error) {
	tool := "git"
	if lfs {
		tool = "git-lfs"
	}
	r := Result{Dataset: d.Name, Tool: tool}
	root, err := os.MkdirTemp(dir, "bench-"+tool+"-")
	if err != nil {
		return r, err
	}
	defer os.RemoveAll(root)
	g, err := newGitRunner(root)
	if err != nil {
		return r, err
	}
	work := filepath.Join(root, "work")
	if _, err = g.run(root, "init", "-q", "-b", "main", work); err != nil {
		return r, err
	}
	if lfs {
		if _, err = g.run(work, "lfs", "install", "--local"); err != nil {
			return r, err
		}
		if _, err = g.run(work, "lfs", "track", "*.bin"); err != nil {
			return r, err
		}
	}
	var previous []testfixture.File
	for _, files := range d.Revisions {
		if err = apply(work, previous, files); err != nil {
			return r, err
		}
		start := time.Now()
		if _, err = g.run(work, "add", "-A"); err != nil {
			return r, err
		}
		if _, err = g.run(work, "commit", "-q", "-m", "revision"); err != nil {
			return r, err
		}
		r.CommitTimes = append(r.CommitTimes, time.Since(start))
		previous = files
		if err = ctx.Err(); err != nil {
			return r, err
		}
	}
	if r.StoreBytes, err = dirSize(filepath.Join(work, ".git")); err != nil {
		return r, err
	}
	if !lfs {
		if _, err = g.run(work, "gc", "-q", "--aggressive", "--prune=now"); err != nil {
			return r, err
		}
		r.PackedBytes, err = dirSize(filepath.Join(work, ".git"))
	} else {
		r.Note = "includes .git/lfs/objects"
	}
	return r, err
}

type report struct {
	Started     time.Time `json:"started"`
	GOOS        string    `json:"goos"`
	GOARCH      string    `json:"goarch"`
	CPUs        int       `json:"cpus"`
	Go          string    `json:"go"`
	Git         string    `json:"git,omitempty"`
	GitLFS      string    `json:"git_lfs,omitempty"`
	Results     []Result  `json:"results"`
	Description map[string]string
	Logical     map[string]int64 `json:"logical_bytes"` // total bytes across all revisions' files
	LastRev     map[string]int64 `json:"last_revision_bytes"`
}

func run(args []string, w io.Writer) error {
	flags := flag.NewFlagSet("pebble-bench", flag.ContinueOnError)
	name := flags.String("dataset", "all", "dataset: all (small, medium, large), small, medium, large or tiny")
	toolList := flags.String("tools", "pebble,git,lfs", "comma-separated tools: pebble, git, lfs")
	dir := flags.String("dir", "", "directory for disposable repositories (default: system temporary directory)")
	jsonOut := flags.String("json", "", "also write the results to this JSON file")
	if err := flags.Parse(args); err != nil {
		return err
	}
	tools := map[string]bool{}
	for _, t := range strings.Split(*toolList, ",") {
		switch t = strings.TrimSpace(t); t {
		case "pebble", "git", "lfs":
			tools[t] = true
		default:
			return fmt.Errorf("unknown tool %q", t)
		}
	}
	rep := report{Started: time.Now().UTC(), GOOS: runtime.GOOS, GOARCH: runtime.GOARCH, CPUs: runtime.NumCPU(), Go: runtime.Version(),
		Description: map[string]string{}, Logical: map[string]int64{}, LastRev: map[string]int64{}}
	if tools["git"] || tools["lfs"] {
		out, err := exec.Command("git", "--version").Output()
		if err != nil {
			return errors.New("git is required to compare with Git; install it or pass -tools pebble")
		}
		rep.Git = strings.TrimSpace(string(out))
	}
	if tools["lfs"] {
		out, err := exec.Command("git", "lfs", "version").Output()
		if err != nil {
			return errors.New("git-lfs is required for the lfs comparison; install it or omit lfs from -tools")
		}
		rep.GitLFS = strings.TrimSpace(string(out))
	}
	ctx := context.Background()
	for _, d := range Datasets() {
		if *name != d.Name && !(*name == "all" && d.Name != "tiny") {
			continue
		}
		rep.Description[d.Name] = d.Description
		for _, files := range d.Revisions {
			rep.Logical[d.Name] += testfixture.TotalBytes(files)
		}
		rep.LastRev[d.Name] = testfixture.TotalBytes(d.Revisions[len(d.Revisions)-1])
		fmt.Fprintf(w, "dataset %s: %s\n", d.Name, d.Description)
		for _, tool := range []string{"pebble", "git", "lfs"} {
			if !tools[tool] {
				continue
			}
			var res Result
			var err error
			switch tool {
			case "pebble":
				res, err = benchPebble(ctx, d, *dir)
			case "git":
				res, err = benchGit(ctx, d, *dir, false)
			case "lfs":
				res, err = benchGit(ctx, d, *dir, true)
			}
			if err != nil {
				return fmt.Errorf("%s on %s: %w", tool, d.Name, err)
			}
			rep.Results = append(rep.Results, res)
		}
	}
	if len(rep.Results) == 0 {
		return fmt.Errorf("unknown dataset %q", *name)
	}
	if *jsonOut != "" {
		data, err := json.MarshalIndent(rep, "", "  ")
		if err != nil {
			return err
		}
		if err = os.WriteFile(*jsonOut, append(data, '\n'), 0644); err != nil {
			return err
		}
	}
	printReport(w, rep)
	return nil
}

func mib(n int64) string { return fmt.Sprintf("%.2f MiB", float64(n)/(1<<20)) }

func printReport(w io.Writer, rep report) {
	fmt.Fprintf(w, "\n%s/%s, %d CPUs, %s", rep.GOOS, rep.GOARCH, rep.CPUs, rep.Go)
	if rep.Git != "" {
		fmt.Fprintf(w, ", %s", rep.Git)
	}
	if rep.GitLFS != "" {
		fmt.Fprintf(w, ", %s", strings.SplitN(rep.GitLFS, " (", 2)[0])
	}
	fmt.Fprintln(w, "\n\n| Dataset | Tool | Repository storage | Git after gc --aggressive | Commit time per revision (median) |")
	fmt.Fprintln(w, "|---|---|---:|---:|---:|")
	for _, r := range rep.Results {
		times := append([]time.Duration(nil), r.CommitTimes...)
		sort.Slice(times, func(i, j int) bool { return times[i] < times[j] })
		packed := "—"
		if r.PackedBytes > 0 {
			packed = mib(r.PackedBytes)
		}
		fmt.Fprintf(w, "| %s | %s | %s | %s | %s |\n", r.Dataset, r.Tool, mib(r.StoreBytes), packed, times[len(times)/2].Round(time.Millisecond))
	}
	fmt.Fprintln(w)
	for name, total := range rep.Logical {
		fmt.Fprintf(w, "%s: %s of file content across all revisions; %s in the last revision\n", name, mib(total), mib(rep.LastRev[name]))
	}
}
