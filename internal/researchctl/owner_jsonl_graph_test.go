package researchctl

import (
	"context"
	"encoding/json"
	"os"
	"path/filepath"
	"reflect"
	"testing"
)

func TestOwnerJSONLGraphSearchPreservesExactMatchesAndCorrections(t *testing.T) {
	statement := "theorem owner_graph_target : True"
	root, manifestSHA := writeOwnerGraphFixture(t, statement, true)
	graph, err := OpenOwnerJSONLGraph(root, manifestSHA)
	if err != nil {
		t.Fatalf("OpenOwnerJSONLGraph(valid fixture) error = %v", err)
	}
	statementSHA := sha256Hex([]byte(statement))
	binding := CaseBinding{
		ProblemID: "owner-graph-target", StatementSHA256: testDigest('1'),
		LeanStatementSHA256: statementSHA, CatalogSnapshotSHA256: testDigest('2'),
	}
	got, err := graph.Search(context.Background(), binding)
	if err != nil {
		t.Fatalf("OwnerJSONLGraph.Search(exact match) error = %v", err)
	}
	if got.GraphScope != GraphScopeOwnerLocal || got.GraphManifestSHA256 != manifestSHA ||
		got.MatchCount != 1 || !reflect.DeepEqual(got.MatchedCaseIDs, []string{"mathcase:owner-known"}) ||
		got.StatementHashCorrectionCount != 1 || !validSHA256(got.SearchReceiptSHA256) ||
		sha256Hex(got.SearchReceipt) != got.SearchReceiptSHA256 {
		t.Fatalf("OwnerJSONLGraph.Search(exact match) = %+v, want one owner-local match and its correction-bound receipt", got)
	}
	if err := validateKnowledgeSearchResult(binding, got); err != nil {
		t.Fatalf("validate exact owner search result: %v", err)
	}
	repeated, err := graph.Search(context.Background(), binding)
	if err != nil || !reflect.DeepEqual(repeated, got) {
		t.Fatalf("repeated owner search = (%+v, %v), want deterministic result %+v", repeated, err, got)
	}
	noMatch := binding
	noMatch.LeanStatementSHA256 = testDigest('f')
	miss, err := graph.Search(context.Background(), noMatch)
	if err != nil || miss.MatchCount != 0 || len(miss.MatchedCaseIDs) != 0 || miss.ResultSetSHA256 == got.ResultSetSHA256 {
		t.Fatalf("owner graph miss = (%+v, %v), want separately bound empty match set", miss, err)
	}
}

func TestOpenOwnerJSONLGraphRequiresIndependentPinAndRejectsIndexDrift(t *testing.T) {
	root, manifestSHA := writeOwnerGraphFixture(t, "theorem owner_graph_target : True", false)
	if _, err := OpenOwnerJSONLGraph(root, ""); err == nil {
		t.Fatal("owner graph opened without an independent manifest pin")
	}
	if _, err := OpenOwnerJSONLGraph(root, testDigest('f')); err == nil {
		t.Fatal("owner graph opened with a mismatched manifest pin")
	}
	indexPath := filepath.Join(root, "index.jsonl")
	indexBytes, err := os.ReadFile(indexPath)
	if err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(indexPath, append(indexBytes, []byte(" ")...), 0o600); err != nil {
		t.Fatal(err)
	}
	if _, err := OpenOwnerJSONLGraph(root, manifestSHA); err == nil {
		t.Fatal("owner graph opened after index bytes changed")
	}
}

func TestOpenOwnerJSONLGraphRejectsADeclaredHashThatDoesNotMatchExactLeanText(t *testing.T) {
	root := t.TempDir()
	statement := "theorem broken_owner_row : True"
	row := map[string]any{
		"case_id": "mathcase:broken-owner-row", "lean_statement_exact": statement,
		"statement_sha256": testDigest('a'), "statement_hash_basis": ownerGraphHashBasis,
	}
	indexBytes, err := json.Marshal(row)
	if err != nil {
		t.Fatal(err)
	}
	indexBytes = append(indexBytes, '\n')
	attempts := []byte("{}\n")
	manifest := validOwnerGraphManifest(indexBytes, attempts, nil)
	writeOwnerGraphFiles(t, root, indexBytes, attempts, manifest)
	manifestBytes, err := os.ReadFile(filepath.Join(root, "manifest.json"))
	if err != nil {
		t.Fatal(err)
	}
	if _, err := OpenOwnerJSONLGraph(root, sha256Hex(manifestBytes)); err == nil {
		t.Fatal("owner graph accepted statement_sha256 inconsistent with lean_statement_exact")
	}
}

func TestUniqueJSONObjectRejectsNestedDuplicateKeysAndTrailingValues(t *testing.T) {
	for _, raw := range []string{
		`{"corrections":[{"case_id":"first","case_id":"second"}]}`,
		`{"valid":true} {"extra":true}`,
	} {
		if _, err := uniqueJSONObject([]byte(raw)); err == nil {
			t.Fatalf("uniqueJSONObject(%s) accepted ambiguous or trailing JSON", raw)
		}
	}
	if _, err := uniqueJSONObject([]byte(`{"corrections":[{"case_id":"unique"}]}`)); err != nil {
		t.Fatalf("uniqueJSONObject(valid nested object) error = %v", err)
	}
}

