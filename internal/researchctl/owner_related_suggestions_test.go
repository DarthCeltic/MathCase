package researchctl

import (
	"bytes"
	"context"
	"encoding/json"
	"reflect"
	"strings"
	"testing"
)

func TestOwnerJSONLGraphSuggestRelatedIsDeterministicAndContextOnly(t *testing.T) {
	query := "theorem target : ∀ (p n : Nat), Nat.Prime p → p ∣ n ^ 4 → p ∣ n"
	near := "theorem prime_square : ∀ (p n : Nat), Nat.Prime p → p ∣ n ^ 2 → p ∣ n"
	weak := "theorem natural_even : ∀ (n : Nat), Nat.Even n"
	querySHA := sha256Hex([]byte(query))
	graph := &OwnerJSONLGraph{
		manifestSHA256: testDigest('a'), indexSHA256: testDigest('b'),
		normalizerScriptSHA256: testDigest('c'), normalizerBindingStatus: "SCRIPT_HASH_PINNED",
		byCaseID: map[string]ownerGraphRow{
			"mathcase:near":       relatedSuggestionTestRow("mathcase:near", near, "PASSED_LOCAL_CHECK", "YES", "NOT_PROMOTED", '1'),
			"mathcase:weak":       relatedSuggestionTestRow("mathcase:weak", weak, "PASSED_LOCAL_CHECK", "YES", "CANDIDATE_ONLY_UNCHANGED", '2'),
			"mathcase:exact":      relatedSuggestionTestRow("mathcase:exact", query, "PASSED_LOCAL_CHECK", "YES", "NOT_PROMOTED", '3'),
			"mathcase:unreviewed": relatedSuggestionTestRow("mathcase:unreviewed", near, "PASSED_LOCAL_CHECK", "PENDING", "NOT_PROMOTED", '4'),
			"mathcase:failed":     relatedSuggestionTestRow("mathcase:failed", near, "FAILED_LOCAL_CHECK", "YES", "NOT_PROMOTED", '5'),
			"mathcase:no-receipt": relatedSuggestionTestRow("mathcase:no-receipt", near, "PASSED_LOCAL_CHECK", "YES", "NOT_PROMOTED", 0),
		},
	}
	binding := CaseBinding{
		ProblemID: "related-target", StatementSHA256: testDigest('d'),
		LeanStatementSHA256: querySHA, CatalogSnapshotSHA256: testDigest('e'),
	}

	got, err := graph.SuggestRelated(context.Background(), binding, query, 10)
	if err != nil {
		t.Fatalf("SuggestRelated() error = %v", err)
	}
	if got.MatchCount != 1 || !reflect.DeepEqual(got.CandidateCaseIDs, []string{"mathcase:near"}) {
		t.Fatalf("SuggestRelated() ids = %v, count %d; want the related row and no generic-type-only match", got.CandidateCaseIDs, got.MatchCount)
	}
	if !validSHA256(got.ReceiptSHA256) || sha256Hex(got.Receipt) != got.ReceiptSHA256 {
		t.Fatal("suggestion receipt is not bound by its SHA-256")
	}
	var receipt RelatedKnowledgeSuggestionReceipt
	if err := json.Unmarshal(got.Receipt, &receipt); err != nil {
		t.Fatalf("decode suggestion receipt: %v", err)
	}
	if receipt.SchemaVersion != RelatedKnowledgeSuggestionSchemaVersion || receipt.GraphManifestSHA256 != graph.manifestSHA256 ||
		receipt.GraphIndexSHA256 != graph.indexSHA256 || receipt.ProblemID != binding.ProblemID ||
		receipt.LeanStatementSHA256 != querySHA || receipt.EligibleCandidateCount != 2 || receipt.Method != relatedSuggestionMethod ||
		receipt.ProofUseDisposition != relatedSuggestionProofUseDisposition || receipt.SemanticInference || receipt.StatementTextIncluded {
		t.Fatalf("suggestion receipt lost its binding or safety labels: %+v", receipt)
	}
	if strings.Contains(string(got.Receipt), "lean_statement_exact") || strings.Contains(string(got.Receipt), query) {
		t.Fatal("suggestion receipt unexpectedly embeds Lean statement text")
	}
	if receipt.Candidates[0].CaseID != "mathcase:near" ||
		!containsRelatedToken(receipt.Candidates[0].MatchedIdentifiers, "dvd") ||
		!containsRelatedToken(receipt.Candidates[0].MatchedIdentifiers, "pow") ||
		!containsRelatedToken(receipt.Candidates[0].MatchedIdentifiers, "prime") {
		t.Fatalf("notation-aware deterministic ranking = %+v", receipt.Candidates)
	}
	if receipt.Candidates[0].M0Status != "YES" || receipt.Candidates[0].M4Status != "NOT_PROMOTED" ||
		!reflect.DeepEqual(receipt.Candidates[0].SourceHashes, []string{testDigest('f')}) {
		t.Fatalf("suggestions did not preserve review/provenance statuses: %+v", receipt.Candidates)
	}
	if err := validateRelatedKnowledgeSuggestionResult(binding, got); err != nil {
		t.Fatalf("validate suggestion result: %v", err)
	}
	repeated, err := graph.SuggestRelated(context.Background(), binding, query, 10)
	if err != nil || !reflect.DeepEqual(repeated, got) {
		t.Fatalf("repeated suggestions = (%+v, %v), want byte-identical deterministic result", repeated, err)
	}

	tampered := got
	tampered.Receipt = append([]byte(nil), got.Receipt...)
	tampered.Receipt[len(tampered.Receipt)-2] ^= 1
	if err := validateRelatedKnowledgeSuggestionResult(binding, tampered); err == nil {
		t.Fatal("tampered suggestion receipt passed hash validation")
	}
}

