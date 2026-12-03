package reproregistry

import (
	"encoding/json"
	"os"
	"path/filepath"
	"slices"
	"strings"
	"testing"
)

func TestLoadCommittedRegistry(t *testing.T) {
	path := filepath.Join("..", "..", "reproduction", "CASE_REGISTRY.json")
	registry, err := Load(path)
	if err != nil {
		t.Fatalf("Load() error = %v", err)
	}
	dirs, err := os.ReadDir(filepath.Dir(path))
	if err != nil {
		t.Fatal(err)
	}
	var wantIDs []string
	for _, dir := range dirs {
		if dir.IsDir() {
			wantIDs = append(wantIDs, dir.Name())
		}
	}
	var gotIDs []string
	var prime ReceiptFormat
	for _, entry := range registry.Entries {
		gotIDs = append(gotIDs, entry.ID)
		format := entry.Pointers.ReceiptFormat
		if format.Kind != "package-native" && format.Kind != "package-native-undisclosed" {
			t.Fatalf("entry %s receipt format kind = %q", entry.ID, format.Kind)
		}
		if strings.TrimSpace(format.Verification) == "" {
			t.Fatalf("entry %s has no receipt verification boundary", entry.ID)
		}
		if entry.ID == "prime-sqrt2-source-replay-v1" {
			prime = format
		}
	}
	slices.Sort(gotIDs)
	if !slices.Equal(gotIDs, wantIDs) || registry.Summary.Packages != len(wantIDs) {
		t.Errorf("Load(%q) reported %d packages %v, want %d directories %v", path, registry.Summary.Packages, gotIDs, len(wantIDs), wantIDs)
	}
	if prime.Kind != "package-native" || !equalStrings(prime.Extensions, []string{".json"}) {
		t.Fatalf("prime receipt format = %#v, want native JSON", prime)
	}
}

func TestValidateRejectsTamperedSummaryAndUnknownFields(t *testing.T) {
	path := filepath.Join(t.TempDir(), "registry.json")
	valid := `{"schema":"mathcase-case-registry-v1","project":"MathCase","source_revision":"rev","summary":{"packages":1,"runnable":1,"documented":0,"orphaned":0,"cataloged":1,"indexed":1,"runner_wired":1,"packages_without_root_readme":0,"packages_without_native_receipts":1,"receiptless_with_evidence":0,"receiptless_without_evidence":1},"orphan_packages":[],"duplicate_audit":{"hash_groups":0,"participating_files":0,"extra_files":0},"entries":[{"id":"case-a","path":"reproduction/case-a","title":"Case A","purpose":"A","status":"runnable","capability":"top-level-check","evidence_class":["exact-finite-computation"],"cataloged":true,"indexed":true,"runner_wired":true,"pointers":{"readme":"reproduction/case-a/README.md","entrypoints":[],"inputs":[],"receipts":[],"evidence":[],"documentation":[],"replay_command":"python -I -B check.py"}}]}`
	if err := os.WriteFile(path, []byte(valid), 0o600); err != nil {
		t.Fatal(err)
	}
	fixture, err := Load(path)
	if err != nil {
		t.Fatalf("valid registry rejected: %v", err)
	}
	want := Summary{Packages: 1, Runnable: 1, Cataloged: 1, Indexed: 1, RunnerWired: 1, PackagesWithoutNativeReceipts: 1, ReceiptlessWithoutEvidence: 1}
	if fixture.Summary != want || fixture.SourceRevision != "rev" {
		t.Errorf("Load(fixture) = (%+v, %q), want (%+v, %q)", fixture.Summary, fixture.SourceRevision, want, "rev")
	}
	var value map[string]any
	if err := json.Unmarshal([]byte(valid), &value); err != nil {
		t.Fatal(err)
	}
	value["summary"].(map[string]any)["runnable"] = float64(0)
	tampered, _ := json.Marshal(value)
	if err := os.WriteFile(path, tampered, 0o600); err != nil {
		t.Fatal(err)
	}
	if _, err := Load(path); err == nil || !strings.Contains(err.Error(), "summary does not match") {
		t.Fatalf("tampered summary error = %v", err)
	}
	value["summary"].(map[string]any)["runnable"] = float64(1)
	value["unexpected"] = true
	tampered, _ = json.Marshal(value)
	if err := os.WriteFile(path, tampered, 0o600); err != nil {
		t.Fatal(err)
	}
	if _, err := Load(path); err == nil || !strings.Contains(err.Error(), "unknown field") {
		t.Fatalf("unknown field error = %v", err)
	}
}

func equalStrings(a, b []string) bool {
	if len(a) != len(b) {
		return false
	}
	for i := range a {
		if a[i] != b[i] {
			return false
		}
	}
	return true
}
