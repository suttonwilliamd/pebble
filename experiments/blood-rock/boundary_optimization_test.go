package rock

import (
	"math/rand"
	"testing"
)

func (f *FastCDC) boundaryReference(data []byte, primePow uint32) int {
	if len(data) <= f.WindowSize {
		return len(data)
	}
	hash := computeHash(data[:f.WindowSize], f.Prime)
	average := f.MinChunkSize + (f.MaxChunkSize-f.MinChunkSize)/2
	for i := f.WindowSize; i < len(data) && i < f.MaxChunkSize; i++ {
		hash = hash*f.Prime + uint32(data[i]) - primePow*uint32(data[i-f.WindowSize])
		if i < f.MinChunkSize {
			continue
		}
		if hash&f.Mask == f.Target {
			return i
		}
		if i >= average {
			for j := i; j-i < 64 && j < len(data) && j < f.MaxChunkSize; j++ {
				if data[j] == 0 && j+1 < len(data) && data[j+1] != 0 {
					return j + 1
				}
			}
		}
	}
	if len(data) < f.MaxChunkSize {
		return len(data)
	}
	return f.MaxChunkSize
}

func TestLookaheadOptimizationMatchesReference(t *testing.T) {
	rng := rand.New(rand.NewSource(20261228))
	for c := 0; c < 5000; c++ {
		min := 1 + rng.Intn(1024)
		max := min + rng.Intn(8192)
		window := 1 + rng.Intn(min)
		f := NewFastCDC(min, max, window)
		switch c % 5 {
		case 0:
			f.Mask, f.Target = 0, 0
		case 1:
			f.Mask, f.Target = 0, 1
		case 2:
			f.Mask, f.Target = 0xff, 0x2a
		}
		data := make([]byte, rng.Intn(max+2))
		rng.Read(data)
		if c%4 == 1 {
			for i := range data {
				if rng.Intn(4) != 0 {
					data[i] = 0
				}
			}
		}
		if c%4 == 2 {
			clear(data)
		}
		if c%4 == 3 {
			for i := range data {
				if i%32 < 24 {
					data[i] = 0
				}
			}
		}
		power := f.primePower()
		want, got := f.boundaryReference(data, power), f.boundary(data, power)
		if got != want {
			t.Fatalf("case %d len %d min/max/window %d/%d/%d: want %d got %d", c, len(data), min, max, window, want, got)
		}
	}
}
