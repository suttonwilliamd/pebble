//go:build !linux

package storev2

import (
	"context"
	"io"
)

// Only Linux has the separately qualified anchored descriptor barrier.
func (s *Store) reaffirm(ctx context.Context, id ID, buffer []byte, budget *uint64) error {
	return s.reaffirmByReplacement(ctx, id, buffer, budget)
}

func (s *Store) reaffirmExistingPut(ctx context.Context, id ID, source io.Reader, buffer []byte) (bool, error) {
	return false, nil // preserve original source consumption and publication on other hosts
}
