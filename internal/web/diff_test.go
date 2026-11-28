package web

import (
	"fmt"
	"math/rand"
	"net"
	"strings"
	"testing"
)

func netAddr(s string) (net.Addr, error) { return net.ResolveTCPAddr("tcp", s) }

func render(hs []diffHunk) string {
	var b strings.Builder
	for _, h := range hs {
		fmt.Fprintf(&b, "@@ -%d,%d +%d,%d @@\n", h.OldStart, h.OldLines, h.NewStart, h.NewLines)
		for _, l := range h.Lines {
			b.WriteString(l.Sign() + l.Text)
			if l.NoEOL {
				b.WriteString("\\")
			}
			b.WriteString("\n")
		}
	}
	return b.String()
}

func TestUnifiedHunks(t *testing.T) {
	numbered := func(n int) string {
		var b strings.Builder
		for i := 1; i <= n; i++ {
			fmt.Fprintf(&b, "l%d\n", i)
		}
		return b.String()
	}
	cases := []struct{ name, old, new, want string }{
		{"identical", "a\nb\n", "a\nb\n", ""},
		{"added to empty", "", "a\nb\n", "@@ -0,0 +1,2 @@\n+a\n+b\n"},
		{"emptied", "a\n", "", "@@ -1,1 +0,0 @@\n-a\n"},
		{"change with context", numbered(9), strings.Replace(numbered(9), "l5\n", "five\n", 1), "@@ -2,7 +2,7 @@\n l2\n l3\n l4\n-l5\n+five\n l6\n l7\n l8\n"},
		{"two distant hunks", numbered(20), strings.Replace(strings.Replace(numbered(20), "l2\n", "", 1), "l19\n", "l19\nextra\n", 1),
			"@@ -1,5 +1,4 @@\n l1\n-l2\n l3\n l4\n l5\n@@ -17,4 +16,5 @@\n l17\n l18\n l19\n+extra\n l20\n"},
		{"final newline removed", "a\nb\n", "a\nb", "@@ -1,2 +1,2 @@\n a\n-b\n+b\\\n"},
		{"line ending change is visible", "a\r\n", "a\n", "@@ -1,1 +1,1 @@\n-a\r\n+a\n"},
	}
	for _, c := range cases {
		script, minimal := editScript(splitLines([]byte(c.old)), splitLines([]byte(c.new)))
		if got := render(hunks(script)); got != c.want || !minimal {
			t.Errorf("%s (minimal=%v):\n%q\nwant\n%q", c.name, minimal, got, c.want)
		}
	}
}

// Whatever the script, its old side must be exactly a and its new side b.
func TestEditScriptReconstructsBothSides(t *testing.T) {
	rng := rand.New(rand.NewSource(14))
	side := func(script []diffLine, skip byte) []string {
		var out []string
		for _, l := range script {
			if l.Kind != skip {
				text := l.Text
				if !l.NoEOL {
					text += "\n"
				}
				out = append(out, text)
			}
		}
		return out
	}
	check := func(a, b []string, wantMinimal bool) {
		t.Helper()
		script, minimal := editScript(a, b)
		if minimal != wantMinimal || strings.Join(side(script, '+'), "") != strings.Join(a, "") || strings.Join(side(script, '-'), "") != strings.Join(b, "") {
			t.Fatalf("script does not reproduce inputs (minimal=%v want %v) for %d/%d lines", minimal, wantMinimal, len(a), len(b))
		}
		old, next := 0, 0
		for _, l := range script {
			if l.Kind != '+' {
				if old++; l.Old != old {
					t.Fatalf("old line number %d want %d", l.Old, old)
				}
			}
			if l.Kind != '-' {
				if next++; l.New != next {
					t.Fatalf("new line number %d want %d", l.New, next)
				}
			}
		}
	}
	for round := 0; round < 300; round++ {
		make := func() []string {
			lines := make([]string, rng.Intn(40))
			for i := range lines {
				lines[i] = fmt.Sprintf("%d\n", rng.Intn(6))
			}
			return lines
		}
		check(make(), make(), true)
	}
	// Beyond the edit bound the result is an honest whole-file replacement.
	var a, b []string
	for i := 0; i < maxDiffEdits; i++ {
		a, b = append(a, fmt.Sprintf("a%d\n", i)), append(b, fmt.Sprintf("b%d\n", i))
	}
	check(a, b, false)
}