func TestOwnerJSONLGraphSuggestRelatedMatchesLeanNotationAndSuppressesGenericTypes(t *testing.T) {
	query := "theorem target : ∀ (a b c : Nat), a ≤ b → b ≤ c → a ≤ c"
	related := "theorem nat_le_trans : ∀ (a b c : Nat), a ≤ b → b ≤ c → a ≤ c"
	genericOnly := "theorem nat_add_zero : ∀ (n : Nat), n + 0 = n"
	graph := &OwnerJSONLGraph{
		manifestSHA256: testDigest('a'), indexSHA256: testDigest('b'),
		normalizerScriptSHA256: testDigest('c'), normalizerBindingStatus: "SCRIPT_HASH_PINNED",
		byCaseID: map[string]ownerGraphRow{
			"mathcase:related-le": relatedSuggestionTestRow("mathcase:related-le", related, "PASSED_LOCAL_CHECK", "YES", "NOT_PROMOTED", '1'),
			"mathcase:generic":    relatedSuggestionTestRow("mathcase:generic", genericOnly, "PASSED_LOCAL_CHECK", "YES", "NOT_PROMOTED", '2'),
		},
	}
	binding := CaseBinding{
		ProblemID: "nat-le-chain-target", StatementSHA256: testDigest('d'),
		LeanStatementSHA256: sha256Hex([]byte(query)), CatalogSnapshotSHA256: testDigest('e'),
	}
	got, err := graph.SuggestRelated(context.Background(), binding, query, 5)
	if err != nil {
		t.Fatalf("SuggestRelated() error = %v", err)
	}
	if got.MatchCount != 1 || !reflect.DeepEqual(got.CandidateCaseIDs, []string{"mathcase:related-le"}) {
		t.Fatalf("notation-aware suggestions = %v; want the ≤ lemma and no Nat-only candidate", got.CandidateCaseIDs)
	}
	var receipt RelatedKnowledgeSuggestionReceipt
	if err := json.Unmarshal(got.Receipt, &receipt); err != nil {
		t.Fatalf("decode suggestion receipt: %v", err)
	}
	if !containsRelatedToken(receipt.Candidates[0].MatchedIdentifiers, "le") ||
		containsRelatedToken(receipt.Candidates[0].MatchedIdentifiers, "nat") {
		t.Fatalf("matched features include no normalized inequality token or include a generic type token: %+v", receipt.Candidates[0].MatchedIdentifiers)
	}
}

