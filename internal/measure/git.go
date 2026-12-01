package measure

import (
	"context"
	"errors"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"time"

	"github.com/suttonwilliamd/pebble/internal/testfixture"
)

// gitSource labels Git samples: Git runs as a separate process, whose I/O the
// process counters used for Pebble do not include.
const gitSource = "not measured: git runs as a separate process"

// RunGit measures the same workflow with Git, an external tool used only for
// comparison: commit the older revision, commit the newer one, check out the
// older branch, check out main again, and git fsck. Every checkout is
// verified exact against the workload's files.
func RunGit(ctx context.Context, w Workload, runs int, dir string) ([]Sample, error) {
	if _, err := exec.LookPath("git"); err != nil {
		return nil, errors.New("git is required for -tool git")
	}
	var samples []Sample
	for run := 1; run <= runs; run++ {
		got, err := runGitOnce(ctx, w, run, dir)
		if err != nil {
			return samples, fmt.Errorf("%s git run %d: %w", w.Name, run, err)
		}
		samples = append(samples, got...)
	}
	return samples, nil
}

func runGitOnce(ctx context.Context, w Workload, run int, dir string) (samples []Sample, err error) {
	root, err := os.MkdirTemp(dir, "pebble-measure-git-")
	if err != nil {
		return nil, err
	}
	defer func() { err = errors.Join(err, os.RemoveAll(root)) }()
	home := filepath.Join(root, ".home")
	work := filepath.Join(root, "work")
	for _, d := range []string{home, work} {
		if err = os.Mkdir(d, 0755); err != nil {
			return nil, err
		}
	}
	empty := filepath.Join(home, "gitconfig")
	if err = os.WriteFile(empty, nil, 0600); err != nil {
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
		"GIT_AUTHOR_NAME=Measure", "GIT_AUTHOR_EMAIL=measure@example.invalid", "GIT_COMMITTER_NAME=Measure", "GIT_COMMITTER_EMAIL=measure@example.invalid")
	git := func(args ...string) error {
		cmd := exec.CommandContext(ctx, "git", append([]string{"-c", "core.autocrlf=false", "-c", "gc.auto=0", "-c", "commit.gpgSign=false", "-c", "advice.detachedHead=false"}, args...)...)
		cmd.Dir, cmd.Env = work, env
		if out, err := cmd.CombinedOutput(); err != nil {
			return fmt.Errorf("git %v: %w: %s", args, err, out)
		}
		return nil
	}
	measure := func(phase string, op func() error) error {
		start := time.Now()
		if err := op(); err != nil {
			return fmt.Errorf("%s: %w", phase, err)
		}
		samples = append(samples, Sample{Workload: w.Name, Run: run, Phase: phase, Elapsed: time.Since(start), IO: Counters{Source: gitSource}})
		return nil
	}
	commitAll := func() error {
		if err := git("add", "-A"); err != nil {
			return err
		}
		return git("commit", "-q", "-m", "measure")
	}
	if err = testfixture.Materialize(work, w.Older); err != nil {
		return nil, err
	}
	if err = measure("snapshot-first", func() error {
		if err := git("init", "-q", "-b", "main"); err != nil {
			return err
		}
		return commitAll()
	}); err != nil {
		return nil, err
	}
	if err = git("branch", "older"); err != nil {
		return nil, err
	}
	if err = apply(work, w.Older, w.Newer); err != nil {
		return nil, err
	}
	if err = measure("snapshot-second", commitAll); err != nil {
		return nil, err
	}
	for _, step := range []struct {
		phase, branch string
		want          []testfixture.File
	}{{"checkout-older", "older", w.Older}, {"checkout-newer", "main", w.Newer}} {
		if err = measure(step.phase, func() error { return git("checkout", "-q", step.branch) }); err != nil {
			return nil, err
		}
		if err = Verify(work, nil, step.want); err != nil {
			return nil, fmt.Errorf("after git %s: %w", step.phase, err)
		}
	}
	err = measure("fsck", func() error { return git("fsck", "--no-progress") })
	return samples, err
}
