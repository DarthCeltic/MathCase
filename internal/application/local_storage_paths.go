package application

import (
	"fmt"
	"path/filepath"
	"strings"
)

// resolveLocalStoragePath resolves relative runtime storage paths from the
// MathCase repository root and refuses network locations for local evidence.
func resolveLocalStoragePath(repositoryRoot, configuredPath, purpose string) (string, error) {
	path := strings.TrimSpace(configuredPath)
	if path == "" {
		return "", fmt.Errorf("application: %s path is required", purpose)
	}
	// On Unix, joining a backslash UNC path treats it as relative, and
	// cleaning a //server path removes its network prefix.
	if hasNetworkPathPrefix(path) {
		return "", fmt.Errorf("application: %s path must use a local filesystem", purpose)
	}
	if !filepath.IsAbs(path) {
		if hasNetworkPathPrefix(repositoryRoot) {
			return "", fmt.Errorf("application: %s path must use a local filesystem", purpose)
		}
		path = filepath.Join(repositoryRoot, path)
	}
	absolute, err := filepath.Abs(path)
	if err != nil {
		return "", fmt.Errorf("application: resolve %s path: %w", purpose, err)
	}
	if hasNetworkPathPrefix(absolute) {
		return "", fmt.Errorf("application: %s path must use a local filesystem", purpose)
	}
	return absolute, nil
}

func hasNetworkPathPrefix(path string) bool {
	return strings.HasPrefix(strings.ReplaceAll(path, `\`, "/"), "//")
}