func TestLeanIdentifierTokensSplitsUnderscoreNamesForCrossSurfaceMatching(t *testing.T) {
	got := leanIdentifierTokens("theorem target : ∀ n : Nat, collatz_iterate n")
	if !containsRelatedToken(got, "collatz") || !containsRelatedToken(got, "iterate") || containsRelatedToken(got, "nat") {
		t.Fatalf("Lean identifier tokens = %v; want underscore parts and generic type suppression", got)
	}
}

func TestRelatedSuggestionValidatorKeepsLegacyMethodReceiptsReadable(t *testing.T) {
	query := "theorem target : Nat.Prime p → p ∣ n"
	graph := &OwnerJSONLGraph{
		manifestSHA256: testDigest('a'), indexSHA256: testDigest('b'),
		normalizerScriptSHA256: testDigest('c'), normalizerBindingStatus: "SCRIPT_HASH_PINNED",
		byCaseID: map[string]ownerGraphRow{
			"mathcase:legacy-related": relatedSuggestionTestRow("mathcase:legacy-related", "theorem prior : Nat.Prime p → p ∣ n", "PASSED_LOCAL_CHECK", "YES", "NOT_PROMOTED", '1'),
		},
	}
	binding := CaseBinding{
		ProblemID: "legacy-target", StatementSHA256: testDigest('d'),
		LeanStatementSHA256: sha256Hex([]byte(query)), CatalogSnapshotSHA256: testDigest('e'),
	}
	result, err := graph.SuggestRelated(context.Background(), binding, query, 5)
	if err != nil || result.MatchCount != 1 {
		t.Fatalf("SuggestRelated() = (%+v, %v), want one candidate", result, err)
	}
	var receipt RelatedKnowledgeSuggestionReceipt
	if err := json.Unmarshal(result.Receipt, &receipt); err != nil {
		t.Fatal(err)
	}
	receipt.Method = relatedSuggestionMethodLegacy
	legacyBytes, err := json.Marshal(receipt)
	if err != nil {
		t.Fatal(err)
	}
	legacy := RelatedKnowledgeSuggestionResult{
		ReceiptSHA256: sha256Hex(legacyBytes), Receipt: legacyBytes,
		CandidateCaseIDs: append([]string(nil), result.CandidateCaseIDs...), MatchCount: result.MatchCount,
	}
	if err := validateRelatedKnowledgeSuggestionResult(binding, legacy); err != nil {
		t.Fatalf("legacy method receipt rejected: %v", err)
	}
}

