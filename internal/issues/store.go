// Package issues stores numbered issues for one Pebble repository.
//
// Issues are application data, not history: they live in <repo>/.pebble/issues,
// one JSON document per issue, and never touch objects, refs, HEAD, the index
// or the working tree. Committed snapshots cannot contain them because tree
// paths may not contain a .pebble component. No repository format change or
// migration is involved: a repository without the directory has no issues.
//
// Every change is written to a temporary file, flushed, and published with an
// atomic write-through rename while holding an in-process mutex and a
// cross-process lock, so a reader sees either the old or the new document and
// two writers can never assign the same number.
package issues

import (
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"sort"
	"strconv"
	"strings"
	"sync"
	"time"
	"unicode"
	"unicode/utf8"

	"github.com/suttonwilliamd/pebble/internal/processlock"
	"github.com/suttonwilliamd/pebble/internal/storev2"
)

const (
	format       = "pebble-issue-1"
	MaxTitle     = 200      // runes
	MaxBody      = 32 << 10 // bytes
	MaxNumber    = 999999999
	maxFileBytes = 1 << 20
	maxIssues    = 100000
	lockWait     = 10 * time.Second
)

const (
	StateOpen   = "open"
	StateClosed = "closed"
)

var (
	ErrNotFound = errors.New("issue not found")
	// ErrConflict means the issue changed after the caller read it.
	ErrConflict = errors.New("issue changed since it was loaded")
)

// InvalidError is a user-correctable validation failure.
type InvalidError struct{ Message string }

func (e *InvalidError) Error() string { return e.Message }

func invalid(format string, args ...any) error {
	return &InvalidError{fmt.Sprintf(format, args...)}
}

// Event is one entry in an issue's lifecycle.
type Event struct {
	At   time.Time `json:"at"`
	Kind string    `json:"kind"` // opened, edited, closed, reopened, linked, unlinked
	// Commit is the full commit ID for linked/unlinked events.
	Commit string `json:"commit,omitempty"`
}

type Issue struct {
	Format string `json:"format"`
	Number int    `json:"number"`
	// Revision increases with every change; callers pass the revision they
	// read so a stale form cannot silently overwrite a newer change.
	Revision int       `json:"revision"`
	Title    string    `json:"title"`
	Body     string    `json:"body"`
	State    string    `json:"state"`
	Author   string    `json:"author,omitempty"`
	Created  time.Time `json:"created"`
	Updated  time.Time `json:"updated"`
	Events   []Event   `json:"events"`
	// Commits are full IDs of linked commits (for example the fix), in the
	// order they were linked. The store checks only their syntax; callers
	// verify reachability before linking and again when showing them.
	Commits []string `json:"commits,omitempty"`
}

// MaxCommits bounds the commits linked to one issue.
const MaxCommits = 50

func commitID(id string) error {
	parsed, err := storev2.ParseID(id)
	if err != nil || parsed.Kind != storev2.Commit || parsed.String() != id {
		return invalid("That is not a full commit ID.")
	}
	return nil
}

type Store struct {
	dir string
	mu  sync.Mutex
	now func() time.Time
}

// Open returns the store of the repository rooted at root. It creates nothing:
// the directory appears with the first issue.
func Open(root string) *Store {
	return &Store{dir: filepath.Join(root, ".pebble", "issues"), now: time.Now}
}

func fileName(n int) string { return strconv.Itoa(n) + ".json" }

// number parses a published issue file name ("12.json"); 0 means "not one".
func number(name string) int {
	digits, ok := strings.CutSuffix(name, ".json")
	if !ok || digits == "" || digits[0] == '0' || len(digits) > 9 {
		return 0
	}
	n, err := strconv.Atoi(digits)
	if err != nil || strconv.Itoa(n) != digits {
		return 0
	}
	return n
}

func (s *Store) numbers() ([]int, error) {
	entries, err := os.ReadDir(s.dir)
	if errors.Is(err, os.ErrNotExist) {
		return nil, nil
	}
	if err != nil {
		return nil, err
	}
	var out []int
	for _, e := range entries {
		if n := number(e.Name()); n > 0 {
			if !e.Type().IsRegular() {
				return nil, fmt.Errorf("issue %d is not a regular file", n)
			}
			out = append(out, n)
		}
	}
	if len(out) > maxIssues {
		return nil, fmt.Errorf("more than %d issues", maxIssues)
	}
	sort.Ints(out)
	return out, nil
}

// List returns every issue, highest number first.
func (s *Store) List() ([]Issue, error) {
	numbers, err := s.numbers()
	if err != nil {
		return nil, err
	}
	out := make([]Issue, 0, len(numbers))
	for i := len(numbers) - 1; i >= 0; i-- {
		issue, err := s.read(numbers[i])
		if err != nil {
			return nil, err
		}
		out = append(out, issue)
	}
	return out, nil
}

