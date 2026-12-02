package main

import (
	"bufio"
	"context"
	"errors"
	"fmt"
	"io"
	"os"
	"strings"

	"github.com/suttonwilliamd/pebble/internal/repository"
)

// promptUnsaved asks what to do with unsaved work a checkout would overwrite.
// It is nil when standard input is not a terminal: noninteractive checkouts
// refuse unless --save or --discard is given. Tests replace it.
var promptUnsaved = terminalPrompt()

func terminalPrompt() func(*repository.CheckoutConflictError, io.Writer) (repository.UnsavedWork, error) {
	if !isTerminal(os.Stdin) || !isTerminal(os.Stdout) {
		return nil
	}
	in := bufio.NewReader(os.Stdin)
	return func(conflict *repository.CheckoutConflictError, w io.Writer) (repository.UnsavedWork, error) {
		return askUnsaved(conflict, in, w)
	}
}

func askUnsaved(conflict *repository.CheckoutConflictError, in *bufio.Reader, w io.Writer) (repository.UnsavedWork, error) {
	fmt.Fprintln(w, conflict.Error())
	for {
		fmt.Fprint(w, "\n[c] Cancel (default)  [s] Save and continue  [d] Discard and continue\nChoice: ")
		line, err := in.ReadString('\n')
		if err != nil && line == "" {
			return repository.RefuseUnsaved, nil // end of input cancels
		}
		switch strings.ToLower(strings.TrimSpace(line)) {
		case "", "c", "cancel":
			return repository.RefuseUnsaved, nil
		case "s", "save":
			return repository.SaveUnsaved, nil
		case "d", "discard":
			return repository.DiscardUnsaved, nil
		}
	}
}

func handleCheckout(params []string, repo *repository.Repository, w io.Writer) error {
	unsaved, explicit := repository.RefuseUnsaved, false
	for len(params) > 1 {
		switch params[0] {
		case "--save":
			unsaved = repository.SaveUnsaved
		case "--discard":
			unsaved = repository.DiscardUnsaved
		default:
			return errors.New("usage: pebble checkout [--save|--discard] <branch>")
		}
		if explicit {
			return errors.New("choose one of --save or --discard")
		}
		explicit, params = true, params[1:]
	}
	if len(params) != 1 || strings.HasPrefix(params[0], "-") {
		return errors.New("usage: pebble checkout [--save|--discard] <branch>")
	}
	branch := params[0]
	ctx := context.Background()
	saved, err := repo.CheckoutWith(ctx, branch, unsaved)
	var conflict *repository.CheckoutConflictError
	if !explicit && errors.As(err, &conflict) {
		if promptUnsaved == nil {
			return fmt.Errorf("%w\nor rerun with --save (keep them in pebble saved) or --discard", err)
		}
		choice, perr := promptUnsaved(conflict, w)
		if perr != nil {
			return perr
		}
		if choice == repository.RefuseUnsaved {
			return errors.New("checkout cancelled; nothing was changed")
		}
		unsaved = choice
		saved, err = repo.CheckoutWith(ctx, branch, unsaved)
	}
	if err != nil {
		return err
	}
	if saved != nil {
		fmt.Fprintf(w, "Saved %d path(s) as %s; see pebble saved show %s\n", len(saved.Entries), saved.ID, saved.ID)
	} else if unsaved == repository.DiscardUnsaved {
		fmt.Fprintln(w, "Discarded unsaved work on the paths checkout changed.")
	}
	_, err = fmt.Fprintln(w, "Switched to branch:", branch)
	return err
}

func handleSaved(params []string, cwd string, repo *repository.Repository, w io.Writer) error {
	usage := errors.New("usage: pebble saved [list | show <id> [path...] | restore [--copy] <id> [path...] | drop <id>]")
	if len(params) == 0 || params[0] == "list" {
		if len(params) > 1 {
			return usage
		}
		list, err := repo.SavedEditsList()
		if err != nil {
			return err
		}
		if len(list) == 0 {
			_, err = fmt.Fprintln(w, "No saved edits.")
			return err
		}
		for _, rec := range list {
			state := ""
			if !rec.Complete() {
				state = " (interrupted save; restore what was set aside)"
			}
			fmt.Fprintf(w, "%s  %s  from %s before checkout of %s%s\n", rec.ID, rec.Created.Local().Format("2006-01-02 15:04"), rec.Branch, rec.Target, state)
			for _, e := range rec.Entries {
				fmt.Fprintf(w, "  %-10s %s (%s)\n", e.Kind, e.Path, e.Reason)
			}
		}
		return nil
	}
	cmd, params := params[0], params[1:]
	copyMode := false
	if cmd == "restore" && len(params) > 0 && params[0] == "--copy" {
		copyMode, params = true, params[1:]
	}
	if len(params) == 0 || cmd == "drop" && len(params) != 1 {
		return usage
	}
	id, inputs := params[0], params[1:]
	paths := make([]string, 0, len(inputs))
	for _, input := range inputs {
		name, err := inspectionPath(cwd, repo, input)
		if err != nil {
			return err
		}
		paths = append(paths, name)
	}
	switch cmd {
	case "show":
		return repo.PreviewSavedEdits(context.Background(), id, paths, w)
	case "restore":
		results, err := repo.RestoreSavedEdits(context.Background(), id, paths, copyMode)
		for _, res := range results {
			where := ""
			if res.Location != "" && res.Location != res.Path {
				where = " -> " + res.Location
			}
			fmt.Fprintf(w, "%s: %s%s\n", res.Path, res.Outcome, where)
		}
		return err
	case "drop":
		if err := repo.DropSavedEdits(id); err != nil {
			return err
		}
		_, err := fmt.Fprintln(w, "Deleted saved edits", id)
		return err
	}
	return usage
}
