package storev2

import (
	"bytes"
	"context"
	"errors"
	pe "github.com/suttonwilliamd/pebble/internal/errors"
	"io"
	"os"
	"path/filepath"
	"runtime"
	"strings"
	"testing"
)

type packedSessionWriter struct {
	w       io.Writer
	change  func()
	changed bool
}

func (w *packedSessionWriter) Write(b []byte) (int, error) {
	if !w.changed {
		w.changed = true
		w.change()
	}
	return w.w.Write(b)
}

func TestPackedReadSessionForestAndCopy(t *testing.T) {
	ctx := context.Background()
	s := newStore(t)
	byName, _ := corpus(t)
	putGoldens(t, s, byName, "commit-merge", "manifest-new")
	tip := goldenID(t, byName["commit-merge"])
	manifest := goldenID(t, byName["manifest-new"])
	if err := s.UpdateRef(ctx, "heads/main", nil, tip); err != nil {
		t.Fatal(err)
	}
	_, ids := packAll(t, s)
	var want bytes.Buffer
	if err := s.CopyFile(ctx, manifest, &want); err != nil {
		t.Fatal(err)
	}
	removeFixtureLoose(t, s, ids)
	if err := s.Verify(ctx, tip); err != nil {
		t.Fatal(err)
	}
	if err := s.VerifyInventory(ctx, ids); err != nil {
		t.Fatal(err)
	}
	if _, err := s.VerifyRefs(ctx); err != nil {
		t.Fatal(err)
	}
	var got bytes.Buffer
	if err := s.CopyFile(ctx, manifest, &got); err != nil || !bytes.Equal(want.Bytes(), got.Bytes()) {
		t.Fatalf("copy mismatch %v", err)
	}
	// Unreachable semantic-only damage remains checked by the forest.
	badPayload := append([]byte(nil), goldenBytes(t, byName["manifest-new"])[HeaderSize:]...)
	badPayload[8] ^= 1
	bad := putManifestObject(t, s, Manifest, badPayload)
	if _, err := s.Pack(ctx, []ID{bad}); err != nil {
		t.Fatal(err)
	}
	if err := os.Remove(s.objectPath(bad)); err != nil {
		t.Fatal(err)
	}
	ids, err := s.Inventory(ctx)
	if err != nil {
		t.Fatal(err)
	}
	if err = s.VerifyInventory(ctx, ids); err == nil {
		t.Fatal("packed forest skipped unreachable bad manifest")
	}
}

