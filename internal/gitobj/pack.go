package gitobj

import (
	"bufio"
	"bytes"
	"compress/zlib"
	"encoding/binary"
	"errors"
	"fmt"
	"io"
	"os"
	"sort"
)

const maxDeltaChain = 10000

// pack is one pack file and its version 2 index.
type pack struct {
	path    string // without extension
	names   []Hash
	offsets []uint64
	cache   map[uint64]cached // resolved objects by offset (delta bases)
}

type cached struct {
	kind string
	data []byte
}

func openPack(path string) (*pack, error) {
	idx, err := os.ReadFile(path + ".idx")
	if err != nil {
		return nil, err
	}
	if len(idx) < 8+256*4 || !bytes.Equal(idx[:4], []byte("\xfftOc")) || binary.BigEndian.Uint32(idx[4:8]) != 2 {
		return nil, errors.New("unsupported pack index (only version 2 is read)")
	}
	count := int(binary.BigEndian.Uint32(idx[8+255*4 : 8+256*4]))
	names := 8 + 256*4
	crcs := names + count*20
	small := crcs + count*4
	large := small + count*4
	if len(idx) < large+40 {
		return nil, errors.New("truncated pack index")
	}
	p := &pack{path: path, names: make([]Hash, count), offsets: make([]uint64, count), cache: map[uint64]cached{}}
	for i := 0; i < count; i++ {
		copy(p.names[i][:], idx[names+i*20:])
		o := binary.BigEndian.Uint32(idx[small+i*4:])
		if o&0x80000000 == 0 {
			p.offsets[i] = uint64(o)
			continue
		}
		at := large + int(o&0x7fffffff)*8
		if len(idx) < at+8 {
			return nil, errors.New("truncated pack index")
		}
		p.offsets[i] = binary.BigEndian.Uint64(idx[at:])
	}
	return p, nil
}

func (p *pack) find(h Hash) (uint64, bool) {
	i := sort.Search(len(p.names), func(i int) bool { return bytes.Compare(p.names[i][:], h[:]) >= 0 })
	if i < len(p.names) && p.names[i] == h {
		return p.offsets[i], true
	}
	return 0, false
}

var kinds = map[byte]string{1: "commit", 2: "tree", 3: "blob", 4: "tag"}

// object resolves the object at offset, applying any delta chain.
func (p *pack) object(r *Repo, offset uint64, depth int) (string, []byte, error) {
	if c, ok := p.cache[offset]; ok {
		return c.kind, c.data, nil
	}
	if depth > maxDeltaChain {
		return "", nil, errors.New("pack delta chain too long")
	}
	f, err := os.Open(p.path + ".pack")
	if err != nil {
		return "", nil, err
	}
	defer f.Close()
	if _, err = f.Seek(int64(offset), io.SeekStart); err != nil {
		return "", nil, err
	}
	in := bufio.NewReader(f)
	b, err := in.ReadByte()
	if err != nil {
		return "", nil, err
	}
	typ := (b >> 4) & 7
	size := uint64(b & 15)
	for shift := 4; b&0x80 != 0; shift += 7 {
		if b, err = in.ReadByte(); err != nil {
			return "", nil, err
		}
		size |= uint64(b&0x7f) << shift
	}
	if size > MaxObjectBytes {
		return "", nil, errors.New("pack object too large")
	}
	var kind string
	var data []byte
	switch typ {
	case 1, 2, 3, 4:
		kind = kinds[typ]
		if data, err = inflate(in, size); err != nil {
			return "", nil, err
		}
	case 6, 7:
		var baseKind string
		var base []byte
		if typ == 6 { // OFS_DELTA: base is earlier in this pack
			b, err := in.ReadByte()
			if err != nil {
				return "", nil, err
			}
			back := uint64(b & 0x7f)
			for b&0x80 != 0 {
				if b, err = in.ReadByte(); err != nil {
					return "", nil, err
				}
				back = (back+1)<<7 | uint64(b&0x7f)
			}
			if back == 0 || back > offset {
				return "", nil, errors.New("invalid pack delta offset")
			}
			baseKind, base, err = p.object(r, offset-back, depth+1)
			if err != nil {
				return "", nil, err
			}
		} else { // REF_DELTA: base named by hash, anywhere
			var h Hash
			if _, err = io.ReadFull(in, h[:]); err != nil {
				return "", nil, err
			}
			baseKind, base, err = r.read(h)
			if err != nil {
				return "", nil, err
			}
		}
		delta, err := inflate(in, size)
		if err != nil {
			return "", nil, err
		}
		if data, err = applyDelta(base, delta); err != nil {
			return "", nil, err
		}
		kind = baseKind
	default:
		return "", nil, fmt.Errorf("unsupported pack object type %d", typ)
	}
	if len(p.cache) > 256 {
		p.cache = map[uint64]cached{}
	}
	p.cache[offset] = cached{kind, data}
	return kind, data, nil
}

func inflate(r io.Reader, size uint64) ([]byte, error) {
	z, err := zlib.NewReader(r)
	if err != nil {
		return nil, err
	}
	defer z.Close()
	data := make([]byte, size)
	if _, err = io.ReadFull(z, data); err != nil {
		return nil, fmt.Errorf("pack object: %w", err)
	}
	return data, nil
}

func deltaSize(d []byte) (uint64, []byte, error) {
	var n uint64
	for shift := 0; ; shift += 7 {
		if len(d) == 0 || shift > 63 {
			return 0, nil, errors.New("malformed delta")
		}
		b := d[0]
		d = d[1:]
		n |= uint64(b&0x7f) << shift
		if b&0x80 == 0 {
			return n, d, nil
		}
	}
}

func applyDelta(base, delta []byte) ([]byte, error) {
	src, delta, err := deltaSize(delta)
	if err != nil {
		return nil, err
	}
	if src != uint64(len(base)) {
		return nil, errors.New("delta base size mismatch")
	}
	dst, delta, err := deltaSize(delta)
	if err != nil {
		return nil, err
	}
	if dst > MaxObjectBytes {
		return nil, errors.New("delta result too large")
	}
	out := make([]byte, 0, dst)
	for len(delta) > 0 {
		op := delta[0]
		delta = delta[1:]
		if op&0x80 != 0 { // copy from base
			var off, n uint64
			for i := 0; i < 4; i++ {
				if op&(1<<i) != 0 {
					if len(delta) == 0 {
						return nil, errors.New("malformed delta")
					}
					off |= uint64(delta[0]) << (8 * i)
					delta = delta[1:]
				}
			}
			for i := 0; i < 3; i++ {
				if op&(0x10<<i) != 0 {
					if len(delta) == 0 {
						return nil, errors.New("malformed delta")
					}
					n |= uint64(delta[0]) << (8 * i)
					delta = delta[1:]
				}
			}
			if n == 0 {
				n = 0x10000
			}
			if off+n > uint64(len(base)) {
				return nil, errors.New("delta copy outside base")
			}
			out = append(out, base[off:off+n]...)
		} else if op != 0 { // insert literal bytes
			if int(op) > len(delta) {
				return nil, errors.New("malformed delta")
			}
			out = append(out, delta[:op]...)
			delta = delta[op:]
		} else {
			return nil, errors.New("malformed delta (reserved opcode)")
		}
	}
	if uint64(len(out)) != dst {
		return nil, errors.New("delta result size mismatch")
	}
	return out, nil
}
