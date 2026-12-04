package main

import (
	"bytes"
	"encoding/json"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestPackageIndexCommandListsTrackedFixture(t *testing.T) {
	var stdout, stderr bytes.Buffer
	if code := run([]string{"package-index", "--root", "testdata"}, &stdout, &stderr); code != 0 {
		t.Fatalf("package-index exit=%d stderr=%q", code, stderr.String())
	}
	var index struct {
		Schema   string `json:"schema"`
		Packages []struct {
			PackageID       string `json:"package_id"`
			IntegrityStatus string `json:"integrity_status"`
			ExecutionMode   string `json:"execution_mode"`
			Inputs          []struct {
				Path string `json:"path"`
			} `json:"inputs"`
		} `json:"packages"`
	}
	if err := json.Unmarshal(stdout.Bytes(), &index); err != nil {
		t.Fatalf("decode package-index output %q: %v", stdout.String(), err)
	}
	if index.Schema != "mathcase-package-index-v1" || len(index.Packages) != 1 {
		t.Fatalf("package-index output = %#v, want one fixture record", index)
	}
	if index.Packages[0].PackageID != "example-package-v1" || index.Packages[0].IntegrityStatus != "PASS_INTEGRITY" || index.Packages[0].ExecutionMode != "EXPLICIT_OPT_IN_RECORDED_CHECKER" || len(index.Packages[0].Inputs) != 1 || index.Packages[0].Inputs[0].Path != "input.json" {
		t.Fatalf("package-index record = %#v, want integrity and execution boundaries", index.Packages[0])
	}
}

func TestPackageIndexCommandRefusesMissingRoot(t *testing.T) {
	var stdout, stderr bytes.Buffer
	missing := filepath.Join(t.TempDir(), "missing")
	if code := run([]string{"package-index", "--root", missing}, &stdout, &stderr); code != 1 || stdout.Len() != 0 || !strings.Contains(stderr.String(), "inspect package index root") {
		t.Fatalf("package-index missing root exit=%d stdout=%q stderr=%q", code, stdout.String(), stderr.String())
	}
}

func TestPackageIndexCommandHelpDoesNotReadRoot(t *testing.T) {
	var stdout, stderr bytes.Buffer
	if code := run([]string{"package-index", "--help"}, &stdout, &stderr); code != 0 || stdout.Len() != 0 || !strings.Contains(stderr.String(), "-root") || !strings.Contains(stderr.String(), "-output") || !strings.Contains(stderr.String(), "-check") {
		t.Fatalf("package-index help exit=%d stdout=%q stderr=%q", code, stdout.String(), stderr.String())
	}
}

func TestPackageIndexCommandWritesAndChecksCanonicalFile(t *testing.T) {
	path := filepath.Join(t.TempDir(), "package-index.json")
	var stdout, stderr bytes.Buffer
	if code := run([]string{"package-index", "--root", "testdata", "--output", path}, &stdout, &stderr); code != 0 || stdout.Len() != 0 || stderr.Len() != 0 {
		t.Fatalf("package-index output exit=%d stdout=%q stderr=%q", code, stdout.String(), stderr.String())
	}
	data, err := os.ReadFile(path)
	if err != nil || !bytes.HasSuffix(data, []byte("\n")) {
		t.Fatalf("package-index output read = %v, trailing newline=%v", err, bytes.HasSuffix(data, []byte("\n")))
	}
	stdout.Reset()
	stderr.Reset()
	if code := run([]string{"package-index", "--root", "testdata", "--check", path}, &stdout, &stderr); code != 0 || !strings.Contains(stdout.String(), "PASS_PACKAGE_INDEX 1 packages sha256=") || stderr.Len() != 0 {
		t.Fatalf("package-index check exit=%d stdout=%q stderr=%q", code, stdout.String(), stderr.String())
	}
	data[len(data)-2] ^= 1
	if err := os.WriteFile(path, data, 0o644); err != nil {
		t.Fatalf("tamper package-index fixture: %v", err)
	}
	stdout.Reset()
	stderr.Reset()
	if code := run([]string{"package-index", "--root", "testdata", "--check", path}, &stdout, &stderr); code != 1 || stdout.Len() != 0 || !strings.Contains(stderr.String(), "package index differs") {
		t.Fatalf("package-index changed check exit=%d stdout=%q stderr=%q", code, stdout.String(), stderr.String())
	}
}

func TestPackageIndexCommandRefusesOutputAndCheckTogether(t *testing.T) {
	var stdout, stderr bytes.Buffer
	if code := run([]string{"package-index", "--root", "testdata", "--output", filepath.Join(t.TempDir(), "out.json"), "--check", filepath.Join(t.TempDir(), "check.json")}, &stdout, &stderr); code != 2 || stdout.Len() != 0 || !strings.Contains(stderr.String(), "--output or --check") {
		t.Fatalf("package-index conflicting flags exit=%d stdout=%q stderr=%q", code, stdout.String(), stderr.String())
	}
}

func TestPackageIndexFixtureManifestRemainsRegular(t *testing.T) {
	info, err := os.Stat(filepath.Join("testdata", "package-v1", "mathcase-package.json"))
	if err != nil || !info.Mode().IsRegular() {
		t.Fatalf("fixture manifest stat = %v, regular=%v", err, err == nil && info.Mode().IsRegular())
	}
}
