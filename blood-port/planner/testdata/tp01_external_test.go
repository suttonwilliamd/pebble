package storev2

import (
	"bytes"
	"context"
	"crypto/sha256"
	"fmt"
	"io"
	"math/rand"
	"os"
	"os/exec"
	"path/filepath"
	"sort"
	"strconv"
	"strings"
	"testing"

	"github.com/suttonwilliamd/pebble/internal/rock"
)

func TestTP01NativeIndependent(t *testing.T) {
	ctx := context.Background()
	bin := os.Getenv("TP01_BIN")
	if bin == "" {
		t.Fatal("TP01_BIN required")
	}
	root := t.TempDir()
	must := func(e error) {
		t.Helper()
		if e != nil {
			t.Fatal(e)
		}
	}
	makeStore := func(n string) *Store {
		p := filepath.Join(root, n)
		must(os.Mkdir(p, 0700))
		s, e := Init(ctx, p)
		must(e)
		return s
	}
	source, cache, complete, empty := makeStore("source"), makeStore("cache"), makeStore("complete"), makeStore("empty")
	random := rand.New(rand.NewSource(88173))
	base := make([]byte, 65536)
	_, e := random.Read(base)
	must(e)
	other := make([]byte, 32768)
	_, e = random.Read(other)
	must(e)
	repeated := bytes.Repeat(bytes.Repeat([]byte{1, 45, 3, 97}, 2048), 8)
	insertion := []byte("insertion shift test bytes\x00\xff")
	shifted := append(append(append([]byte{}, base[:7231]...), insertion...), base[7231:]...)
	sparse := append([]byte{}, base...)
	sparse[25001] ^= 0xff
	sparse[55317] ^= 0x77
	files1 := map[string][]byte{"assets/scene.bin": base, "assets/repeat.bin": repeated, "assets/other.bin": other, "src/test.txt": []byte("first version")}
	files2 := map[string][]byte{"assets/scene.bin": shifted, "assets/repeat.bin": repeated, "assets/alias.bin": repeated, "assets/other.bin": sparse, "src/test.txt": []byte("second version"), "empty.dat": {}}
	policy := rock.DefaultFastCDC()
	commit := func(s *Store, files map[string][]byte, parent []ID, n int64) ID {
		var names []string
		for k := range files {
			names = append(names, k)
		}
		sort.Strings(names)
		var entries []TreeEntry
		for _, name := range names {
			data := files[name]
			id, e := s.IngestFile(ctx, bytes.NewReader(data), policy)
			must(e)
			var reconstructed bytes.Buffer
			must(s.CopyFile(ctx, id, &reconstructed))
			if !bytes.Equal(reconstructed.Bytes(), data) {
				t.Fatal("old Go reconstructed bytes mismatch", name)
			}
			size, raw, e := s.FileInfo(ctx, id)
			must(e)
			if size != uint64(len(data)) || raw != sha256.Sum256(data) {
				t.Fatal("old Go raw size/checksum mismatch", name)
			}
			// Independent FastCDC boundaries; every canonical chunk envelope hashed by Go.
			chunks, e := policy.Chunk(data)
			must(e)
			gr := s.graph(ctx, make([]byte, 32768))
			must(gr.verify(id))
			var got []ID
			for _, pg := range gr.nodes[id].edges {
				for _, c := range gr.nodes[pg.id].edges {
					got = append(got, c.id)
				}
			}
			if len(got) != len(chunks) {
				t.Fatal("chunk count mismatch")
			}
			for i, chunk := range chunks {
				canon, e := NewID(Chunk, chunk.Content)
				must(e)
				if got[i] != canon {
					t.Fatal("canonical chunk error")
				}
			}
			entries = append(entries, TreeEntry{Path: name, Manifest: id})
		}
		tree, e := s.CreateTree(ctx, entries)
		must(e)
		id, e := s.CreateCommit(ctx, CommitData{Tree: tree, Parents: parent, Author: "Fixture", Email: "fixture@example.invalid", Seconds: n, Offset: "+0000", Message: "fixture"})
		must(e)
		return id
	}
	first := commit(source, files1, nil, 1)
	if c := commit(cache, files1, nil, 1); c != first {
		t.Fatal("old cache identity")
	}
	if c := commit(complete, files1, nil, 1); c != first {
		t.Fatal("complete first")
	}
	target := commit(source, files2, []ID{first}, 2)
	if c := commit(complete, files2, []ID{first}, 2); c != target {
		t.Fatal("complete target")
	}
	graph := source.graph(ctx, make([]byte, 32768))
	must(graph.verify(target))
	c, e := source.ReadCommit(ctx, target)
	must(e)
	tree, e := source.ReadTree(ctx, c.Tree)
	must(e)
	paths := map[string]ID{}
	for _, te := range tree {
		paths[te.Path] = te.Manifest
	}
	inventory := func(s *Store) map[ID]bool {
		ids, e := s.Inventory(ctx)
		must(e)
		out := map[ID]bool{}
		for _, id := range ids {
			out[id] = true
		}
		return out
	}
	invOld, invComplete := inventory(cache), inventory(complete)
	snapshot := func(dir string) [32]byte {
		h := sha256.New()
		must(filepath.Walk(dir, func(path string, fi os.FileInfo, e error) error {
			if e != nil {
				return e
			}
			rel, e := filepath.Rel(dir, path)
			if e != nil {
				return e
			}
			fmt.Fprintf(h, "%s\x00%d\x00", rel, fi.Mode())
			if !fi.IsDir() {
				f, e := os.Open(path)
				if e != nil {
					return e
				}
				_, e = io.Copy(h, f)
				f.Close()
				return e
			}
			return nil
		}))
		var r [32]byte
		copy(r[:], h.Sum(nil))
		return r
	}
	roots := []string{source.root, cache.root, complete.root, empty.root}
	start := map[string][32]byte{}
	for _, d := range roots {
		start[d] = snapshot(d)
	}
	execute := func(from, to string, id ID, selection []string) (string, error) {
		args := append([]string{from, to, id.String()}, selection...)
		cmd := exec.Command(bin, args...)
		var stdout, stderr bytes.Buffer
		cmd.Stdout = &stdout
		cmd.Stderr = &stderr
		err := cmd.Run()
		if err != nil {
			t.Logf("rejected: %s", strings.TrimSpace(stderr.String()))
		}
		return stdout.String(), err
	}
	// Old Go graph is the independent oracle. All metadata across commit ancestry;
	// selected-file chunks only. Verify exact unique object identities and byte counts.
	check := func(s *Store, inventory map[ID]bool, selection []string) {
		t.Helper()
		out, e := execute(source.root, s.root, target, selection)
		if e != nil {
			t.Fatal(e)
		}
		reverse := append([]string{}, selection...)
		for i, j := 0, len(reverse)-1; i < j; i, j = i+1, j-1 {
			reverse[i], reverse[j] = reverse[j], reverse[i]
		}
		again, e := execute(source.root, s.root, target, reverse)
		if e != nil || again != out {
			t.Fatal("plan not deterministic")
		}
		want := map[ID]*node{}
		for id, n := range graph.nodes {
			if id.Kind != Chunk {
				want[id] = n
			}
		}
		fileReady := map[string]bool{}
		for _, p := range selection {
			mid := paths[p]
			n := graph.nodes[mid]
			ready := inventory[mid]
			for _, pg := range n.edges {
				if !inventory[pg.id] {
					ready = false
				}
				for _, ch := range graph.nodes[pg.id].edges {
					want[ch.id] = graph.nodes[ch.id]
					if !inventory[ch.id] {
						ready = false
					}
				}
			}
			fileReady[p] = ready
		}
		var mc, mb, mmc, mmb, cc, cb, cmc, cmb, cp, cmp uint64
		metaReady, contentReady := true, true
		for _, ready := range fileReady {
			contentReady = contentReady && ready
		}
		for id, n := range want {
			wire := n.size + HeaderSize
			if id.Kind == Chunk {
				cc++
				cb += wire
				cp += n.size
				if !inventory[id] {
					cmc++
					cmb += wire
					cmp += n.size
				}
			} else {
				mc++
				mb += wire
				if !inventory[id] {
					mmc++
					mmb += wire
					metaReady = false
				}
			}
		}
		expectHeaders := []string{
			"TP01\t1\t" + target.String(),
			fmt.Sprintf("metadata\t%d\t%d\t%d\t%d\t%t", mc, mb, mmc, mmb, metaReady),
			fmt.Sprintf("chunks\t%d\t%d\t%d\t%d\t%d\t%d", cc, cb, cmc, cmb, cp, cmp),
			fmt.Sprintf("selected-content-ready\t%t", contentReady),
			fmt.Sprintf("offline-ready\t%t", metaReady && contentReady),
			fmt.Sprintf("excluded-unique-chunks\t%d", len(graph.nodes)-len(want)),
			fmt.Sprintf("source-graph-objects\t%d", len(graph.nodes)),
		}
		lines := strings.Split(strings.TrimSuffix(out, "\n"), "\n")
		if !bytes.Equal([]byte(strings.Join(lines[:7], "\n")), []byte(strings.Join(expectHeaders, "\n"))) {
			t.Fatalf("header mismatch\n%s\nwant\n%s", out, strings.Join(expectHeaders, "\n"))
		}
		seen := map[ID]bool{}
		excluded := map[ID]bool{}
		seenPath := map[string]bool{}
		last := ""
		for _, line := range lines[7:] {
			f := strings.Split(line, "\t")
			switch f[0] {
			case "path":
				if seenPath[f[1]] || paths[f[1]].String() != f[2] || strconv.FormatBool(fileReady[f[1]]) != f[3] {
					t.Fatal("path result", line)
				}
				seenPath[f[1]] = true
			case "excluded":
				id, e := ParseID(f[1])
				must(e)
				if excluded[id] || want[id] != nil || graph.nodes[id] == nil || id.Kind != Chunk || f[2] != strconv.FormatUint(graph.nodes[id].size+HeaderSize, 10) {
					t.Fatal("bad exclusion", line)
				}
				excluded[id] = true
			case "object":
				id, e := ParseID(f[1])
				must(e)
				n := want[id]
				hit := "missing"
				if inventory[id] {
					hit = "cached"
				}
				if seen[id] || n == nil || f[1] <= last || f[2] != strconv.FormatUint(n.size+HeaderSize, 10) || f[3] != hit {
					t.Fatal("object mismatch", line)
				}
				seen[id] = true
				last = f[1]
			default:
				t.Fatal("unknown line", line)
			}
		}
		if len(seen) != len(want) || len(seenPath) != len(selection) || len(excluded) != len(graph.nodes)-len(want) {
			t.Fatal("missing rows")
		}
		t.Logf("verified %d paths %d metadata/%d selected chunks, missing %d metadata/%d chunks, missing canonical bytes %d", len(selection), mc, cc, mmc, cmc, mmb+cmb)
	}
	check(cache, invOld, []string{"assets/scene.bin", "assets/repeat.bin", "assets/alias.bin"})
	check(cache, invOld, []string{"assets/other.bin"})
	check(cache, invOld, []string{"empty.dat"})
	all := []string{"assets/scene.bin", "assets/repeat.bin", "assets/alias.bin", "assets/other.bin", "src/test.txt", "empty.dat"}
	check(complete, invComplete, all)
	check(empty, inventory(empty), all)
	for i := 0; i < 6; i++ {
		var subset []string
		for _, p := range all {
			if random.Intn(2) == 0 {
				subset = append(subset, p)
			}
		}
		if len(subset) == 0 {
			subset = all[:1]
		}
		check(cache, invOld, subset)
	}
	reject := func(from, to string, id ID, p []string) {
		t.Helper()
		out, e := execute(from, to, id, p)
		if e == nil || out != "" {
			t.Fatalf("invalid case accepted or partial output: %v\n%s", p, out)
		}
	}
	for _, p := range []string{"../assets/scene.bin", "/assets/scene.bin", "assets//scene.bin", "assets\\scene.bin", ".pebble/x", "missing.bin", "assets/./scene.bin", "assets:scene.bin"} {
		reject(source.root, cache.root, target, []string{p})
	}
	reject(source.root, cache.root, target, []string{"assets/scene.bin", "assets/scene.bin"})
	reject(source.root, cache.root, c.Tree, []string{"assets/scene.bin"})
	reject(source.root, filepath.Join(root, "does-not-exist"), target, []string{"assets/scene.bin"})
	for _, d := range roots {
		if snapshot(d) != start[d] {
			t.Fatal("planner modified store", d)
		}
	}
	// Inject corruption only after read-only invariance checks. Source missing
	// even if unselected must fail; cached corrupt matching object must fail.
	var cachedID, absentID ID
	for _, te := range tree {
		for _, pg := range graph.nodes[te.Manifest].edges {
			for _, ch := range graph.nodes[pg.id].edges {
				if invOld[ch.id] {
					cachedID = ch.id
				} else {
					absentID = ch.id
				}
			}
		}
	}
	if cachedID.Kind != Chunk || absentID.Kind != Chunk {
		t.Fatal("fixture failed to produce cached and missing selected chunks")
	}
	cpPath := cache.objectPath(cachedID)
	orig, e := os.ReadFile(cpPath)
	must(e)
	damaged := append([]byte{}, orig...)
	damaged[len(damaged)-1] ^= 1
	must(os.WriteFile(cpPath, damaged, 0600))
	reject(source.root, cache.root, target, all)
	must(os.WriteFile(cpPath, orig, 0600))
	sourcePath := source.objectPath(absentID)
	orig, e = os.ReadFile(sourcePath)
	must(e)
	must(os.Remove(sourcePath))
	reject(source.root, cache.root, target, []string{"empty.dat"})
	must(os.WriteFile(sourcePath, orig, 0600))
	damagedSource := append([]byte{}, orig...)
	damagedSource[len(damagedSource)-1] ^= 1
	must(os.WriteFile(sourcePath, damagedSource, 0600))
	reject(source.root, cache.root, target, []string{"empty.dat"})
	must(os.WriteFile(sourcePath, orig, 0600))
	// Verify after injected fixture restoration.
	must(source.Verify(ctx, target))
	must(cache.Verify(ctx, first))
	_, e = cache.Pack(ctx, []ID{cachedID})
	must(e)
	must(os.Remove(cpPath))
	packedStart := snapshot(cache.root)
	check(cache, invOld, all)
	if snapshot(cache.root) != packedStart {
		t.Fatal("planner mutated packed cache")
	}
	must(cache.Verify(ctx, first))
	t.Log("packed-only verified; source/cache file paths/content/modes unchanged by planner")
}
