package researchctl

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"os"
	"path/filepath"
	"reflect"
	"strings"
	"testing"
)

func TestPublicJSONLGraphSearchBindsExactStatementMatches(t *testing.T) {
	statementHash := testDigest('a')
	root, manifestSHA := writePublicGraphFixture(t, []publicGraphRow{
		{CaseID: "collatz:case-a", StatementSHA256: statementHash},
		{CaseID: "collatz:case-b", StatementSHA256: statementHash},
		{CaseID: "collatz:case-c", StatementSHA256: testDigest('b')},
	})
	graph, err := OpenPublicJSONLGraph(root, manifestSHA)
	if err != nil {
		t.Fatalf("OpenPublicJSONLGraph(valid fixture) error = %v", err)
	}
	binding := CaseBinding{ProblemID: "transfer-exact-match", StatementSHA256: testDigest('e'), LeanStatementSHA256: statementHash, CatalogSnapshotSHA256: testDigest('c')}
	got, err := graph.Search(context.Background(), binding)
	if err != nil {
		t.Fatalf("PublicJSONLGraph.Search(exact match) error = %v", err)
	}
	if got.MatchCount != 2 || got.GraphIndexSHA256 == "" || !validSHA256(got.ResultSetSHA256) || !validSHA256(got.SearchReceiptSHA256) {
		t.Fatalf("PublicJSONLGraph.Search(exact match) = %+v, want two exact matches and canonical bound hashes", got)
	}
	repeated, err := graph.Search(context.Background(), binding)
	if err != nil || !reflect.DeepEqual(repeated, got) {
		t.Fatalf("PublicJSONLGraph.Search(repeated exact query) = (%+v, %v), want deterministic result %+v", repeated, err, got)
	}
	noMatchBinding := binding
	noMatchBinding.LeanStatementSHA256 = testDigest('d')
	noMatch, err := graph.Search(context.Background(), noMatchBinding)
	if err != nil || noMatch.MatchCount != 0 || noMatch.ResultSetSHA256 == got.ResultSetSHA256 {
		t.Fatalf("PublicJSONLGraph.Search(no exact match) = (%+v, %v), want an empty, separately hashed result set", noMatch, err)
	}
	if !strings.Contains(string(noMatch.SearchReceipt), `"matched_case_ids":[]`) {
		t.Fatalf("PublicJSONLGraph.Search(no exact match) receipt = %s, want a JSON empty array", noMatch.SearchReceipt)
	}
	cancelled, cancel := context.WithCancel(context.Background())
	cancel()
	if _, err := graph.Search(cancelled, binding); err == nil {
		t.Error("PublicJSONLGraph.Search(cancelled context) succeeded, want cancellation returned")
	}
	if _, err := graph.Search(context.Background(), CaseBinding{
		ProblemID: "missing-lean-digest", StatementSHA256: testDigest('e'), CatalogSnapshotSHA256: testDigest('c'),
	}); err == nil || !strings.Contains(err.Error(), "Lean statement SHA-256") {
		t.Errorf("PublicJSONLGraph.Search(missing exact Lean digest) error = %v, want an explicit exact-target requirement", err)
	}
}

func TestParsePublicGraphRowsRejectsUndeclaredFields(t *testing.T) {
	row := []byte("{\"case_id\":\"collatz:case-a\",\"statement_sha256\":\"" + testDigest('a') + "\",\"private_note\":\"must not be ignored\"}")
	_, _, err := parsePublicGraphRows(append(row, '\n'))
	if err == nil || !strings.Contains(err.Error(), "private_note") {
		t.Fatalf("parsePublicGraphRows(row with undeclared private_note) error = %v, want fail-closed unknown-field error", err)
	}
}

func TestOpenPublicJSONLGraphRejectsNullManifestField(t *testing.T) {
	root, _ := writePublicGraphFixture(t, []publicGraphRow{{CaseID: "collatz:case-a", StatementSHA256: testDigest('a')}})
	manifestPath := filepath.Join(root, "manifest.json")
	manifestBytes, err := os.ReadFile(manifestPath)
	if err != nil {
		t.Fatalf("read public graph manifest: %v", err)
	}
	var fields map[string]json.RawMessage
	if err := json.Unmarshal(manifestBytes, &fields); err != nil {
		t.Fatalf("decode public graph manifest fields: %v", err)
	}
	fields["external_calls"] = json.RawMessage("null")
	manifestBytes, err = json.Marshal(fields)
	if err != nil {
		t.Fatalf("marshal public graph manifest with null external_calls: %v", err)
	}
	manifestSHA := writePublicGraphManifestFixture(t, root, manifestBytes)
	if _, err := OpenPublicJSONLGraph(root, manifestSHA); err == nil || !strings.Contains(err.Error(), "external_calls") {
		t.Fatalf("OpenPublicJSONLGraph(manifest with null external_calls) error = %v, want required-field refusal", err)
	}
}

