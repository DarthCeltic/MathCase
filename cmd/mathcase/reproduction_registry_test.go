package main

import (
	"bytes"
	"encoding/json"
	"strings"
	"testing"
)

func TestReproductionRegistryValidateCommand(t *testing.T) {
	var stdout, stderr bytes.Buffer
	if code := run([]string{"registry-validate", "--registry", "../../reproduction/CASE_REGISTRY.json"}, &stdout, &stderr); code != 0 {
		t.Fatalf("registry-validate exit=%d stderr=%q", code, stderr.String())
	}
	var result reproductionRegistryOutput
	if err := json.Unmarshal(stdout.Bytes(), &result); err != nil {
		t.Fatalf("registry-validate output %q: %v", stdout.String(), err)
	}
	if result.Status != "VALIDATED" || result.Summary.Packages != 82 || result.Summary.Orphaned != 0 || len(result.OrphanPackages) != 0 {
		t.Fatalf("registry-validate result = %#v", result)
	}
}

func TestReproductionRegistryValidateRejectsPositionalArguments(t *testing.T) {
	var stdout, stderr bytes.Buffer
	if code := run([]string{"registry-validate", "unexpected"}, &stdout, &stderr); code != 2 || stdout.Len() != 0 || !strings.Contains(stderr.String(), "no positional arguments") {
		t.Fatalf("registry-validate positional exit=%d stdout=%q stderr=%q", code, stdout.String(), stderr.String())
	}
}
