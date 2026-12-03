package evidencepkg

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func indexDigest(data []byte) string {
	sum := sha256.Sum256(data)
	return hex.EncodeToString(sum[:])
}

func writeIndexPackage(t *testing.T, root, directory, id string) string {
	t.Helper()
	packageRoot := filepath.Join(root, directory)
	if err := os.MkdirAll(packageRoot, 0o755); err != nil {
		t.Fatal(err)
	}
	input := []byte("input\n")
	output := []byte("output\n")
	if err := os.WriteFile(filepath.Join(packageRoot, "input.txt"), input, 0o600); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(packageRoot, "output.txt"), output, 0o600); err != nil {
		t.Fatal(err)
	}
	manifest := Manifest{
		Schema: ManifestSchema, PackageID: id, Version: "v1",
		Statement:  "The saved output is bound to the exact input.",
		ClaimScope: "bounded_computation", EvidenceClass: "computed",
		Inputs:  []FileBinding{{Path: "input.txt", SHA256: indexDigest(input)}},
		Checker: Checker{Command: []string{"python", "-c", "print('ok')"}, Runtime: "python", Version: "3.11+"},
		Outputs: []FileBinding{{Path: "output.txt", SHA256: indexDigest(output)}},
	}
	manifestBytes, err := json.Marshal(manifest)
	if err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(packageRoot, "mathcase-package.json"), manifestBytes, 0o600); err != nil {
		t.Fatal(err)
	}
	return packageRoot
}

func TestDiscoverVerifiesAndSortsPackageRecords(t *testing.T) {
	root := t.TempDir()
	writeIndexPackage(t, root, filepath.Join("research", "zeta"), "zeta-v1")
	writeIndexPackage(t, root, filepath.Join("research", "alpha"), "alpha-v1")

	index, err := Discover(root)
	if err != nil {
		t.Fatalf("Discover() error = %v", err)
	}
	if index.Schema != PackageIndexSchema || len(index.Packages) != 2 {
		t.Fatalf("Discover() = %#v, want schema and two records", index)
	}
	if got, want := index.Packages[0].PackageID, "alpha-v1"; got != want {
		t.Fatalf("first package ID = %q, want %q", got, want)
	}
	if got, want := index.Packages[0].IntegrityStatus, "PASS_INTEGRITY"; got != want {
		t.Fatalf("integrity status = %q, want %q", got, want)
	}
	if got, want := index.Packages[0].ExecutionMode, "EXPLICIT_OPT_IN_RECORDED_CHECKER"; got != want {
		t.Fatalf("execution mode = %q, want %q", got, want)
	}
	if strings.Contains(index.Packages[0].PackagePath, root) || strings.Contains(index.Packages[0].ManifestPath, root) {
		t.Fatalf("index leaked local root: %#v", index.Packages[0])
	}
}

func TestDiscoverRejectsTamperedBoundBytes(t *testing.T) {
	root := t.TempDir()
	packageRoot := writeIndexPackage(t, root, "research/alpha", "alpha-v1")
	if err := os.WriteFile(filepath.Join(packageRoot, "output.txt"), []byte("changed\n"), 0o600); err != nil {
		t.Fatal(err)
	}
	if _, err := Discover(root); err == nil || !strings.Contains(err.Error(), "SHA-256 mismatch") {
		t.Fatalf("Discover() error = %v, want fail-closed bound-byte mismatch", err)
	}
}

func TestDiscoverRejectsDuplicatePackageIDs(t *testing.T) {
	root := t.TempDir()
	writeIndexPackage(t, root, "research/one", "same-v1")
	writeIndexPackage(t, root, "research/two", "same-v1")
	if _, err := Discover(root); err == nil || !strings.Contains(err.Error(), "duplicate package_id") {
		t.Fatalf("Discover() error = %v, want duplicate package ID refusal", err)
	}
}