func TestRelatedSuggestionValidatorRejectsAmbiguousOrNoncanonicalReceiptJSON(t *testing.T) {
	query := "theorem target : Nat.Prime p → p ∣ n"
	graph := &OwnerJSONLGraph{
		manifestSHA256: testDigest('a'), indexSHA256: testDigest('b'),
		normalizerScriptSHA256: testDigest('c'), normalizerBindingStatus: "SCRIPT_HASH_PINNED",
		byCaseID: map[string]ownerGraphRow{
			"mathcase:related": relatedSuggestionTestRow("mathcase:related", "theorem prior : Nat.Prime p → p ∣ n", "PASSED_LOCAL_CHECK", "YES", "NOT_PROMOTED", '1'),
		},
	}
	binding := CaseBinding{
		ProblemID: "strict-related-target", StatementSHA256: testDigest('d'),
		LeanStatementSHA256: sha256Hex([]byte(query)), CatalogSnapshotSHA256: testDigest('e'),
	}
	result, err := graph.SuggestRelated(context.Background(), binding, query, 5)
	if err != nil || result.MatchCount != 1 {
		t.Fatalf("SuggestRelated() = (%+v, %v), want one candidate", result, err)
	}
	duplicate := result
	needle := []byte(`"method":"WEIGHTED_LEAN_IDENTIFIER_AND_NOTATION_OVERLAP_V2"`)
	withDuplicate := bytes.Replace(result.Receipt, needle, []byte(`"method":"WEIGHTED_LEAN_IDENTIFIER_AND_NOTATION_OVERLAP_V2","method":"WEIGHTED_LEAN_IDENTIFIER_AND_NOTATION_OVERLAP_V2"`), 1)
	duplicate.Receipt = withDuplicate
	duplicate.ReceiptSHA256 = sha256Hex(withDuplicate)
	if err := validateRelatedKnowledgeSuggestionResult(binding, duplicate); err == nil {
		t.Fatal("related suggestion receipt with duplicate JSON fields passed validation")
	}
	spaced := result
	spaced.Receipt = append(append([]byte(nil), result.Receipt...), ' ')
	spaced.ReceiptSHA256 = sha256Hex(spaced.Receipt)
	if err := validateRelatedKnowledgeSuggestionResult(binding, spaced); err == nil {
		t.Fatal("noncanonical related suggestion receipt bytes passed validation")
	}
}

func containsRelatedToken(tokens []string, wanted string) bool {
	for _, token := range tokens {
		if token == wanted {
			return true
		}
	}
	return false
}

func TestOwnerJSONLGraphSuggestRelatedBindsQueryAndBounds(t *testing.T) {
	query := "theorem target : Nat.Prime p"
	graph := &OwnerJSONLGraph{
		manifestSHA256: testDigest('a'), indexSHA256: testDigest('b'),
		normalizerScriptSHA256: testDigest('c'), normalizerBindingStatus: "SCRIPT_HASH_PINNED",
		byCaseID: map[string]ownerGraphRow{},
	}
	binding := CaseBinding{
		ProblemID: "related-target", StatementSHA256: testDigest('d'),
		LeanStatementSHA256: sha256Hex([]byte(query)), CatalogSnapshotSHA256: testDigest('e'),
	}
	if _, err := graph.SuggestRelated(context.Background(), binding, query+" ", 1); err == nil {
		t.Fatal("SuggestRelated accepted statement bytes different from the bound Lean digest")
	}
	if _, err := graph.SuggestRelated(context.Background(), binding, query, 0); err == nil {
		t.Fatal("SuggestRelated accepted a zero result limit")
	}
	if _, err := graph.SuggestRelated(context.Background(), binding, query, maxRelatedSuggestionCandidates+1); err == nil {
		t.Fatal("SuggestRelated accepted a limit above its bound")
	}
	cancelled, cancel := context.WithCancel(context.Background())
	cancel()
	if _, err := graph.SuggestRelated(cancelled, binding, query, 1); err == nil {
		t.Fatal("SuggestRelated ignored a cancelled context")
	}
	if _, err := graph.SuggestRelated(context.Background(), binding, "theorem target : True", 1); err == nil {
		t.Fatal("SuggestRelated accepted a query with no indexable identifiers")
	}
}

func relatedSuggestionTestRow(caseID, statement, leanStatus, m0Status, m4Status string, receiptByte byte) ownerGraphRow {
	row := ownerGraphRow{
		CaseID: caseID, LeanStatementExact: statement, StatementSHA256: sha256Hex([]byte(statement)),
		GraphRowSHA256: testDigest('9'), LeanStatus: leanStatus, Axioms: []string{"Quot.sound", "propext"},
		M0Status: m0Status, M4Status: m4Status, NoveltyStatus: "NOT_REVIEWED",
	}
	if receiptByte != 0 {
		row.ReceiptSHA256 = testDigest(receiptByte)
		row.SourceHashes = []string{testDigest('f')}
	}
	return row
}
