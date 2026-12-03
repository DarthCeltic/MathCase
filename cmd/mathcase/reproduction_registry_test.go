package main

import (
	"bytes"
	"encoding/json"
	"os"
	"reflect"
	"strings"
	"testing"
)

func TestReproductionRegistryValidateCommand(t *testing.T) {
	const path = "../../reproduction/CASE_REGISTRY.json"
	raw, err := os.ReadFile(path)
	if err != nil {
		t.Fatal(err)
	}
	var want reproductionRegistryOutput
	if err := json.Unmarshal(raw, &want); err != nil {
		t.Fatalf("read registry contract: %v", err)
	}
	want.Status = "VALIDATED"
	var stdout, stderr bytes.Buffer
	if code := run([]string{"registry-validate", "--registry", path}, &stdout, &stderr); code != 0 {
		t.Fatalf("registry-validate exit=%d stderr=%q", code, stderr.String())
	}
	var result reproductionRegistryOutput
	if err := json.Unmarshal(stdout.Bytes(), &result); err != nil {
		t.Fatalf("registry-validate output %q: %v", stdout.String(), err)
	}
	if !reflect.DeepEqual(result, want) {
		t.Errorf("registry-validate %q = %+v, want %+v", path, result, want)
	}
}

func TestReproductionRegistryValidateRejectsPositionalArguments(t *testing.T) {
	var stdout, stderr bytes.Buffer
	if code := run([]string{"registry-validate", "unexpected"}, &stdout, &stderr); code != 2 || stdout.Len() != 0 || !strings.Contains(stderr.String(), "no positional arguments") {
		t.Fatalf("registry-validate positional exit=%d stdout=%q stderr=%q", code, stdout.String(), stderr.String())
	}
}
