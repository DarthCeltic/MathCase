package evidencepkg

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

func TestVerifyChecksManifestAndBoundBytes(t *testing.T) {
	root := makeTestPackage(t)
	result, err := Verify(root, Options{})
	if err != nil {
		t.Fatalf("Verify() error = %v", err)
	}
	if result.Status != "PASS_INTEGRITY" || result.CheckedFileCount != 2 || result.Checker.Status != "NOT_RUN" {
		t.Fatalf("Verify() = %#v, want integrity pass with checker not run", result)
	}
	if result.ManifestPath != "mathcase-package.json" || !digestPattern.MatchString(result.ManifestSHA256) {
		t.Fatalf("Verify() = %#v, want portable manifest binding", result)
	}
}

func TestVerifyRejectsChangedBoundFile(t *testing.T) {
	root := makeTestPackage(t)
	if err := os.WriteFile(filepath.Join(root, "input.json"), []byte(`{"n":8}`), 0o600); err != nil {
		t.Fatal(err)
	}
	if _, err := Verify(root, Options{}); err == nil || !strings.Contains(err.Error(), "SHA-256 mismatch") {
		t.Fatalf("Verify() error = %v, want changed-input rejection", err)
	}
}

func TestVerifyRejectsUnsafeOrDuplicateBindings(t *testing.T) {
	root := makeTestPackage(t)
	manifestPath := filepath.Join(root, "mathcase-package.json")
	data, err := os.ReadFile(manifestPath)
	if err != nil {
		t.Fatal(err)
	}
	var manifest Manifest
	if err := json.Unmarshal(data, &manifest); err != nil {
		t.Fatal(err)
	}
	manifest.Outputs = append(manifest.Outputs, manifest.Inputs[0])
	writeManifest(t, manifestPath, manifest)
	if _, err := Verify(root, Options{}); err == nil || !strings.Contains(err.Error(), "repeats file path") {
		t.Fatalf("duplicate manifest verification error = %v", err)
	}
	manifest.Outputs = manifest.Outputs[:1]
	manifest.Inputs[0].Path = "../input.json"
	writeManifest(t, manifestPath, manifest)
	if _, err := Verify(root, Options{}); err == nil || !strings.Contains(err.Error(), "canonical relative path") {
		t.Fatalf("unsafe manifest verification error = %v", err)
	}
}

func TestVerifyRunsRecordedCheckerWhenRequested(t *testing.T) {
	if _, err := exec.LookPath("go"); err != nil {
		t.Skip("go is not available on PATH")
	}
	root := makeTestPackage(t)
	result, err := Verify(root, Options{RunChecker: true, Timeout: 10 * time.Second})
	if err != nil {
		t.Fatalf("Verify(--run-checker) error = %v", err)
	}
	if result.Status != "PASS" || !result.Checker.Run || result.Checker.Status != "PASS" || result.Checker.ExitCode != 0 {
		t.Fatalf("Verify(--run-checker) = %#v, want checker pass", result)
	}
}

func makeTestPackage(t *testing.T) string {
	t.Helper()
	root := t.TempDir()
	input := []byte(`{"n":7}`)
	output := []byte(`{"status":"PASS"}`)
	if err := os.WriteFile(filepath.Join(root, "input.json"), input, 0o600); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(root, "output.json"), output, 0o600); err != nil {
		t.Fatal(err)
	}
	manifest := Manifest{
		Schema: ManifestSchema, PackageID: "test-package", Version: "v1",
		Statement: "The saved output is bound to the exact input.", ClaimScope: "bounded_computation", EvidenceClass: "computed",
		Inputs:  []FileBinding{{Path: "input.json", SHA256: testDigest(input)}},
		Checker: Checker{Command: []string{"go", "version"}, WorkingDirectory: ".", Runtime: "go", Version: "test"},
		Outputs: []FileBinding{{Path: "output.json", SHA256: testDigest(output)}},
	}
	writeManifest(t, filepath.Join(root, "mathcase-package.json"), manifest)
	return root
}

func writeManifest(t *testing.T, path string, manifest Manifest) {
	t.Helper()
	data, err := json.MarshalIndent(manifest, "", "  ")
	if err != nil {
		t.Fatal(err)
	}
	data = append(data, '\n')
	if err := os.WriteFile(path, data, 0o600); err != nil {
		t.Fatal(err)
	}
}

func testDigest(data []byte) string {
	sum := sha256.Sum256(data)
	return hex.EncodeToString(sum[:])
}
