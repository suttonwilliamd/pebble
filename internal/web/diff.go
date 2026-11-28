package web

import "strings"

// Line-based Myers diff over ordinary text. Lines compare with their
// terminators, so a missing final newline or a CRLF/LF change is a real edit.

const (
	diffContext = 3
	// Bounds the O(D^2) trace: beyond this many edits the two sides are shown as
	// a whole-file replacement instead of pretending to have a minimal script.
	maxDiffEdits = 2000
)

type diffLine struct {
	Kind     byte // ' ', '-', '+'
	Old, New int  // 1-based line numbers; 0 when absent on that side
	Text     string
	NoEOL    bool
}

func (l diffLine) Sign() string { return string(l.Kind) }
func (l diffLine) Class() string {
	switch l.Kind {
	case '+':
		return "add"
	case '-':
		return "del"
	}
	return "ctx"
}

type diffHunk struct {
	OldStart, OldLines, NewStart, NewLines int
	Lines                                  []diffLine
}

func splitLines(b []byte) []string {
	if len(b) == 0 {
		return nil
	}
	lines := strings.SplitAfter(string(b), "\n")
	if lines[len(lines)-1] == "" {
		lines = lines[:len(lines)-1]
	}
	return lines
}

// editScript returns the full line-by-line script and whether it is a real
// shortest edit script (false: replacement fallback after the edit bound).
func editScript(a, b []string) ([]diffLine, bool) {
	prefix := 0
	for prefix < len(a) && prefix < len(b) && a[prefix] == b[prefix] {
		prefix++
	}
	suffix := 0
	for suffix < len(a)-prefix && suffix < len(b)-prefix && a[len(a)-1-suffix] == b[len(b)-1-suffix] {
		suffix++
	}
	ma, mb := a[prefix:len(a)-suffix], b[prefix:len(b)-suffix]
	out := make([]diffLine, 0, len(a)+len(mb))
	line := func(kind byte, old, next int, text string) {
		l := diffLine{Kind: kind, Text: strings.TrimSuffix(text, "\n"), NoEOL: !strings.HasSuffix(text, "\n")}
		if kind != '+' {
			l.Old = old + 1
		}
		if kind != '-' {
			l.New = next + 1
		}
		out = append(out, l)
	}
	for i := 0; i < prefix; i++ {
		line(' ', i, i, a[i])
	}
	middle, minimal := myers(ma, mb)
	x, y := prefix, prefix
	for _, kind := range middle {
		switch kind {
		case ' ':
			line(' ', x, y, a[x])
			x, y = x+1, y+1
		case '-':
			line('-', x, y, a[x])
			x++
		case '+':
			line('+', x, y, b[y])
			y++
		}
	}
	for i := 0; i < suffix; i++ {
		line(' ', x+i, y+i, a[x+i])
	}
	return out, minimal
}

func myers(a, b []string) ([]byte, bool) {
	n, m := len(a), len(b)
	if n == 0 || m == 0 {
		return append(repeat('-', n), repeat('+', m)...), true
	}
	limit := n + m
	if limit > maxDiffEdits {
		limit = maxDiffEdits
	}
	// trace[d] holds the furthest x per diagonal k=-d..d (index k+d) before step d.
	trace := make([][]int32, 0, 64)
	v := make([]int32, 2*limit+3)
	offset := limit + 1
	found := -1
search:
	for d := 0; d <= limit; d++ {
		saved := make([]int32, 2*d+1)
		copy(saved, v[offset-d:offset+d+1])
		trace = append(trace, saved)
		for k := -d; k <= d; k += 2 {
			var x int
			if k == -d || k != d && v[offset+k-1] < v[offset+k+1] {
				x = int(v[offset+k+1])
			} else {
				x = int(v[offset+k-1]) + 1
			}
			y := x - k
			for x < n && y < m && a[x] == b[y] {
				x, y = x+1, y+1
			}
			v[offset+k] = int32(x)
			if x >= n && y >= m {
				found = d
				break search
			}
		}
	}
	if found < 0 {
		return append(repeat('-', n), repeat('+', m)...), false
	}
	ops := make([]byte, 0, n+m)
	x, y := n, m
	for d := found; d > 0; d-- {
		saved := trace[d] // state after step d-1, diagonals -(d)..d clipped to d-1 use
		at := func(k int) int {
			i := k + d
			if i < 0 || i >= len(saved) {
				return -1
			}
			return int(saved[i])
		}
		k := x - y
		var prevK int
		if k == -d || k != d && at(k-1) < at(k+1) {
			prevK = k + 1
		} else {
			prevK = k - 1
		}
		prevX := at(prevK)
		prevY := prevX - prevK
		for x > prevX && y > prevY {
			ops = append(ops, ' ')
			x, y = x-1, y-1
		}
		if x == prevX {
			ops = append(ops, '+')
		} else {
			ops = append(ops, '-')
		}
		x, y = prevX, prevY
	}
	for x > 0 && y > 0 {
		ops = append(ops, ' ')
		x, y = x-1, y-1
	}
	for i, j := 0, len(ops)-1; i < j; i, j = i+1, j-1 {
		ops[i], ops[j] = ops[j], ops[i]
	}
	return ops, true
}

func repeat(kind byte, n int) []byte {
	out := make([]byte, n)
	for i := range out {
		out[i] = kind
	}
	return out
}

// hunks groups a script into unified hunks with diffContext lines around edits.
func hunks(script []diffLine) []diffHunk {
	var out []diffHunk
	for i := 0; i < len(script); {
		if script[i].Kind == ' ' {
			i++
			continue
		}
		start := i - diffContext
		if start < 0 {
			start = 0
		}
		end, quiet := i, 0
		for j := i; j < len(script) && quiet <= 2*diffContext; j++ {
			if script[j].Kind == ' ' {
				quiet++
			} else {
				quiet, end = 0, j
			}
		}
		stop := end + 1 + diffContext
		if stop > len(script) {
			stop = len(script)
		}
		h := diffHunk{Lines: script[start:stop]}
		for _, l := range h.Lines {
			if l.Kind != '+' {
				h.OldLines++
				if h.OldStart == 0 {
					h.OldStart = l.Old
				}
			}
			if l.Kind != '-' {
				h.NewLines++
				if h.NewStart == 0 {
					h.NewStart = l.New
				}
			}
		}
		out = append(out, h)
		i = stop
	}
	return out
}