func TestOpenPublicJSONLGraphRequiresEveryManifestField(t *testing.T) {
	for _, field := range requiredPublicGraphManifestFields {
		field := field
		t.Run(field, func(t *testing.T) {
			t.Parallel()
			root, _ := writePublicGraphFixture(t, []publicGraphRow{{CaseID: "collatz:case-a", StatementSHA256: testDigest('a')}})
			manifestPath := filepath.Join(root, "manifest.json")
			manifestBytes, err := os.ReadFile(manifestPath)
			if err != nil {
				t.Fatalf("read public graph manifest: %v", err)
			}
			var fields map[string]json.RawMessage
			if err := json.Unmarshal(manifestBytes, &fields); err != nil {
				t.Fatalf("decode public graph manifest fields: %v", err)
			}
			delete(fields, field)
			manifestBytes, err = json.Marshal(fields)
			if err != nil {
				t.Fatalf("marshal public graph manifest without %q: %v", field, err)
			}
			manifestSHA := writePublicGraphManifestFixture(t, root, manifestBytes)
			if _, err := OpenPublicJSONLGraph(root, manifestSHA); err == nil || !strings.Contains(err.Error(), field) {
				t.Fatalf("OpenPublicJSONLGraph(manifest missing %q) error = %v, want required-field refusal", field, err)
			}
		})
	}
}

func TestOpenPublicJSONLGraphRejectsNegativeExclusionCounts(t *testing.T) {
	fieldsToTest := []string{
		"excluded_owner_only_records",
		"excluded_source_graph_records",
		"excluded_historical_aggregate_records",
	}
	for _, field := range fieldsToTest {
		field := field
		t.Run(field, func(t *testing.T) {
			t.Parallel()
			root, _ := writePublicGraphFixture(t, []publicGraphRow{{CaseID: "collatz:case-a", StatementSHA256: testDigest('a')}})
			manifestPath := filepath.Join(root, "manifest.json")
			manifestBytes, err := os.ReadFile(manifestPath)
			if err != nil {
				t.Fatalf("read public graph manifest: %v", err)
			}
			var fields map[string]json.RawMessage
			if err := json.Unmarshal(manifestBytes, &fields); err != nil {
				t.Fatalf("decode public graph manifest fields: %v", err)
			}
			fields[field] = json.RawMessage("-1")
			manifestBytes, err = json.Marshal(fields)
			if err != nil {
				t.Fatalf("marshal public graph manifest with negative %q: %v", field, err)
			}
			manifestSHA := writePublicGraphManifestFixture(t, root, manifestBytes)
			if _, err := OpenPublicJSONLGraph(root, manifestSHA); err == nil {
				t.Fatalf("OpenPublicJSONLGraph(manifest with negative %q) succeeded, want refusal", field)
			}
		})
	}
}

func TestOpenPublicJSONLGraphRejectsManifestOrIndexDrift(t *testing.T) {
	tests := []struct {
		name   string
		mutate func(t *testing.T, root string)
	}{
		{
			name: "manifest checksum mismatch",
			mutate: func(t *testing.T, root string) {
				t.Helper()
				if err := os.WriteFile(filepath.Join(root, "manifest.json"), []byte("{}\n"), 0o600); err != nil {
					t.Fatal(err)
				}
			},
		},
		{
			name: "index hash mismatch",
			mutate: func(t *testing.T, root string) {
				t.Helper()
				if err := os.WriteFile(filepath.Join(root, "index.jsonl"), []byte("{}\n"), 0o600); err != nil {
					t.Fatal(err)
				}
			},
		},
	}
	for _, test := range tests {
		t.Run(test.name, func(t *testing.T) {
			root, manifestSHA := writePublicGraphFixture(t, []publicGraphRow{{CaseID: "collatz:case-a", StatementSHA256: testDigest('a')}})
			test.mutate(t, root)
			if _, err := OpenPublicJSONLGraph(root, manifestSHA); err == nil {
				t.Fatal("OpenPublicJSONLGraph(tampered fixture) succeeded, want fail-closed integrity error")
			}
		})
	}
}

