package repository

import (
	"errors"
	"fmt"
	"os"
	"strings"
)

// StepError names the working-tree step that failed and the path it was
// working on. It wraps the underlying error unchanged.
type StepError struct {
	Step, Path string
	Err        error
}

func (e *StepError) Error() string {
	if e.Path == "" {
		return e.Step + ": " + e.Err.Error()
	}
	return e.Step + " " + e.Path + ": " + e.Err.Error()
}
func (e *StepError) Unwrap() error { return e.Err }

// stepTracker records the step in progress so an error leaving a function can
// be labelled with it, whatever operation inside the step produced it.
type stepTracker struct{ step, path string }

func (s *stepTracker) at(step, path string) { s.step, s.path = step, path }

// label wraps err with the current step unless it already names one.
func (s *stepTracker) label(err error) error {
	var named *StepError
	if err == nil || s.step == "" || errors.As(err, &named) {
		return err
	}
	return &StepError{Step: s.step, Path: s.path, Err: err}
}

// stepRetireJournal is the last step: the change is complete once the journal
// has been renamed away, and only its private copy remains to be removed.
const stepRetireJournal = "retiring the finished recovery journal"

// OperationError is a failed checkout or restore: the command, the step that
// failed, and what state that left: untouched, interrupted with a recovery
// journal for pebble recover, or completed with only journal cleanup failing.
type OperationError struct {
	Command     string
	Interrupted bool // a recovery journal was left in place
	Completed   bool // the change finished; only removing its retired journal failed
	Err         error
}

func (e *OperationError) Error() string {
	outcome := "no working files were changed"
	switch {
	case e.Interrupted:
		outcome = "it stopped part-way and kept its recovery journal; run pebble recover to finish or roll it back"
	case e.Completed:
		outcome = "the change itself completed; only removing its finished journal failed, which leaves harmless private files under .pebble"
	}
	// Operating-system messages often end in a period; keep one sentence.
	detail := strings.TrimRight(e.Err.Error(), ". \r\n")
	var named *StepError
	if errors.As(e.Err, &named) {
		return fmt.Sprintf("%s: failed while %s; %s", e.Command, detail, outcome)
	}
	return fmt.Sprintf("%s: %s; %s", e.Command, detail, outcome)
}
func (e *OperationError) Unwrap() error { return e.Err }

// explain turns a checkout or restore failure into an OperationError, deciding
// "untouched" versus "interrupted" from the journal actually on disk.
func (r *Repository) explain(command string, err error) error {
	if err == nil {
		return nil
	}
	_, journal := os.Lstat(r.journalPath())
	var named *StepError
	retired := errors.As(err, &named) && named.Step == stepRetireJournal
	return &OperationError{Command: command, Interrupted: journal == nil, Completed: journal != nil && retired, Err: err}
}
