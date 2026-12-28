// Copy to a disposable pinned Go module's internal/repository directory.
// This fixture-only process helper intentionally interrupts actual Go restore.
package repository

import (
	"context"
	"os"
	"testing"
)

func TestBloodNestedRestoreProcessHelper(t *testing.T) {
	root := os.Getenv("PEBBLE_TEST_NESTED_ROOT")
	if root == "" {
		return
	}
	r, err := Open(root)
	if err != nil {
		t.Fatal(err)
	}
	r.fault = func(stage, path string) error {
		if stage == os.Getenv("PEBBLE_TEST_NESTED_STAGE") {
			os.Exit(73)
		}
		return nil
	}
	err = r.RestoreFromContext(context.Background(), os.Getenv("PEBBLE_TEST_NESTED_SOURCE"), os.Getenv("PEBBLE_TEST_NESTED_LEAF"))
	t.Fatal("process boundary not reached", err)
}
