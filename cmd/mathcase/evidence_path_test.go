package main

import (
	"os"
	"path/filepath"
	"testing"
)

func TestProjectRelativeEvidencePathAcceptsContainedFile(t *testing.T) {
	projectRoot := t.TempDir()
	evidencePath := filepath.Join(projectRoot, "data", "local", "receipt.json")
	if err := os.MkdirAll(filepath.Dir(evidencePath), 0o700); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(evidencePath, []byte("{}\n"), 0o600); err != nil {
		t.Fatal(err)
	}

	relative, err := projectRelativeEvidencePath(projectRoot, evidencePath, false)
	if err != nil {
		t.Fatalf("projectRelativeEvidencePath() error = %v", err)
	}
	if relative != "data/local/receipt.json" {
		t.Fatalf("projectRelativeEvidencePath() = %q, want data/local/receipt.json", relative)
	}
}

func TestProjectRelativeEvidencePathRejectsExternalFile(t *testing.T) {
	projectRoot := t.TempDir()
	externalRoot := t.TempDir()
	evidencePath := filepath.Join(externalRoot, "receipt.json")
	if err := os.WriteFile(evidencePath, []byte("{}\n"), 0o600); err != nil {
		t.Fatal(err)
	}

	if _, err := projectRelativeEvidencePath(projectRoot, evidencePath, false); err == nil {
		t.Fatal("projectRelativeEvidencePath() accepted evidence outside the project root")
	}
}

func TestProjectRelativeEvidencePathRejectsSymlinkEscape(t *testing.T) {
	projectRoot := t.TempDir()
	externalRoot := t.TempDir()
	linkPath := filepath.Join(projectRoot, "evidence-link")
	if err := os.Symlink(externalRoot, linkPath); err != nil {
		t.Skipf("directory symlinks are unavailable: %v", err)
	}
	evidencePath := filepath.Join(linkPath, "receipt.json")
	if err := os.WriteFile(evidencePath, []byte("{}\n"), 0o600); err != nil {
		t.Fatal(err)
	}

	if _, err := projectRelativeEvidencePath(projectRoot, evidencePath, false); err == nil {
		t.Fatal("projectRelativeEvidencePath() accepted evidence through a symlink outside the project root")
	}
}
