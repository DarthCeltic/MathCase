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
	if code := run([]string{"package-index", "--help"}, &stdout, &stderr); code != 0 || stdout.Len() != 0 || !strings.Contains(stderr.String(), "-root") {
		t.Fatalf("package-index help exit=%d stdout=%q stderr=%q", code, stdout.String(), stderr.String())
	}
}

func TestPackageIndexFixtureManifestRemainsRegular(t *testing.T) {
	info, err := os.Stat(filepath.Join("testdata", "package-v1", "mathcase-package.json"))
	if err != nil || !info.Mode().IsRegular() {
		t.Fatalf("fixture manifest stat = %v, regular=%v", err, err == nil && info.Mode().IsRegular())
	}
}