// Get returns one issue or ErrNotFound.
func (s *Store) Get(n int) (Issue, error) {
	if n < 1 || n > MaxNumber {
		return Issue{}, ErrNotFound
	}
	return s.read(n)
}

func (s *Store) read(n int) (Issue, error) {
	f, err := os.Open(filepath.Join(s.dir, fileName(n)))
	if errors.Is(err, os.ErrNotExist) {
		return Issue{}, ErrNotFound
	}
	if err != nil {
		return Issue{}, err
	}
	defer f.Close()
	data, err := io.ReadAll(io.LimitReader(f, maxFileBytes+1))
	if err != nil {
		return Issue{}, err
	}
	if len(data) > maxFileBytes {
		return Issue{}, fmt.Errorf("issue %d: document too large", n)
	}
	var issue Issue
	decoder := json.NewDecoder(bytes.NewReader(data))
	decoder.DisallowUnknownFields()
	if err = decoder.Decode(&issue); err != nil {
		return Issue{}, fmt.Errorf("issue %d: %w", n, err)
	}
	if decoder.More() {
		return Issue{}, fmt.Errorf("issue %d: trailing data", n)
	}
	if err = issue.check(n); err != nil {
		return Issue{}, fmt.Errorf("issue %d: %w", n, err)
	}
	return issue, nil
}

// check validates a stored document as strictly as new input.
func (i *Issue) check(n int) error {
	if i.Format != format || i.Number != n || i.Revision < 1 || len(i.Events) == 0 {
		return errors.New("malformed document")
	}
	if i.State != StateOpen && i.State != StateClosed {
		return errors.New("unknown state")
	}
	if _, err := cleanTitle(i.Title); err != nil {
		return err
	}
	if _, err := cleanBody(i.Body); err != nil {
		return err
	}
	if len(i.Commits) > MaxCommits {
		return errors.New("too many linked commits")
	}
	seen := map[string]bool{}
	for _, id := range i.Commits {
		if err := commitID(id); err != nil || seen[id] {
			return errors.New("malformed linked commit")
		}
		seen[id] = true
	}
	for _, e := range i.Events {
		if e.Commit != "" && commitID(e.Commit) != nil {
			return errors.New("malformed event commit")
		}
	}
	return nil
}

func cleanTitle(title string) (string, error) {
	title = strings.TrimSpace(title)
	switch {
	case title == "":
		return "", invalid("A title is required.")
	case !utf8.ValidString(title):
		return "", invalid("The title is not valid text.")
	case utf8.RuneCountInString(title) > MaxTitle:
		return "", invalid("The title is longer than %d characters.", MaxTitle)
	case strings.ContainsFunc(title, unicode.IsControl):
		return "", invalid("The title cannot contain line breaks or control characters.")
	}
	return title, nil
}

func cleanBody(body string) (string, error) {
	body = strings.ReplaceAll(body, "\r\n", "\n")
	body = strings.TrimRight(body, " \t\n")
	switch {
	case !utf8.ValidString(body):
		return "", invalid("The description is not valid text.")
	case len(body) > MaxBody:
		return "", invalid("The description is longer than %d KiB.", MaxBody>>10)
	case strings.ContainsFunc(body, func(r rune) bool { return unicode.IsControl(r) && r != '\n' && r != '\t' }):
		return "", invalid("The description cannot contain control characters.")
	}
	return body, nil
}

func (s *Store) stamp() time.Time { return s.now().UTC().Truncate(time.Second) }

// locked runs fn holding both the in-process mutex and the cross-process lock.
// Only creation may create the store directory.
func (s *Store) locked(create bool, fn func() error) (err error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	if create {
		err = ensureDirectory(s.dir)
	} else if _, err = os.Lstat(s.dir); errors.Is(err, os.ErrNotExist) {
		err = ErrNotFound
	}
	if err != nil {
		return err
	}
	deadline := time.Now().Add(lockWait)
	for {
		unlock, e := processlock.Acquire(filepath.Join(s.dir, "lock"))
		if e == nil {
			defer func() { err = errors.Join(err, unlock()) }()
			return fn()
		}
		if time.Now().After(deadline) {
			return fmt.Errorf("issue store is busy: %w", e)
		}
		time.Sleep(15 * time.Millisecond)
	}
}

// Create files a new open issue under the next unused number.
func (s *Store) Create(title, body, author string) (Issue, error) {
	title, err := cleanTitle(title)
	if err != nil {
		return Issue{}, err
	}
	if body, err = cleanBody(body); err != nil {
		return Issue{}, err
	}
	author = strings.TrimSpace(author)
	if !utf8.ValidString(author) || len(author) > 200 || strings.ContainsFunc(author, unicode.IsControl) {
		author = ""
	}
	var created Issue
	err = s.locked(true, func() error {
		numbers, err := s.numbers()
		if err != nil {
			return err
		}
		next := 1
		if len(numbers) > 0 {
			next = numbers[len(numbers)-1] + 1
		}
		if next > MaxNumber {
			return errors.New("issue numbers exhausted")
		}
		now := s.stamp()
		created = Issue{Format: format, Number: next, Revision: 1, Title: title, Body: body, State: StateOpen, Author: author,
			Created: now, Updated: now, Events: []Event{{At: now, Kind: "opened"}}}
		return s.write(created, false)
	})
	if err != nil {
		return Issue{}, err
	}
	return created, nil
}