func TestPackedReadSessionMutationsFailClosed(t *testing.T) {
	for _, mutation := range []string{"unrelated-pack-same-mtime", "matching-header-same-mtime", "duplicate-loose-corruption", "orphan-index", "index-change", "catalog-change", "pack-replaced", "new-pack", "marker-change", "directory-replaced", "pack-replaced-after-close", "new-pack-after-close"} {
		t.Run(mutation, func(t *testing.T) {
			ctx := context.Background()
			s := newStore(t)
			byName, _ := corpus(t)
			putGoldens(t, s, byName, "manifest-new")
			manifest := goldenID(t, byName["manifest-new"])
			buf := make([]byte, 32<<10)
			root, err := s.load(ctx, manifest, nil, nil, buf, nil)
			if err != nil {
				t.Fatal(err)
			}
			page, err := s.load(ctx, root.edges[len(root.edges)-1].id, nil, nil, buf, nil)
			if err != nil {
				t.Fatal(err)
			}
			chunk := page.edges[len(page.edges)-1].id
			name, ids := packAll(t, s)
			// An unrelated physical pack is also part of the proof.
			extra := putManifestObject(t, s, Chunk, []byte("not in the requested file"))
			other, err := s.Pack(ctx, []ID{extra})
			if err != nil {
				t.Fatal(err)
			}
			var want bytes.Buffer
			if err = s.CopyFile(ctx, manifest, &want); err != nil {
				t.Fatal(err)
			}
			removeFixtureLoose(t, s, ids)
			mutateFile := func(path string, offset int, sameTime bool) {
				info, err := os.Stat(path)
				if err != nil {
					t.Fatal(err)
				}
				b, err := os.ReadFile(path)
				if err != nil {
					t.Fatal(err)
				}
				if offset < 0 {
					offset = len(b) + offset
				}
				b[offset] ^= 1
				if err = os.WriteFile(path, b, 0600); err != nil {
					t.Fatal(err)
				}
				if sameTime {
					if err = os.Chtimes(path, info.ModTime(), info.ModTime()); err != nil {
						t.Fatal(err)
					}
				}
			}
			var output bytes.Buffer
			change := func() {
				switch strings.TrimSuffix(mutation, "-after-close") {
				case "unrelated-pack-same-mtime":
					mutateFile(s.packPath(other, ".pack"), -33, true)
				case "matching-header-same-mtime":
					mutateFile(s.packPath(name, ".pack"), 12, true)
				case "duplicate-loose-corruption": // Add a conflicting loose chunk that is still to be loaded.
					if err = os.WriteFile(s.objectPath(chunk), []byte("wrong"), 0600); err != nil {
						t.Fatal(err)
					}
				case "orphan-index":
					if err = os.WriteFile(s.packPath("aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", ".idx"), []byte("orphan"), 0600); err != nil {
						t.Fatal(err)
					}
				case "index-change":
					mutateFile(s.packPath(name, ".idx"), -1, true)
				case "catalog-change":
					mutateFile(s.packPath("catalog", ""), -1, true)
				case "pack-replaced":
					path := s.packPath(name, ".pack")
					b, e := os.ReadFile(path)
					if e != nil {
						t.Fatal(e)
					}
					if e = os.Rename(path, path+".saved"); e != nil {
						t.Fatal(e)
					}
					if e = os.WriteFile(path, b, 0600); e != nil {
						t.Fatal(e)
					}
					if e = os.Remove(path + ".saved"); e != nil {
						t.Fatal(e)
					}
				case "new-pack":
					fresh := putManifestObject(t, s, Chunk, []byte("new immutable pack during copy"))
					if _, err = s.Pack(ctx, []ID{fresh}); err != nil {
						t.Fatal(err)
					}
				case "marker-change":
					if err = os.WriteFile(filepath.Join(s.meta, "format"), []byte("invalid marker"), 0600); err != nil {
						t.Fatal(err)
					}
				case "directory-replaced":
					path := filepath.Join(s.meta, "refs")
					if err = os.Rename(path, path+".saved"); err != nil {
						t.Fatal(err)
					}
					if err = os.Mkdir(path, 0700); err != nil {
						t.Fatal(err)
					}
				}
			}
			writer := &packedSessionWriter{w: &output, change: change}
			if strings.HasSuffix(mutation, "-after-close") || runtime.GOOS == "windows" && (mutation == "pack-replaced" || mutation == "new-pack") {
				// Windows ordinary file handles deny concurrent rename/delete.
				// Perform the real namespace mutation after the inner copy has
				// closed every record handle, but while the outer read proof is
				// still live and before its final full scan. This deliberately
				// exercises the same fail-closed validation without asking the
				// OS for an impossible mid-open rename or skipping the mutation.
				err = s.withPackedReadSession(ctx, buf, func(readCtx context.Context) error {
					if err := s.CopyFile(readCtx, manifest, &output); err != nil {
						return err
					}
					if !bytes.Equal(want.Bytes(), output.Bytes()) {
						t.Fatal("copy changed before namespace mutation")
					}
					writer.changed = true
					change()
					return nil
				})
			} else {
				err = s.CopyFile(ctx, manifest, writer)
			}
			if !writer.changed {
				t.Fatal("mutation was never exercised", err)
			}
			if err == nil {
				// A loose object added after its last read is not a pack mutation; the
				// old API never claimed an immutable loose namespace snapshot. Test the
				// duplicate through a fresh read below instead of asserting stronger.
				if mutation != "duplicate-loose-corruption" {
					t.Fatal("mutation escaped final proof", mutation)
				}
				if err = s.CopyFile(ctx, manifest, io.Discard); !errors.Is(err, pe.ErrCodeObjectCorrupted) {
					t.Fatal("corrupt loose duplicate hidden", err)
				}
			}
		})
	}
}

