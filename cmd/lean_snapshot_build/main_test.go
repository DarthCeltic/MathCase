package main

import (
	"encoding/json"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestSnapshotArtifactCopiesKeepPreAndPostSummariesDistinct(t *testing.T) {
	copies := snapshotArtifactCopies("pre.json", "post.json", "inventory.jsonl")
	if len(copies) != 3 {
		t.Fatalf("snapshotArtifactCopies() returned %d entries, want 3", len(copies))
	}
	want := []snapshotArtifactCopy{
		{source: "/mathcase/pre-build-summary.json", target: "pre.json", key: "pre"},
		{source: "/mathcase/snapshot-summary.json", target: "post.json", key: "post-summary"},
		{source: "/mathcase/snapshot-inventory.jsonl", target: "inventory.jsonl", key: "inventory"},
	}
	for index := range want {
		if copies[index] != want[index] {
			t.Errorf("copy[%d] = %#v, want %#v", index, copies[index], want[index])
		}
	}
	if copies[0].target == copies[1].target {
		t.Fatal("pre-build and post-build summaries must have distinct durable targets")
	}
}

func actualChildImportFixture() []string {
	return []string{
		"Lean",
		"Mathlib.Data.Rat.Lemmas",
		"Mathlib.Data.Nat.Prime.Basic",
		"Mathlib.NumberTheory.Real.Irrational",
		"MathCaseCandidate",
	}
}

func TestRecoveryImportScopeUsesOriginalBuildEntrypointWithoutChildSelfImport(t *testing.T) {
	actualChildImports := actualChildImportFixture()
	for _, imported := range actualChildImports {
		if imported == "MathCaseSqrtTwoInfiniteDescent" {
			t.Fatal("real child source fixture must not import itself")
		}
	}
	got, err := recoveryImportScope("MathCaseFirstRung")
	if err != nil || strings.Join(got, ",") != "MathCaseSqrtTwoInfiniteDescent" {
		t.Fatalf("recoveryImportScope(original build entrypoint) = %v, %v", got, err)
	}
	cases := []struct {
		name        string
		buildTarget string
	}{
		{"target differs from failed attempt", "MathCaseSqrtTwoInfiniteDescent"},
		{"joint relabel of attempted target and requested scope", "Init"},
	}
	for _, test := range cases {
		t.Run(test.name, func(t *testing.T) {
			if imports, err := recoveryImportScope(test.buildTarget); err == nil {
				t.Fatalf("recoveryImportScope(%q) = %v, nil; want refusal", test.buildTarget, imports)
			}
		})
	}
}

func TestRequireCompiledModulesInInventoryChecksChildAndDependencies(t *testing.T) {
	inventoryPath := filepath.Join(t.TempDir(), "inventory.jsonl")
	entries := []map[string]any{
		{"schema_version": "mathcase-lean-snapshot-inventory-v1"},
		{"path": ".lake/build/lib/lean/MathCaseSqrtTwoInfiniteDescent.olean", "role": "COMPILED_ARTIFACT"},
		{"path": ".lake/build/lib/lean/MathCaseCandidate.olean", "role": "COMPILED_ARTIFACT"},
		{"path": ".lake/packages/mathlib/.lake/build/lib/lean/Mathlib/NumberTheory/Real/Irrational.olean", "role": "COMPILED_ARTIFACT"},
		{"path": ".lake/packages/mathlib/.lake/build/lib/lean/Mathlib/Data/Rat/Lemmas.olean", "role": "COMPILED_ARTIFACT"},
		{"path": ".lake/packages/mathlib/.lake/build/lib/lean/Mathlib/Data/Nat/Prime/Basic.olean", "role": "COMPILED_ARTIFACT"},
	}
	var contents strings.Builder
	for _, entry := range entries {
		data, err := json.Marshal(entry)
		if err != nil {
			t.Fatal(err)
		}
		contents.Write(data)
		contents.WriteByte('\n')
	}
	if err := os.WriteFile(inventoryPath, []byte(contents.String()), 0o600); err != nil {
		t.Fatal(err)
	}
	modulePaths := []string{
		"/mathcase/project/.lake/build/lib/lean",
		"/mathcase/project/.lake/packages/mathlib/.lake/build/lib/lean",
	}
	required := append([]string{"MathCaseSqrtTwoInfiniteDescent"}, actualChildImportFixture()...)
	if err := requireCompiledModulesInInventory(inventoryPath, modulePaths, required); err != nil {
		t.Fatalf("requireCompiledModulesInInventory(complete closure) error = %v", err)
	}
	if err := requireCompiledModulesInInventory(inventoryPath, modulePaths, append(required, "Mathlib.Data.MissingDependency")); err == nil {
		t.Fatal("requireCompiledModulesInInventory(missing dependency) = nil, want refusal")
	}
}

func TestParseLeanImportLinesRequiresUniqueExplicitModules(t *testing.T) {
	imports, err := parseLeanImportLines([]byte("import Lean\nimport Mathlib.Data.Rat.Lemmas MathCaseCandidate\n"))
	if err != nil {
		t.Fatalf("parseLeanImportLines(valid source) error = %v", err)
	}
	want := []string{"Lean", "Mathlib.Data.Rat.Lemmas", "MathCaseCandidate"}
	if strings.Join(imports, ",") != strings.Join(want, ",") {
		t.Fatalf("parseLeanImportLines() = %v, want %v", imports, want)
	}
	if _, err := parseLeanImportLines([]byte("import Lean\nimport Lean\n")); err == nil {
		t.Fatal("parseLeanImportLines(duplicate source import) = nil, want refusal")
	}
}
