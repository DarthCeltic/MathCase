package application

import (
	"path/filepath"
	"testing"
)

func TestResolveLocalStoragePathAnchorsRelativePathAtRepositoryRoot(t *testing.T) {
	repositoryRoot := t.TempDir()
	configuredPath := filepath.Join("data", "local", "receipts")

	got, err := resolveLocalStoragePath(repositoryRoot, configuredPath, "receipt")
	if err != nil {
		t.Fatal(err)
	}
	want, err := filepath.Abs(filepath.Join(repositoryRoot, configuredPath))
	if err != nil {
		t.Fatal(err)
	}
	if got != want {
		t.Fatalf("resolveLocalStoragePath() = %q, want %q", got, want)
	}
}

func TestResolveLocalStoragePathRejectsUNCRoots(t *testing.T) {
	for _, configuredPath := range []string{`\\server\share\receipts`, "//server/share/receipts"} {
		t.Run(configuredPath, func(t *testing.T) {
			if got, err := resolveLocalStoragePath(t.TempDir(), configuredPath, "receipt"); err == nil {
				t.Fatalf("resolveLocalStoragePath() = %q, want a local-filesystem error", got)
			}
		})
	}
}

func TestResolveLocalStoragePathRequiresConfiguredPath(t *testing.T) {
	if got, err := resolveLocalStoragePath(t.TempDir(), "  ", "receipt"); err == nil {
		t.Fatalf("resolveLocalStoragePath() = %q, want a required-path error", got)
	}
}

func TestResolveLocalStoragePathUsesAbsoluteLocalPathAsGiven(t *testing.T) {
	want := filepath.Join(t.TempDir(), "receipts")
	got, err := resolveLocalStoragePath(t.TempDir(), want, "receipt")
	if err != nil || got != want {
		t.Fatalf("resolveLocalStoragePath() = %q, %v; want %q", got, err, want)
	}
}

func TestResolveLocalStoragePathRejectsRelativePathOnNetworkRoot(t *testing.T) {
	for _, root := range []string{`\\server\share`, "//server/share"} {
		if got, err := resolveLocalStoragePath(root, "receipts", "receipt"); err == nil {
			t.Fatalf("resolveLocalStoragePath(%q, receipts) = %q; want a local-filesystem error", root, got)
		}
	}
}