func TestOpenPublicJSONLGraphRequiresIndependentManifestPin(t *testing.T) {
	root, manifestSHA := writePublicGraphFixture(t, []publicGraphRow{{CaseID: "collatz:case-a", StatementSHA256: testDigest('a')}})
	if _, err := OpenPublicJSONLGraph(root, ""); err == nil {
		t.Fatal("OpenPublicJSONLGraph(unpinned manifest) succeeded, want independent pin required")
	}
	wrongPin := testDigest('f')
	if wrongPin == manifestSHA {
		t.Fatal("fixture manifest unexpectedly equals wrong pin")
	}
	if _, err := OpenPublicJSONLGraph(root, wrongPin); err == nil {
		t.Fatal("OpenPublicJSONLGraph(wrong manifest pin) succeeded, want fail-closed integrity error")
	}
}

func TestOpenPublicJSONLGraphStagedCandidateWhenConfigured(t *testing.T) {
	root := os.Getenv("MATHCASE_PUBLIC_GRAPH_DIR")
	manifestSHA := os.Getenv("MATHCASE_PUBLIC_GRAPH_MANIFEST_SHA256")
	if root == "" || manifestSHA == "" {
		t.Skip("set MATHCASE_PUBLIC_GRAPH_DIR and MATHCASE_PUBLIC_GRAPH_MANIFEST_SHA256 to smoke-test a staged public graph candidate")
	}
	graph, err := OpenPublicJSONLGraph(root, manifestSHA)
	if err != nil {
		t.Fatalf("OpenPublicJSONLGraph(staged candidate) error = %v", err)
	}
	rows := 0
	for _, caseIDs := range graph.byStatement {
		rows += len(caseIDs)
	}
	if rows == 0 || !validSHA256(graph.indexSHA256) || !validSHA256(graph.manifestSHA256) {
		t.Fatalf("staged graph loaded rows=%d index_hash=%q manifest_hash=%q; want non-empty indexed evidence with canonical hashes", rows, graph.indexSHA256, graph.manifestSHA256)
	}
	var leanStatementSHA256 string
	for digest := range graph.byStatement {
		leanStatementSHA256 = digest
		break
	}
	search, err := graph.Search(context.Background(), CaseBinding{
		ProblemID: "staged-public-graph-smoke", StatementSHA256: testDigest('e'),
		LeanStatementSHA256: leanStatementSHA256, CatalogSnapshotSHA256: testDigest('f'),
	})
	if err != nil || search.MatchCount == 0 {
		t.Fatalf("PublicJSONLGraph.Search(staged row exact Lean digest) = (%+v, %v), want at least one exact row", search, err)
	}
}

func writePublicGraphFixture(t *testing.T, rows []publicGraphRow) (string, string) {
	t.Helper()
	root := t.TempDir()
	var index strings.Builder
	for _, row := range rows {
		encoded, err := json.Marshal(row)
		if err != nil {
			t.Fatalf("marshal public graph row: %v", err)
		}
		index.Write(encoded)
		index.WriteByte('\n')
	}
	indexBytes := []byte(index.String())
	if err := os.WriteFile(filepath.Join(root, "index.jsonl"), indexBytes, 0o600); err != nil {
		t.Fatal(err)
	}
	manifest := publicGraphManifest{
		SchemaVersion: publicGraphSchemaVersion, Status: publicGraphStatus, RecordCount: len(rows),
		CohortCounts: map[string]int{"fixture": len(rows)}, IndexPath: "index.jsonl",
		IndexSHA256: shaForTest(indexBytes), ExcludedOwnerOnlyRecords: 1, ExclusionNote: "owner-only rows excluded",
	}
	manifestBytes, err := json.MarshalIndent(manifest, "", "  ")
	if err != nil {
		t.Fatalf("marshal public graph manifest: %v", err)
	}
	manifestBytes = append(manifestBytes, '\n')
	manifestSHA := writePublicGraphManifestFixture(t, root, manifestBytes)
	return root, manifestSHA
}

func writePublicGraphManifestFixture(t *testing.T, root string, manifestBytes []byte) string {
	t.Helper()
	if err := os.WriteFile(filepath.Join(root, "manifest.json"), manifestBytes, 0o600); err != nil {
		t.Fatalf("write public graph manifest fixture: %v", err)
	}
	checksum := shaForTest(manifestBytes) + "  manifest.json\n"
	if err := os.WriteFile(filepath.Join(root, "manifest.sha256"), []byte(checksum), 0o600); err != nil {
		t.Fatalf("write public graph manifest checksum fixture: %v", err)
	}
	return shaForTest(manifestBytes)
}

func shaForTest(data []byte) string {
	digest := sha256.Sum256(data)
	return hex.EncodeToString(digest[:])
}
