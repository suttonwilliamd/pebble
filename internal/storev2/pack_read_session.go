package storev2

// Read-only, operation-local pack proof. This is not a persistent cache or
// hostile concurrent-filesystem snapshot. The ordinary writer publishes
// immutable packs; a changed pack namespace at either boundary fails closed.
import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/binary"
	"errors"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"sort"
)

type packedReadKey struct{}

type packMetadataProof struct {
	present bool
	digest  [32]byte
	info    os.FileInfo
}

type packedReadSession struct {
	store   *Store
	packs   []packInfo
	index   []packMetadataProof
	catalog packMetadataProof
	anchors []os.FileInfo
	marker  string
}

func sameFileStamp(a, b os.FileInfo) bool {
	return a != nil && b != nil && os.SameFile(a, b) && a.Mode() == b.Mode() && a.Size() == b.Size() && a.ModTime().Equal(b.ModTime())
}

// Derived index/catalog bytes are not trusted for offsets. Track their exact
// presence and bytes independently, and reject changes across the read proof.
func metadataProof(path string, limit int64) (_ packMetadataProof, err error) {
	f, err := regular(path)
	if errors.Is(err, os.ErrNotExist) {
		return packMetadataProof{}, nil
	}
	if err != nil {
		return packMetadataProof{}, err
	}
	defer func() { err = errors.Join(err, f.Close()) }()
	info, err := f.Stat()
	if err != nil {
		return packMetadataProof{}, err
	}
	// Preserve readPack's damaged oversized derived-index fallback. Bound the
	// diagnostic proof reading: oversized indexes use old strict reads instead.
	if info.Size() > limit {
		return packMetadataProof{}, invalid("packed session derived metadata limit")
	}
	r := io.LimitReader(f, limit+1)
	bytesRead, err := io.ReadAll(r)
	if err != nil {
		return packMetadataProof{}, err
	}
	final, err := f.Stat()
	if err != nil || int64(len(bytesRead)) != info.Size() || !sameFileStamp(info, final) {
		return packMetadataProof{}, errors.Join(err, ErrConflict)
	}
	binding, err := os.Lstat(path)
	if err != nil || !sameFileStamp(info, binding) {
		return packMetadataProof{}, errors.Join(err, ErrConflict)
	}
	return packMetadataProof{present: true, digest: sha256.Sum256(bytesRead), info: info}, nil
}

func sameMetadata(a, b packMetadataProof) bool {
	return a.present == b.present && a.digest == b.digest && (!a.present || sameFileStamp(a.info, b.info))
}

func (s *Store) snapshotPackRead(ctx context.Context, buffer []byte) (*packedReadSession, error) {
	if err := s.guard(); err != nil {
		return nil, err
	}
	names, err := s.packNames(ctx, true)
	if err != nil || len(names) == 0 {
		return nil, err
	}
	p := &packedReadSession{store: s}
	p.marker, err = s.marker()
	if err != nil {
		return nil, err
	}
	for _, path := range []string{s.root, s.meta, filepath.Join(s.meta, "objects"), filepath.Join(s.meta, "refs")} {
		info, e := os.Lstat(path)
		if e != nil {
			return nil, e
		}
		if !info.IsDir() {
			return nil, invalid("pack read directory binding")
		}
		p.anchors = append(p.anchors, info)
	}
	p.catalog, err = metadataProof(s.packPath("catalog", ""), 12+32*MaxPacks+32)
	if err != nil {
		return nil, err
	}
	total := 0
	for _, name := range names {
		// Existing readPack checks the whole physical checksum/address, canonical
		// record framing, and index contents (or validates each record on fallback).
		pi, e := s.readPack(ctx, name, buffer)
		if e != nil {
			return nil, e
		}
		total += len(pi.entries)
		if total > MaxPackObjects {
			return nil, ErrGraphLimit
		}
		index, e := metadataProof(s.packPath(name, ".idx"), 44+58*MaxPackObjects+32)
		if e != nil {
			// A damaged oversized derived index is recoverable under strict old
			// readPack semantics. Do not use the accelerated proof for that case.
			if errors.Is(e, ErrInvalidObject) {
				return nil, nil
			}
			return nil, e
		}
		p.packs = append(p.packs, pi)
		p.index = append(p.index, index)
	}
	// Catch publication/redirection while the initial or final full pack
	// scans themselves were running. The final namespace check is bounded
	// but not an atomic snapshot against arbitrary hostile mutation.
	endNames, err := s.packNames(ctx, true)
	if err != nil || len(endNames) != len(names) {
		return nil, errors.Join(err, ErrConflict)
	}
	for i, name := range endNames {
		if name != names[i] {
			return nil, ErrConflict
		}
		binding, e := os.Lstat(s.packPath(name, ".pack"))
		if e != nil || !sameFileStamp(p.packs[i].info, binding) {
			return nil, errors.Join(e, ErrConflict)
		}
	}
	endCatalog, err := metadataProof(s.packPath("catalog", ""), 12+32*MaxPacks+32)
	if err != nil || !sameMetadata(p.catalog, endCatalog) {
		return nil, errors.Join(err, ErrConflict)
	}
	for i, path := range []string{s.root, s.meta, filepath.Join(s.meta, "objects"), filepath.Join(s.meta, "refs")} {
		binding, e := os.Lstat(path)
		if e != nil || !os.SameFile(p.anchors[i], binding) || p.anchors[i].Mode() != binding.Mode() {
			return nil, errors.Join(e, ErrConflict)
		}
	}
	return p, nil
}

