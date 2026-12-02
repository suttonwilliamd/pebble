//go:build !windows && !linux && !darwin && !freebsd && !netbsd && !openbsd

package main

import "os"

// isTerminal is false where terminals cannot be detected: never prompt.
func isTerminal(*os.File) bool { return false }
