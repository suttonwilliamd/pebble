package issues

import (
	"errors"
	"os"
	"path/filepath"
	"strings"

	"golang.org/x/sys/windows"
)

func nativePath(path string) (*uint16, error) {
	if !strings.HasPrefix(path, `\\?\`) {
		path = `\\?\` + path
	}
	return windows.UTF16PtrFromString(path)
}

// publish renames source to target with MOVEFILE_WRITE_THROUGH. Without
// replace it fails if target exists, so a number is never reassigned.
func publish(source, target string, replace bool) error {
	from, err := nativePath(source)
	if err != nil {
		return err
	}
	to, err := nativePath(target)
	if err != nil {
		return err
	}
	flags := uint32(windows.MOVEFILE_WRITE_THROUGH)
	if replace {
		flags |= windows.MOVEFILE_REPLACE_EXISTING
	}
	return windows.MoveFileEx(from, to, flags)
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
	return nil
}
