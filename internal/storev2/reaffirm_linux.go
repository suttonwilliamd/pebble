//go:build linux

package storev2

import (
	"context"
	"errors"
	"fmt"
	"io"
	"os"
	"path/filepath"

	"golang.org/x/sys/unix"
)

// The fresh Linux durability barrier is applied to the same verified ordinary
// immutable file descriptor and its anchored directory. Unlike replacing with
// an identical staged copy, this does not dirty a new inode or rename an object.
// Keep every content/hash/EOF/graph/pack check and every cancellation/fault
// boundary. This is only qualified for Linux; all other platforms keep the
// established replacement path. Cooperating writers still hold the store lock
// here; unrelated external metadata mutation remains unsupported and the
// identity checks below fail closed where observed.
func (s *Store) reaffirm(ctx context.Context, id ID, buffer []byte, budget *uint64) error {
	return s.reaffirmLoose(ctx, id, buffer, budget, true)
}

// Only called after the existing loose object and every published packed
// duplicate have passed s.load under the writer guard. Inspect caller input
// exactly, including EOF and capabilities, before attempting fresh barriers.
func (s *Store) reaffirmExistingPut(ctx context.Context, id ID, source io.Reader, buffer []byte) (bool, error) {
	n, err := inspect(ctx, id, source, nil, nil, buffer, nil)
	if err != nil {
		return true, corrupt(id, err)
	}
	if n.symlinks {
		if err = s.requireFilesystem(); err != nil {
			return true, err
		}
	}
	if n.committer {
		if err = s.requireStaging(); err != nil {
			return true, err
		}
	}
	return true, s.reaffirmLoose(ctx, id, buffer, nil, false)
}

func (s *Store) reaffirmLoose(ctx context.Context, id ID, buffer []byte, budget *uint64, allowPacked bool) (err error) {
	path := s.objectPath(id)
	dirPath := filepath.Dir(path)
	leaf := filepath.Base(path)
	dirInfo, e := os.Lstat(dirPath)
	if e != nil || !dirInfo.IsDir() {
		if e == nil {
			e = fmt.Errorf("not an ordinary objects directory: %s", dirPath)
		}
		return storageError("open closure directory", e)
	}
	dirFD, e := unix.Open(dirPath, unix.O_RDONLY|unix.O_DIRECTORY|unix.O_NOFOLLOW|unix.O_CLOEXEC, 0)
	if e != nil {
		return storageError("open closure directory", e)
	}
	dir := os.NewFile(uintptr(dirFD), dirPath)
	defer func() {
		if dir != nil {
			err = errors.Join(err, dir.Close())
		}
	}()
	openedDir, e := dir.Stat()
	if e != nil || !os.SameFile(dirInfo, openedDir) {
		if e == nil {
			e = fmt.Errorf("objects directory changed while opening")
		}
		return storageError("open closure directory", e)
	}
	sourceFD, e := unix.Openat(dirFD, leaf, unix.O_RDONLY|unix.O_NOFOLLOW|unix.O_CLOEXEC|unix.O_NONBLOCK, 0)
	if e != nil {
		if allowPacked && errors.Is(e, unix.ENOENT) {
			currentDir, dErr := os.Lstat(dirPath)
			if dErr != nil || !os.SameFile(openedDir, currentDir) {
				if dErr == nil {
					dErr = fmt.Errorf("objects directory changed")
				}
				return storageError("closure directory identity", dErr)
			}
			return s.reaffirmPacked(ctx, id, buffer, budget)
		}
		return corrupt(id, e)
	}
	source := os.NewFile(uintptr(sourceFD), path)
	defer func() {
		if source != nil {
			err = errors.Join(err, source.Close())
		}
	}()
	var original unix.Stat_t
	if e = unix.Fstat(sourceFD, &original); e != nil {
		return corrupt(id, e)
	}
	if original.Mode&unix.S_IFMT != unix.S_IFREG {
		return corrupt(id, fmt.Errorf("closure object is not an ordinary file"))
	}
	sourceInfo, e := source.Stat()
	if e != nil {
		return corrupt(id, e)
	}

	// Check stable content/identity for the descriptor and namespace. Fstatat
	// is relative to the directory fd, not a second pathname traversal.
	same := func(a, b unix.Stat_t) bool {
		return a.Dev == b.Dev && a.Ino == b.Ino && a.Mode == b.Mode && a.Size == b.Size &&
			a.Mtim == b.Mtim && a.Ctim == b.Ctim
	}
	check := func() error {
		var fd, name unix.Stat_t
		if e := unix.Fstat(sourceFD, &fd); e != nil {
			return e
		}
		if e := unix.Fstatat(dirFD, leaf, &name, unix.AT_SYMLINK_NOFOLLOW); e != nil {
			return e
		}
		currentSource, e := os.Lstat(path)
		if e != nil {
			return e
		}
		currentDir, e := os.Lstat(dirPath)
		if e != nil {
			return e
		}
		if !same(original, fd) || !same(original, name) || !currentSource.Mode().IsRegular() ||
			!os.SameFile(sourceInfo, currentSource) || !currentDir.IsDir() || !os.SameFile(openedDir, currentDir) {
			return fmt.Errorf("closure object or directory changed during verification/barrier")
		}
		return nil
	}
	if e = check(); e != nil {
		return corrupt(id, e)
	}
	if _, e = inspect(ctx, id, source, nil, nil, buffer, budget); e != nil {
		return corrupt(id, e)
	}
	if e = ctx.Err(); e != nil {
		return e
	}
	if e = s.inject("file-sync", path); e != nil {
		return storageError("file sync", e)
	}
	if e = check(); e != nil {
		return corrupt(id, e)
	}
	if e = source.Sync(); e != nil {
		return storageError("file sync", e)
	}
	if e = check(); e != nil {
		return corrupt(id, e)
	}
	// Preserve close fault hook before the namespace barrier. Keep descriptor
	// open through directory sync for final anchored file/identity verification.
	if e = s.inject("close", path); e != nil {
		return storageError("close closure source", e)
	}
	if e = ctx.Err(); e != nil {
		return e
	}
	if e = s.inject("before-publish", path); e != nil {
		return storageError("before closure namespace barrier", e)
	}
	if e = ctx.Err(); e != nil {
		return e
	}
	if e = check(); e != nil {
		return corrupt(id, e)
	}
	if e = s.inject("namespace-sync", path); e != nil {
		return storageError("closure namespace sync", errors.Join(ErrPublicationUncertain, e))
	}
	if e = dir.Sync(); e != nil {
		return storageError("closure namespace sync", errors.Join(ErrPublicationUncertain, e))
	}
	if e = check(); e != nil {
		return corrupt(id, e)
	}
	if e = s.inject("after-publish", path); e != nil {
		return storageError("closure durability acknowledgement", errors.Join(ErrPublicationUncertain, e))
	}
	if e = ctx.Err(); e != nil {
		return e
	}
	if e = check(); e != nil {
		return corrupt(id, e)
	}
	if e = source.Close(); e != nil {
		source = nil
		return storageError("close closure source", e)
	}
	source = nil
	if e = dir.Close(); e != nil {
		dir = nil
		return storageError("close closure directory", errors.Join(ErrPublicationUncertain, e))
	}
	dir = nil
	if e = ctx.Err(); e != nil {
		return e
	}
	s.rememberDurable(id)
	return nil
}
