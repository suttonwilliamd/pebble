package storev2

import (
	"crypto/sha256"
	"errors"
	"fmt"
	"os"
	"path/filepath"
)

// RefStamp is a cheap, UNVERIFIED change hint for symbolic HEAD and the ref
// catalog: a digest of the names, sizes and modification times of the metadata
// files that hold them. It reads no file contents and takes no guard. Equal
// stamps suggest, but never prove, an unchanged catalog, so it may only decide
// when to re-read through Head/ListRefs/ReadRefSnapshot — never replace them.
func (s *Store) RefStamp() (string, error) {
	if err := s.guard(); err != nil {
		return "", err
	}
	h := sha256.New()
	stat := func(label, path string) error {
		info, err := os.Lstat(path)
		if errors.Is(err, os.ErrNotExist) {
			_, err = fmt.Fprintf(h, "%q absent\n", label)
			return err
		}
		if err != nil {
			return err
		}
		_, err = fmt.Fprintf(h, "%q %d %d %d\n", label, info.Mode(), info.Size(), info.ModTime().UnixNano())
		return err
	}
	for _, name := range []string{"format", "HEAD", "ref-state"} {
		if err := stat(name, filepath.Join(s.meta, name)); err != nil {
			return "", err
		}
	}
	entries, err := os.ReadDir(filepath.Join(s.meta, "refs"))
	if err != nil {
		return "", err
	}
	for _, entry := range entries {
		if err = stat("refs/"+entry.Name(), filepath.Join(s.meta, "refs", entry.Name())); err != nil {
			return "", err
		}
	}
	return fmt.Sprintf("%x", h.Sum(nil)), nil
}