// maxEvents bounds one issue's lifecycle; further changes are refused.
const maxEvents = 1000

// update applies change to issue n. change returns the event to record, or a
// zero Event for "already in that state", which succeeds without a write even
// from a stale page. A real change is refused with ErrConflict unless expected
// is the revision currently stored.
func (s *Store) update(n, expected int, change func(*Issue) (Event, error)) (Issue, error) {
	if n < 1 || n > MaxNumber {
		return Issue{}, ErrNotFound
	}
	var out Issue
	err := s.locked(false, func() error {
		current, err := s.read(n)
		if err != nil {
			return err
		}
		next := current
		next.Events = append([]Event(nil), current.Events...)
		event, err := change(&next)
		if err != nil {
			return err
		}
		if event.Kind == "" {
			out = current
			return nil
		}
		if current.Revision != expected {
			return ErrConflict
		}
		if len(current.Events) >= maxEvents {
			return invalid("This issue has too much history to change further.")
		}
		event.At = s.stamp()
		next.Revision, next.Updated = current.Revision+1, event.At
		next.Events = append(next.Events, event)
		if err = s.write(next, true); err != nil {
			return err
		}
		out = next
		return nil
	})
	return out, err
}

// Edit replaces the title and description. Unchanged text records nothing.
func (s *Store) Edit(n, expected int, title, body string) (Issue, error) {
	title, err := cleanTitle(title)
	if err != nil {
		return Issue{}, err
	}
	if body, err = cleanBody(body); err != nil {
		return Issue{}, err
	}
	return s.update(n, expected, func(i *Issue) (Event, error) {
		if i.Title == title && i.Body == body {
			return Event{}, nil
		}
		i.Title, i.Body = title, body
		return Event{Kind: "edited"}, nil
	})
}

// SetState closes or reopens an issue.
func (s *Store) SetState(n, expected int, state string) (Issue, error) {
	kind := map[string]string{StateOpen: "reopened", StateClosed: "closed"}[state]
	if kind == "" {
		return Issue{}, invalid("Unknown issue state.")
	}
	return s.update(n, expected, func(i *Issue) (Event, error) {
		if i.State == state {
			return Event{}, nil
		}
		i.State = state
		return Event{Kind: kind}, nil
	})
}

// Link records commit (a full commit ID) on the issue. Linking it again is a no-op.
func (s *Store) Link(n, expected int, commit string) (Issue, error) {
	if err := commitID(commit); err != nil {
		return Issue{}, err
	}
	return s.update(n, expected, func(i *Issue) (Event, error) {
		for _, id := range i.Commits {
			if id == commit {
				return Event{}, nil
			}
		}
		if len(i.Commits) >= MaxCommits {
			return Event{}, invalid("An issue can link at most %d commits.", MaxCommits)
		}
		i.Commits = append(append([]string(nil), i.Commits...), commit)
		return Event{Kind: "linked", Commit: commit}, nil
	})
}

// Unlink removes a linked commit. Unlinking one that is not linked is a no-op.
func (s *Store) Unlink(n, expected int, commit string) (Issue, error) {
	if err := commitID(commit); err != nil {
		return Issue{}, err
	}
	return s.update(n, expected, func(i *Issue) (Event, error) {
		kept := make([]string, 0, len(i.Commits))
		for _, id := range i.Commits {
			if id != commit {
				kept = append(kept, id)
			}
		}
		if len(kept) == len(i.Commits) {
			return Event{}, nil
		}
		if len(kept) == 0 {
			kept = nil
		}
		i.Commits = kept
		return Event{Kind: "unlinked", Commit: commit}, nil
	})
}

func (s *Store) write(issue Issue, replace bool) error {
	if err := issue.check(issue.Number); err != nil {
		return err
	}
	data, err := json.MarshalIndent(issue, "", "  ")
	if err != nil {
		return err
	}
	if len(data) > maxFileBytes {
		return invalid("This issue has too much history to change further.")
	}
	return publishBytes(s.dir, fileName(issue.Number), append(data, '\n'), replace)
}

func publishBytes(dir, name string, data []byte, replace bool) (err error) {
	f, err := os.CreateTemp(dir, ".tmp-")
	if err != nil {
		return err
	}
	temporary := f.Name()
	defer func() {
		if err != nil {
			_ = f.Close()
			_ = os.Remove(temporary)
		}
	}()
	if _, err = f.Write(data); err != nil {
		return err
	}
	if err = f.Sync(); err != nil {
		return err
	}
	if err = f.Close(); err != nil {
		return err
	}
	return publish(temporary, filepath.Join(dir, name), replace)
}
