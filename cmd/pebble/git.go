package main

import (
	"context"
	"errors"
	"fmt"
	"io"
	"path/filepath"
	"regexp"
	"sort"
	"strings"

	"github.com/suttonwilliamd/pebble/internal/repository"
)

const gitUsage = `usage: pebble git import <git-repository> <new-pebble-directory>
       pebble git export <new-git-directory>   (run inside a Pebble repository)`

// scp-like Git remotes such as git@example.com:owner/repo.git
var scpRemote = regexp.MustCompile(`^[^/\\:]+@[^/\\:]+:`)

// handleGit converts between Pebble and Git repositories natively: Pebble
// never runs Git, and never fetches over the network.
func handleGit(params []string, cwd string, w io.Writer) error {
	if len(params) == 0 {
		return errors.New(gitUsage)
	}
	abs := func(p string) string {
		if filepath.IsAbs(p) {
			return p
		}
		return filepath.Join(cwd, p)
	}
	ctx := context.Background()
	switch params[0] {
	case "import":
		if len(params) != 3 {
			return errors.New(gitUsage)
		}
		source := params[1]
		if strings.Contains(source, "://") || scpRemote.MatchString(source) {
			return fmt.Errorf("pebble git import reads a local Git repository and never fetches over the network; clone %s with git first, then import the local clone", source)
		}
		result, err := repository.ImportGit(ctx, abs(source), abs(params[2]))
		if err != nil {
			return err
		}
		fmt.Fprintf(w, "Imported %d commits, %d branches and %d tags into %s (HEAD %s)\n",
			len(result.Commits), len(result.Branches), len(result.Tags), abs(params[2]), strings.TrimPrefix(result.Head, "heads/"))
		if result.DroppedHeaders > 0 {
			fmt.Fprintf(w, "Note: %d commits had signatures or other extra headers, which Pebble does not store; re-exporting them gives new commit IDs\n", result.DroppedHeaders)
		}
		if result.CommitterTimesDropped > 0 {
			fmt.Fprintf(w, "Note: %d commits had a committer time different from the author time; Pebble keeps the author time\n", result.CommitterTimesDropped)
		}
		if result.AnnotatedTags > 0 {
			fmt.Fprintf(w, "Note: %d annotated tags were imported as plain tags of their commits\n", result.AnnotatedTags)
		}
		if len(result.SkippedTags) > 0 {
			sort.Strings(result.SkippedTags)
			fmt.Fprintf(w, "Note: skipped tags that do not point at commits: %s\n", strings.Join(result.SkippedTags, ", "))
		}
		if result.IgnoredOtherRefs > 0 {
			fmt.Fprintf(w, "Note: ignored %d refs that are not branches or tags (for example remote-tracking refs)\n", result.IgnoredOtherRefs)
		}
		return nil
	case "export":
		if len(params) != 2 {
			return errors.New(gitUsage)
		}
		repo, err := repository.Open(cwd)
		if err != nil {
			return err
		}
		result, err := repo.ExportGit(ctx, abs(params[1]))
		if err != nil {
			return err
		}
		fmt.Fprintf(w, "Exported %d commits, %d branches and %d tags to the bare Git repository %s (HEAD %s)\n",
			result.Commits, len(result.Branches), len(result.Tags), abs(params[1]), strings.TrimPrefix(result.Head, "refs/heads/"))
		if result.LossyTimes > 0 {
			fmt.Fprintf(w, "Note: %d commits have sub-second times, which Git records to the second\n", result.LossyTimes)
		}
		if len(result.SkippedTags) > 0 {
			fmt.Fprintf(w, "Note: skipped tags that do not point at commits: %s\n", strings.Join(result.SkippedTags, ", "))
		}
		return nil
	}
	return errors.New(gitUsage)
}