func TestOpenOwnerJSONLGraphStagedCandidateWhenConfigured(t *testing.T) {
	root := os.Getenv("MATHCASE_OWNER_GRAPH_DIR")
	manifestSHA := os.Getenv("MATHCASE_OWNER_GRAPH_MANIFEST_SHA256")
	if root == "" || manifestSHA == "" {
		t.Skip("set MATHCASE_OWNER_GRAPH_DIR and MATHCASE_OWNER_GRAPH_MANIFEST_SHA256 to smoke-test an owner-local candidate")
	}
	graph, err := OpenOwnerJSONLGraph(root, manifestSHA)
	if err != nil {
		t.Fatalf("OpenOwnerJSONLGraph(staged owner graph) error = %v", err)
	}
	var leanStatementSHA string
	for digest := range graph.byStatement {
		leanStatementSHA = digest
		break
	}
	result, err := graph.Search(context.Background(), CaseBinding{
		ProblemID: "staged-owner-graph-smoke", StatementSHA256: testDigest('e'),
		LeanStatementSHA256: leanStatementSHA, CatalogSnapshotSHA256: testDigest('f'),
	})
	if err != nil || result.MatchCount == 0 || result.StatementHashCorrectionCount != graph.correctionCount ||
		!validSHA256(result.SearchReceiptSHA256) {
		t.Fatalf("staged owner graph search = (%+v, %v), want an exact match and bound correction count", result, err)
	}
}

func writeOwnerGraphFixture(t *testing.T, statement string, withCorrection bool) (string, string) {
	t.Helper()
	root := t.TempDir()
	statementSHA := sha256Hex([]byte(statement))
	row := map[string]any{
		"case_id": "mathcase:owner-known", "lean_statement_exact": statement,
		"statement_sha256": statementSHA, "statement_hash_basis": ownerGraphHashBasis,
		"lean_status": "PASSED_LOCAL_CHECK", "m0_status": "YES", "m4_status": "NOT_PROMOTED",
	}
	var corrections []ownerGraphCorrection
	if withCorrection {
		row["source_statement_sha256"] = testDigest('a')
		corrections = []ownerGraphCorrection{{
			CaseID: "mathcase:owner-known", SourceStatementSHA256: testDigest('a'),
			RecomputedStatementSHA256: statementSHA, SourceRowSHA256: testDigest('c'),
		}}
	}
	indexBytes, err := json.Marshal(row)
	if err != nil {
		t.Fatal(err)
	}
	indexBytes = append(indexBytes, '\n')
	attempts := []byte("{\"attempt_id\":\"failed-1\",\"status\":\"FAILED_NOT_A_PROOF\"}\n")
	manifest := validOwnerGraphManifest(indexBytes, attempts, corrections)
	writeOwnerGraphFiles(t, root, indexBytes, attempts, manifest)
	manifestBytes, err := os.ReadFile(filepath.Join(root, "manifest.json"))
	if err != nil {
		t.Fatal(err)
	}
	return root, sha256Hex(manifestBytes)
}

func validOwnerGraphManifest(indexBytes, attempts []byte, corrections []ownerGraphCorrection) ownerGraphManifest {
	return ownerGraphManifest{
		SchemaVersion: ownerGraphSchemaVersion, Status: ownerGraphStatus, StatementHashBasis: ownerGraphHashBasis,
		NormalizerScriptSHA256:  testDigest('9'),
		SourceBuildReportSHA256: testDigest('1'), SourceIndexSHA256: testDigest('2'), SourceAttemptsSHA256: testDigest('3'),
		RecordCount: 1, StatementHashCorrectionCount: len(corrections), StatementHashCorrections: corrections,
		IndexPath: "index.jsonl", IndexSHA256: sha256Hex(indexBytes), AttemptsPath: "attempts.jsonl", AttemptsSHA256: sha256Hex(attempts),
	}
}

func writeOwnerGraphFiles(t *testing.T, root string, indexBytes, attempts []byte, manifest ownerGraphManifest) {
	t.Helper()
	for name, data := range map[string][]byte{"index.jsonl": indexBytes, "attempts.jsonl": attempts} {
		if err := os.WriteFile(filepath.Join(root, name), data, 0o600); err != nil {
			t.Fatal(err)
		}
	}
	manifestBytes, err := json.MarshalIndent(manifest, "", "  ")
	if err != nil {
		t.Fatal(err)
	}
	manifestBytes = append(manifestBytes, '\n')
	manifestSHA := sha256Hex(manifestBytes)
	if err := os.WriteFile(filepath.Join(root, "manifest.json"), manifestBytes, 0o600); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(root, "manifest.sha256"), []byte(manifestSHA+"  manifest.json\n"), 0o600); err != nil {
		t.Fatal(err)
	}
}
