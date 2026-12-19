//go:build !windows

package main

import "path/filepath"

func canonicalEvidencePath(path string) (string, error) {
	return filepath.EvalSymlinks(path)
}