func (p *packedReadSession) validate(ctx context.Context, buffer []byte) error {
	q, err := p.store.snapshotPackRead(ctx, buffer)
	if err != nil {
		return err
	}
	if q == nil || q.marker != p.marker || len(p.packs) != len(q.packs) || !sameMetadata(p.catalog, q.catalog) {
		return fmt.Errorf("pack namespace changed during read; retry: %w", ErrConflict)
	}
	for i, info := range p.anchors {
		if !os.SameFile(info, q.anchors[i]) || q.anchors[i].Mode() != info.Mode() {
			return fmt.Errorf("repository directory changed during read; retry: %w", ErrConflict)
		}
	}
	for i, pi := range p.packs {
		other := q.packs[i]
		if pi.name != other.name || !sameFileStamp(pi.info, other.info) || !sameMetadata(p.index[i], q.index[i]) || len(pi.entries) != len(other.entries) {
			return fmt.Errorf("pack changed during read; retry: %w", ErrConflict)
		}
		for j, e := range pi.entries {
			if e != other.entries[j] {
				return fmt.Errorf("pack record changed during read; retry: %w", ErrConflict)
			}
		}
	}
	return nil
}

func (s *Store) withPackedReadSession(ctx context.Context, buffer []byte, read func(context.Context) error) error {
	if existing, ok := ctx.Value(packedReadKey{}).(*packedReadSession); ok && existing.store == s {
		return read(ctx)
	}
	p, err := s.snapshotPackRead(ctx, buffer)
	if err != nil {
		return corrupt(ID{}, err)
	}
	if p == nil {
		return read(ctx)
	}
	if err = read(context.WithValue(ctx, packedReadKey{}, p)); err != nil {
		return err
	}
	// Repeat the full physical/index/catalog validation, not just stamp checks.
	if err = p.validate(ctx, buffer); err != nil {
		return corrupt(ID{}, err)
	}
	return nil
}

// Reopen each requested physical representation with the original verified
// file identity, recheck the exact record header, and re-read the complete
// typed envelope from the bounded section. Result bytes remain provisional
// until the enclosing operation completes its fresh final physical scan.
func (p *packedReadSession) packed(ctx context.Context, id ID, wire, payload io.Writer, buffer []byte, budget *uint64) (*node, bool, error) {
	var result *node
	found := false
	for _, pi := range p.packs {
		i := sort.Search(len(pi.entries), func(i int) bool { return !idLess(pi.entries[i].id, id) })
		if i == len(pi.entries) || pi.entries[i].id != id {
			continue
		}
		e := pi.entries[i]
		f, err := regular(p.store.packPath(pi.name, ".pack"))
		if err != nil {
			return nil, true, err
		}
		n, err := func() (_ *node, err error) {
			// A caller-controlled output writer can unwind (panic or Goexit).
			// Keep the ordinary Windows handle lifecycle correct even then.
			defer func() { err = errors.Join(err, f.Close()) }()
			info, err := f.Stat()
			if err != nil || !sameFileStamp(pi.info, info) {
				return nil, errors.Join(err, ErrConflict)
			}
			var header [recordHeaderSize]byte
			if _, err = f.ReadAt(header[:], e.offset-recordHeaderSize); err != nil {
				return nil, err
			}
			if Kind(header[0]) != e.id.Kind || !bytes.Equal(header[1:33], e.id.Digest[:]) || header[33] != e.codec || binary.BigEndian.Uint64(header[34:42]) != e.raw || binary.BigEndian.Uint64(header[42:]) != e.stored {
				return nil, invalid("pack record changed during read")
			}
			n, err := inspectRecord(ctx, f, e, wire, payload, buffer, budget)
			if err != nil {
				return nil, err
			}
			final, err := f.Stat()
			if err != nil || !sameFileStamp(pi.info, final) {
				return nil, errors.Join(err, ErrConflict)
			}
			return n, nil
		}()
		if err != nil {
			return nil, true, err
		}
		if !found {
			result, found = n, true
			wire, payload = nil, nil
		}
	}
	return result, found, nil
}
