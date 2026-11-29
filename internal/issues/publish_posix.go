//go:build !windows

package issues

import (
	"errors"
	"os"
	"path/filepath"
)

func syncDirectory(dir string) error {
	f, err := os.Open(dir)
	if err != nil {
		return err
	}
	return errors.Join(f.Sync(), f.Close())
}

// publish renames source to target and syncs the directory. Without replace a
// hard link makes creation exclusive, so a number is never reassigned.
func publish(source, target string, replace bool) error {
	if replace {
		if err := os.Rename(source, target); err != nil {
			return err
		}
	} else {
		if err := os.Link(source, target); err != nil {
			return err
		}
		if err := os.Remove(source); err != nil {
			return err
		}
	}
	return syncDirectory(filepath.Dir(target))
}

func ensureDirectory(dir string) error {
	info, err := os.Lstat(dir)
	if err == nil {
		if !info.IsDir() || info.Mode()&os.ModeSymlink != 0 {
			return errors.New("issue store is not an ordinary directory")
		}
		return nil
	}
	if !errors.Is(err, os.ErrNotExist) {
		return err
	}
	if _, err = os.Lstat(filepath.Dir(dir)); err != nil {
		return err // never create .pebble itself
	}
	if err = os.Mkdir(dir, 0700); err != nil && !errors.Is(err, os.ErrExist) {
		return err
	}
	return syncDirectory(filepath.Dir(dir))
}