// Physical checksum and a matching derived index are not sufficient proof
// of the typed record. A valid loose copy cannot hide a bad packed duplicate.
func TestPackedReadSessionStrictTypedDuplicateParity(t *testing.T) {
	ctx := context.Background()
	for _, variant := range []string{"typed-kind", "misaddressed"} {
		t.Run(variant, func(t *testing.T) {
			s := newStore(t)
			byName, _ := corpus(t)
			putGoldens(t, s, byName, "manifest-new", "chunk-a")
			id := goldenID(t, byName["chunk-a"])
			raw := append([]byte(nil), goldenBytes(t, byName["chunk-a"])...)
			if variant == "typed-kind" {
				raw[4] = byte(Tree)
			} else {
				raw[len(raw)-1] ^= 1
			}
			head := make([]byte, 12)
			copy(head, packMagic)
			head[11] = 1
			name := publishMalformedPack(t, s, append(head, recordBytes(id, 0, uint64(len(raw)), raw)...))
			proof, err := s.scanPack(ctx, name, false, make([]byte, 32<<10))
			if err != nil {
				t.Fatal("physical scan rejected test fixture", err)
			}
			if err = os.WriteFile(s.packPath(name, ".idx"), indexBytes(proof), 0600); err != nil {
				t.Fatal(err)
			}
			strict := s.graph(ctx, make([]byte, 32<<10)).verifyGraph(id)
			accelerated := s.Verify(ctx, id)
			if !errors.Is(strict, pe.ErrCodeObjectCorrupted) || !errors.Is(accelerated, pe.ErrCodeObjectCorrupted) {
				t.Fatalf("strict/session mismatch: %v vs %v", strict, accelerated)
			}
		})
	}
}

// The explicit fsck ref boundary must accept exactly the same graph and
// reject the same damage as ordinary strict GetRef/ListRefs. Both callers
// independently check the target, with no persistent proof across calls.
func TestFSCKReadRefStrictParity(t *testing.T) {
	ctx := context.Background()
	s := newStore(t)
	byName, _ := corpus(t)
	putGoldens(t, s, byName, "commit-merge")
	tip := goldenID(t, byName["commit-merge"])
	if err := s.UpdateRef(ctx, "heads/main", nil, tip); err != nil {
		t.Fatal(err)
	}
	name, ids := packAll(t, s)
	removeFixtureLoose(t, s, ids)
	old, err := s.GetRef(ctx, "heads/main")
	if err != nil || old != tip {
		t.Fatal(old, err)
	}
	fast, err := s.VerifyReadRef(ctx, "heads/main")
	if err != nil || fast != tip {
		t.Fatal(fast, err)
	}
	strict, err := s.ListRefs(ctx)
	if err != nil || strict["heads/main"] != tip {
		t.Fatal(strict, err)
	}
	if _, err = s.VerifyRefs(ctx); err != nil {
		t.Fatal(err)
	}
	path := s.packPath(name, ".pack")
	info, err := os.Stat(path)
	if err != nil {
		t.Fatal(err)
	}
	b, err := os.ReadFile(path)
	if err != nil {
		t.Fatal(err)
	}
	b[len(b)-33] ^= 1
	if err = os.WriteFile(path, b, 0600); err != nil {
		t.Fatal(err)
	}
	if err = os.Chtimes(path, info.ModTime(), info.ModTime()); err != nil {
		t.Fatal(err)
	}
	for _, read := range []func() error{func() error { _, e := s.GetRef(ctx, "heads/main"); return e }, func() error { _, e := s.VerifyReadRef(ctx, "heads/main"); return e }, func() error { _, e := s.ListRefs(ctx); return e }, func() error { _, e := s.VerifyRefs(ctx); return e }} {
		if err = read(); err == nil {
			t.Fatal("fresh ref graph accepted same-mtime damaged pack")
		}
	}
}

// A destination may panic while a packed record is being delivered. The
// descriptor must close even though CopyFile never returns normally. On
// Windows an escaped descriptor prevents renaming and TempDir cleanup.
type packedPanicWriter struct{ token *int }

func (w packedPanicWriter) Write([]byte) (int, error) { panic(w.token) }
func TestPackedReadSessionClosesRecordOnWriterPanic(t *testing.T) {
	ctx := context.Background()
	s := newStore(t)
	byName, _ := corpus(t)
	putGoldens(t, s, byName, "manifest-new")
	manifest := goldenID(t, byName["manifest-new"])
	name, ids := packAll(t, s)
	removeFixtureLoose(t, s, ids)
	token := new(int)
	func() {
		defer func() {
			if got := recover(); got != token {
				t.Fatalf("expected exact writer panic, got %v", got)
			}
		}()
		_ = s.CopyFile(ctx, manifest, packedPanicWriter{token})
	}()
	path := s.packPath(name, ".pack")
	if err := os.Rename(path, path+".saved"); err != nil {
		t.Fatal("record file remains held after panic", err)
	}
	if err := os.Rename(path+".saved", path); err != nil {
		t.Fatal(err)
	}
	if err := s.CopyFile(ctx, manifest, io.Discard); err != nil {
		t.Fatal(err)
	}
}
