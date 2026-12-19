package researchctl

import (
	"context"
	"encoding/json"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestLongFormResultOverlaySupportsExactAndRelatedSearchReferenceOnly(t *testing.T) {
	graphRoot, graphPin := writeOwnerGraphFixture(t, "theorem owner_base : True", false)
	graph, err := OpenOwnerJSONLGraph(graphRoot, graphPin)
	if err != nil {
		t.Fatal(err)
	}
	caseRoot, overlayRoot, overlayPin, card := writeOwnerLongFormResultOverlayFixture(t, graphRoot, graphPin)
	if err := graph.AttachLongFormResultOverlay(caseRoot, overlayRoot, overlayPin); err != nil {
		t.Fatalf("AttachLongFormResultOverlay() error = %v", err)
	}
	if graph.longFormResultOverlayManifestSHA256 != overlayPin || !validSHA256(graph.longFormResultOverlayRecordsSHA256) {
		t.Fatalf("long-form overlay bindings were not attached: %+v", graph)
	}

	binding := CaseBinding{
		ProblemID: "m20-composed-target", StatementSHA256: testDigest('a'),
		LeanStatementSHA256: card.LeanStatementSHA256, CatalogSnapshotSHA256: testDigest('c'),
	}
	result, err := graph.Search(context.Background(), binding)
	if err != nil {
		t.Fatalf("exact long-form graph search: %v", err)
	}
	if result.MatchCount != 1 || result.MatchedCaseIDs[0] != card.CaseID ||
		result.LongFormResultOverlayManifestSHA256 != overlayPin ||
		result.LongFormResultOverlayRecordsSHA256 != graph.longFormResultOverlayRecordsSHA256 {
		t.Fatalf("exact result did not include the long-form reference and its overlay pins: %+v", result)
	}
	var searchReceipt KnowledgeSearchReceipt
	if err := decodeKnowledgeSearchReceipt(result.SearchReceipt, &searchReceipt); err != nil {
		t.Fatal(err)
	}
	if searchReceipt.LongFormResultOverlayManifestSHA256 != overlayPin {
		t.Fatalf("search receipt omitted the overlay pin: %+v", searchReceipt)
	}
	var contextReceipt KnowledgeGraphContextReceipt
	if err := decodeKnowledgeGraphContextReceipt(result.GraphContext, &contextReceipt); err != nil {
		t.Fatal(err)
	}
	if len(contextReceipt.Records) != 1 || contextReceipt.Records[0].RecordKind != "LONG_FORM_LEAN_RESULT_REFERENCE" ||
		contextReceipt.Records[0].LeanStatementExact != "" ||
		contextReceipt.Records[0].ResultOverlayManifestSHA256 != overlayPin ||
		contextReceipt.Records[0].ProofUseDisposition != relatedSuggestionProofUseDisposition {
		t.Fatalf("long-form exact result was not kept as a bounded reference-only record: %+v", contextReceipt)
	}
	if err := validateKnowledgeSearchResult(binding, result); err != nil {
		t.Fatalf("validate exact long-form search result: %v", err)
	}
	store, err := NewStore(filepath.Join(t.TempDir(), "evidence"))
	if err != nil {
		t.Fatal(err)
	}
	caseRecord, _, err := store.Create(context.Background(), binding, testTime(1))
	if err != nil {
		t.Fatal(err)
	}
	caseRecord, err = caseRecord.ReviewM0(ReviewYes, "human-test", binding.StatementSHA256, testTime(2))
	if err != nil {
		t.Fatal(err)
	}
	caseRecord, _, err = caseRecord.SearchKnowledge(context.Background(), graph, testTime(3))
	if err != nil {
		t.Fatalf("record long-form result search: %v", err)
	}
	plan, err := BuildControllerPlan(caseRecord, OfflineControllerPolicy())
	if err != nil {
		t.Fatalf("build controller plan from long-form result search: %v", err)
	}
	if plan.KnowledgeSearch == nil || len(plan.KnowledgeSearch.GraphRecords) != 1 ||
		plan.KnowledgeSearch.LongFormResultOverlayManifestSHA256 != overlayPin ||
		plan.KnowledgeSearch.LongFormResultOverlayRecordsSHA256 != graph.longFormResultOverlayRecordsSHA256 ||
		plan.CanStartProofAttempt || plan.CaseStatus.M4 != "UNASSESSED" {
		t.Fatalf("controller plan lost the bounded result reference or changed a proof gate: %+v", plan)
	}

	query := "theorem collatz_target : ∀ n : Nat, collatz_iterate n"
	relatedBinding := CaseBinding{
		ProblemID: "collatz-related-query", StatementSHA256: testDigest('d'),
		LeanStatementSHA256: sha256Hex([]byte(query)), CatalogSnapshotSHA256: testDigest('e'),
	}
	suggestions, err := graph.SuggestRelated(context.Background(), relatedBinding, query, 10)
	if err != nil {
		t.Fatalf("SuggestRelated() with long-form overlay: %v", err)
	}
	if suggestions.MatchCount != 1 || suggestions.CandidateCaseIDs[0] != card.CaseID {
		t.Fatalf("related result suggestions = %+v; want the M20 composition reference", suggestions)
	}
	var suggestionReceipt RelatedKnowledgeSuggestionReceipt
	if err := json.Unmarshal(suggestions.Receipt, &suggestionReceipt); err != nil {
		t.Fatal(err)
	}
	candidate := suggestionReceipt.Candidates[0]
	if suggestionReceipt.ResultOverlayManifestSHA256 != overlayPin ||
		candidate.RecordKind != "LONG_FORM_LEAN_RESULT_REFERENCE" || candidate.ResultOverlayManifestSHA256 != overlayPin ||
		candidate.OverlayRecordSHA256 == "" || candidate.StatementSourcePath != card.StatementSourcePath ||
		candidate.ClaimLimit != card.ClaimLimit || suggestionReceipt.ProofUseDisposition != relatedSuggestionProofUseDisposition ||
		suggestionReceipt.StatementTextIncluded || strings.Contains(string(suggestions.Receipt), "lean_statement_exact") ||
		strings.Contains(string(suggestions.Receipt), "all_scanned_m20_families_descend_composed_v1 :") {
		t.Fatalf("related suggestion exposed proof text or lost its bounded reference/status: %+v", suggestionReceipt)
	}
	if err := validateRelatedKnowledgeSuggestionResult(relatedBinding, suggestions); err != nil {
		t.Fatalf("validate long-form suggestion receipt: %v", err)
	}
}

func TestLongFormResultOverlayRejectsEvidenceDriftAndManifestMismatch(t *testing.T) {
	graphRoot, graphPin := writeOwnerGraphFixture(t, "theorem owner_base : True", false)
	caseRoot, overlayRoot, overlayPin, card := writeOwnerLongFormResultOverlayFixture(t, graphRoot, graphPin)
	graph, err := OpenOwnerJSONLGraph(graphRoot, graphPin)
	if err != nil {
		t.Fatal(err)
	}
	if err := graph.AttachLongFormResultOverlay(caseRoot, overlayRoot, testDigest('f')); err == nil {
		t.Fatal("long-form overlay opened with an incorrect independent manifest pin")
	}
	statementPath := filepath.Join(caseRoot, filepath.FromSlash(card.StatementSourcePath))
	statement, err := os.ReadFile(statementPath)
	if err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(statementPath, append(statement, []byte("-- drift\n")...), 0o600); err != nil {
		t.Fatal(err)
	}
	if err := graph.AttachLongFormResultOverlay(caseRoot, overlayRoot, overlayPin); err == nil {
		t.Fatal("long-form overlay opened after the referenced theorem source changed")
	}
	if len(graph.longFormResultCards) != 0 || graph.longFormResultOverlayManifestSHA256 != "" {
		t.Fatal("failed overlay attachment partially mutated the graph")
	}

	caseRoot2, overlayRoot2, overlayPin2, _ := writeOwnerLongFormResultOverlayFixture(t, graphRoot, graphPin)
	failedDiagnostic := filepath.Join(caseRoot2, "repo", "research", "collatz", "m20", "evidence", "m20", "failed-attempts", "compile-smoke-attempt1", "docker-stderr-smoke.txt")
	diagnosticBytes, err := os.ReadFile(failedDiagnostic)
	if err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(failedDiagnostic, append(diagnosticBytes, []byte("-- drift\n")...), 0o600); err != nil {
		t.Fatal(err)
	}
	graph2, err := OpenOwnerJSONLGraph(graphRoot, graphPin)
	if err != nil {
		t.Fatal(err)
	}
	if err := graph2.AttachLongFormResultOverlay(caseRoot2, overlayRoot2, overlayPin2); err == nil {
		t.Fatal("long-form overlay opened after a preserved historical failure diagnostic changed")
	}
	if len(graph2.longFormResultCards) != 0 || graph2.longFormResultOverlayManifestSHA256 != "" {
		t.Fatal("failed historical-evidence validation partially mutated the graph")
	}
}

func TestOpenOwnerLongFormResultOverlayStagedCandidateWhenConfigured(t *testing.T) {
	graphRoot := os.Getenv("MATHCASE_OWNER_LONG_FORM_GRAPH_DIR")
	graphPin := os.Getenv("MATHCASE_OWNER_LONG_FORM_GRAPH_MANIFEST_SHA256")
	caseRoot := os.Getenv("MATHCASE_OWNER_LONG_FORM_CASE_ROOT")
	overlayRoot := os.Getenv("MATHCASE_OWNER_LONG_FORM_OVERLAY_DIR")
	overlayPin := os.Getenv("MATHCASE_OWNER_LONG_FORM_OVERLAY_MANIFEST_SHA256")
	if graphRoot == "" || graphPin == "" || caseRoot == "" || overlayRoot == "" || overlayPin == "" {
		t.Skip("set owner long-form graph, case-root, overlay, and independent manifest pins to run the stored-candidate smoke")
	}
	graph, err := OpenOwnerJSONLGraphAllowLegacyNormalizerUnboundWithLongFormResultOverlay(
		graphRoot, graphPin, caseRoot, overlayRoot, overlayPin,
	)
	if err != nil {
		t.Fatalf("open staged owner graph and long-form result overlay: %v", err)
	}
	if graph.normalizerBindingStatus != "LEGACY_NORMALIZER_HASH_UNBOUND" || graph.normalizerScriptSHA256 != "" {
		t.Fatalf("legacy normalizer status changed while attaching the overlay: status=%q sha=%q", graph.normalizerBindingStatus, graph.normalizerScriptSHA256)
	}
	cards, err := parseOwnerLongFormResultCards(mustReadOverlayRecords(t, overlayRoot), caseRoot)
	if err != nil || len(cards) != 1 {
		t.Fatalf("read staged long-form result card: cards=%d err=%v", len(cards), err)
	}
	card := cards[0].card
	binding := CaseBinding{
		ProblemID: "staged-m20-long-form-overlay-smoke", StatementSHA256: testDigest('e'),
		LeanStatementSHA256: card.LeanStatementSHA256, CatalogSnapshotSHA256: testDigest('f'),
	}
	result, err := graph.Search(context.Background(), binding)
	if err != nil || result.MatchCount != 1 || result.MatchedCaseIDs[0] != card.CaseID ||
		result.LongFormResultOverlayManifestSHA256 != overlayPin || !validSHA256(result.GraphContextSHA256) {
		t.Fatalf("staged M20 exact reference search = (%+v, %v)", result, err)
	}
	var contextReceipt KnowledgeGraphContextReceipt
	if err := decodeKnowledgeGraphContextReceipt(result.GraphContext, &contextReceipt); err != nil {
		t.Fatal(err)
	}
	if len(contextReceipt.Records) != 1 || contextReceipt.Records[0].RecordKind != "LONG_FORM_LEAN_RESULT_REFERENCE" ||
		contextReceipt.Records[0].LeanStatementExact != "" || contextReceipt.Records[0].M0Status != string(ReviewYes) ||
		contextReceipt.Records[0].M4Status != "NOT_PROMOTED" || contextReceipt.NormalizerBindingStatus != "LEGACY_NORMALIZER_HASH_UNBOUND" {
		t.Fatalf("staged result context lost its reference-only or legacy status: %+v", contextReceipt)
	}

	store, err := NewStore(filepath.Join(t.TempDir(), "owner-local-smoke-evidence"))
	if err != nil {
		t.Fatal(err)
	}
	caseRecord, _, err := store.Create(context.Background(), binding, testTime(1))
	if err != nil {
		t.Fatal(err)
	}
	caseRecord, err = caseRecord.ReviewM0(ReviewYes, "owner-local-smoke-human", binding.StatementSHA256, testTime(2))
	if err != nil {
		t.Fatal(err)
	}
	caseRecord, _, err = caseRecord.SearchKnowledge(context.Background(), graph, testTime(3))
	if err != nil {
		t.Fatal(err)
	}
	plan, err := BuildControllerPlan(caseRecord, OfflineControllerPolicy())
	if err != nil {
		t.Fatal(err)
	}
	if plan.KnowledgeSearch == nil || plan.KnowledgeSearch.LongFormResultOverlayManifestSHA256 != overlayPin ||
		plan.KnowledgeSearch.LongFormResultOverlayRecordsSHA256 != graph.longFormResultOverlayRecordsSHA256 ||
		plan.CanStartProofAttempt || plan.CaseStatus.M4 != "UNASSESSED" {
		t.Fatalf("staged controller plan lost overlay pins or changed proof gates: %+v", plan)
	}

	query := "Collatz"
	relatedBinding := CaseBinding{
		ProblemID: "staged-m20-long-form-related-query", StatementSHA256: testDigest('d'),
		LeanStatementSHA256: sha256Hex([]byte(query)), CatalogSnapshotSHA256: testDigest('c'),
	}
	suggestions, err := graph.SuggestRelated(context.Background(), relatedBinding, query, 10)
	if err != nil {
		t.Fatalf("staged related-result suggestion: %v", err)
	}
	var suggestionReceipt RelatedKnowledgeSuggestionReceipt
	if err := json.Unmarshal(suggestions.Receipt, &suggestionReceipt); err != nil {
		t.Fatal(err)
	}
	if suggestions.MatchCount != 1 || suggestions.CandidateCaseIDs[0] != card.CaseID ||
		suggestionReceipt.ResultOverlayManifestSHA256 != overlayPin ||
		suggestionReceipt.ProofUseDisposition != relatedSuggestionProofUseDisposition ||
		suggestionReceipt.StatementTextIncluded {
		t.Fatalf("staged M20 related result lost its reference-only boundary: %+v", suggestionReceipt)
	}
}

func mustReadOverlayRecords(t *testing.T, overlayRoot string) []byte {
	t.Helper()
	data, err := os.ReadFile(filepath.Join(overlayRoot, "result-records.jsonl"))
	if err != nil {
		t.Fatal(err)
	}
	return data
}

func writeOwnerLongFormResultOverlayFixture(t *testing.T, graphRoot, graphPin string) (caseRoot, overlayRoot, overlayPin string, card ownerLongFormResultCard) {
	t.Helper()
	caseRoot = t.TempDir()
	files := make(map[string][]byte)
	write := func(path string, data []byte) {
		t.Helper()
		full := filepath.Join(caseRoot, filepath.FromSlash(path))
		if err := os.MkdirAll(filepath.Dir(full), 0o700); err != nil {
			t.Fatal(err)
		}
		if err := os.WriteFile(full, data, 0o600); err != nil {
			t.Fatal(err)
		}
		files[path] = append([]byte(nil), data...)
	}
	const (
		statementPath          = "repo/research/collatz/m20/composition-v1/generated/M20CompositionAllFamiliesV1.lean"
		targetPath             = "repo/research/collatz/m20/lean/M20AllFamilies.lean"
		receiptPath            = "repo/research/collatz/m20/composition-v1/run-1/compile-receipts.tsv"
		artifactPath           = "repo/research/collatz/m20/composition-v1/run-1/oleans/M20CompositionAllFamiliesV1.olean"
		packetPath             = "repo/research/collatz/pinned-replay/2026-11-13-m15-m20/m20-aggregate-m0-packet.md"
		m0Path                 = "repo/research/collatz/m20/composition-v1/owner-m0-review.json"
		packagePath            = "repo/research/collatz/m20/package-manifest.json"
		failedPath             = "repo/research/collatz/m20/evidence/m20/failed-attempts/failed-attempts-manifest.json"
		stopPath               = "repo/research/collatz/m20/evidence/m20/failed-attempts/aggregate-memory-cap/aggregate-stop.json"
		batchPath              = "repo/research/collatz/m20/evidence/m20/failed-attempts/aggregate-memory-cap/docker-batch-receipt.json"
		attempt1ReceiptPath    = "repo/research/collatz/m20/evidence/m20/failed-attempts/compile-smoke-attempt1/smoke-runner-receipt.json"
		attempt1DiagnosticPath = "repo/research/collatz/m20/evidence/m20/failed-attempts/compile-smoke-attempt1/docker-stderr-smoke.txt"
		attempt2ReceiptPath    = "repo/research/collatz/m20/evidence/m20/failed-attempts/compile-smoke-attempt2/smoke-runner-receipt.json"
		attempt2DiagnosticPath = "repo/research/collatz/m20/evidence/m20/failed-attempts/compile-smoke-attempt2/docker-stderr-smoke.txt"
		attempt3DiagnosticPath = "repo/research/collatz/m20/evidence/m20/failed-attempts/aggregate-memory-cap/docker-output-remaining.txt"
		summaryPath            = "repo/research/collatz/m20/composition-v1/summary.json"
		auditPath              = "owner-local/math-analysis/m20-composition-readonly-audit-2026-11-16-r1/verification.json"
		runPath                = "repo/research/collatz/m20/composition-v1/run-manifest.json"
		runChecksumPath        = "repo/research/collatz/m20/composition-v1/run-manifest.sha256"
	)
	generated := []byte("theorem all_scanned_m20_families_descend_composed_v1 : ∀ (n : Nat), n = n := by rfl\n")
	target := []byte("theorem all_scanned_m20_families_descend : ∀ (n : Nat), n = n := by rfl\n")
	statementType, err := extractLeanTheoremType(generated, "CollatzM20CompositionV1.all_scanned_m20_families_descend_composed_v1")
	if err != nil {
		t.Fatal(err)
	}
	write(statementPath, generated)
	write(targetPath, target)
	write(artifactPath, []byte("synthetic olean bytes"))
	write(packetPath, []byte("synthetic human-reviewed M0 packet\n"))
	statementSourceSHA := sha256Hex(generated)
	targetSourceSHA := sha256Hex(target)
	statementSHA := sha256Hex(statementType)
	artifactSHA := sha256Hex(files[artifactPath])
	packetSHA := sha256Hex(files[packetPath])
	batchBytes := []byte("synthetic preserved failed aggregate batch receipt\n")
	batchSHA := sha256Hex(batchBytes)
	write(batchPath, batchBytes)
	attempt1Receipt := []byte("synthetic attempt 1 failure receipt\n")
	attempt1Diagnostic := []byte("synthetic attempt 1 diagnostic\n")
	attempt2Receipt := []byte("synthetic attempt 2 failure receipt\n")
	attempt2Diagnostic := []byte("synthetic attempt 2 diagnostic\n")
	attempt3Diagnostic := []byte("synthetic aggregate stop diagnostic\n")
	write(attempt1ReceiptPath, attempt1Receipt)
	write(attempt1DiagnosticPath, attempt1Diagnostic)
	write(attempt2ReceiptPath, attempt2Receipt)
	write(attempt2DiagnosticPath, attempt2Diagnostic)
	write(attempt3DiagnosticPath, attempt3Diagnostic)
	stopObject := map[string]any{
		"schema":               "mathcase-m20-aggregate-resource-stop-v1",
		"batch_receipt_path":   "evidence/m20/failed-attempts/aggregate-memory-cap/docker-batch-receipt.json",
		"batch_receipt_sha256": batchSHA, "exit_code": 137, "raw_receipt_exit_code": 137,
		"memory_limit_bytes": int64(2147483648), "oom_killed": false, "raw_receipt_oom_killed": false,
		"operator_stopped": true,
	}
	stopBytes, err := json.Marshal(stopObject)
	if err != nil {
		t.Fatal(err)
	}
	stopBytes = append(stopBytes, '\n')
	write(stopPath, stopBytes)
	stopSHA := sha256Hex(stopBytes)
	failedManifest := map[string]any{
		"schema": "collatz-m20-failed-attempts-manifest-v1", "qualified_proof_failures": 0,
		"attempts": []any{
			map[string]any{"attempt": "compile-smoke-attempt1", "diagnostic_capture_status": "captured", "diagnostic_path": "evidence/m20/failed-attempts/compile-smoke-attempt1/docker-stderr-smoke.txt", "exit_code": 1, "failure": "unsupported sh subcommand", "receipt_path": "evidence/m20/failed-attempts/compile-smoke-attempt1/smoke-runner-receipt.json"},
			map[string]any{"attempt": "compile-smoke-attempt2", "diagnostic_capture_status": "empty", "diagnostic_path": "evidence/m20/failed-attempts/compile-smoke-attempt2/docker-stderr-smoke.txt", "exit_code": 1, "failure": "module prefix unresolved", "receipt_path": "evidence/m20/failed-attempts/compile-smoke-attempt2/smoke-runner-receipt.json"},
			map[string]any{"attempt": "aggregate-memory-cap", "diagnostic_capture_status": "captured", "diagnostic_path": "evidence/m20/failed-attempts/aggregate-memory-cap/docker-output-remaining.txt", "exit_code": 137, "failure": "operator-stopped at 2 GiB before OOM", "receipt_path": "evidence/m20/failed-attempts/aggregate-memory-cap/aggregate-stop.json"},
		},
	}
	failedBytes, err := json.Marshal(failedManifest)
	if err != nil {
		t.Fatal(err)
	}
	failedBytes = append(failedBytes, '\n')
	write(failedPath, failedBytes)
	stopRelative := "evidence/m20/failed-attempts/aggregate-memory-cap/aggregate-stop.json"
	batchRelative := "evidence/m20/failed-attempts/aggregate-memory-cap/docker-batch-receipt.json"
	failedManifestRelative := "evidence/m20/failed-attempts/failed-attempts-manifest.json"
	packageManifest := map[string]any{
		"failed_attempts_manifest":  "evidence/m20/failed-attempts/failed-attempts-manifest.json",
		"aggregate_attempt_receipt": stopRelative,
		"files": []any{
			map[string]any{"path": failedManifestRelative, "sha256": sha256Hex(failedBytes)},
			map[string]any{"path": stopRelative, "sha256": stopSHA},
			map[string]any{"path": batchRelative, "sha256": batchSHA},
			map[string]any{"path": strings.TrimPrefix(attempt1ReceiptPath, "repo/research/collatz/m20/"), "sha256": sha256Hex(attempt1Receipt)},
			map[string]any{"path": strings.TrimPrefix(attempt1DiagnosticPath, "repo/research/collatz/m20/"), "sha256": sha256Hex(attempt1Diagnostic)},
			map[string]any{"path": strings.TrimPrefix(attempt2ReceiptPath, "repo/research/collatz/m20/"), "sha256": sha256Hex(attempt2Receipt)},
			map[string]any{"path": strings.TrimPrefix(attempt2DiagnosticPath, "repo/research/collatz/m20/"), "sha256": sha256Hex(attempt2Diagnostic)},
			map[string]any{"path": strings.TrimPrefix(attempt3DiagnosticPath, "repo/research/collatz/m20/"), "sha256": sha256Hex(attempt3Diagnostic)},
		},
	}
	packageBytes, err := json.Marshal(packageManifest)
	if err != nil {
		t.Fatal(err)
	}
	packageBytes = append(packageBytes, '\n')
	write(packagePath, packageBytes)
	receipt := []byte("module\tsource_sha256\tolean_sha256\texit_code\nM20CompositionAllFamiliesV1\t" + statementSourceSHA + "\t" + artifactSHA + "\t0\n")
	write(receiptPath, receipt)
	runBytes := []byte("{\"schema\":\"synthetic-run-manifest\"}\n")
	runSHA := sha256Hex(runBytes)
	write(runPath, runBytes)
	write(runChecksumPath, []byte(runSHA+"  run-manifest.json\n"))
	m0 := map[string]any{
		"schema": "mathcase-owner-m0-review-record-v1", "decision": "YES",
		"gate_effect":   "M0 statement review only; no M4 or downstream status change.",
		"packet_sha256": packetSHA, "target_source_sha256": targetSourceSHA,
		"review_scope": "statement fidelity only",
	}
	m0Bytes, err := json.Marshal(m0)
	if err != nil {
		t.Fatal(err)
	}
	m0Bytes = append(m0Bytes, '\n')
	write(m0Path, m0Bytes)
	compiledSummary := map[string]any{
		"status":               "PASS_COMPOSED_AGGREGATE_CANDIDATE",
		"target_theorem":       "CollatzM20CompositionV1.all_scanned_m20_families_descend_composed_v1",
		"target_source_sha256": targetSourceSHA, "target_type_sha256": statementSHA,
		"families_composed": 2652, "intermediate_modules_compiled": 133,
		"final_axioms": []string{"propext", "Quot.sound"}, "sorryAx_reported": false,
		"final_olean_sha256": artifactSHA, "m0_packet_sha256": packetSHA,
		"historical_failure_receipt_sha256": batchSHA, "historical_stop_sha256": stopSHA,
		"gate_effect": "No M4 or downstream gate promotion.", "historical_failure_preserved": true,
	}
	summaryBytes, err := json.Marshal(compiledSummary)
	if err != nil {
		t.Fatal(err)
	}
	summaryBytes = append(summaryBytes, '\n')
	write(summaryPath, summaryBytes)
	verification := map[string]any{
		"schema": "mathcase-m20-composition-readonly-audit-v1", "status": "PASS_STORED_COMPOSITION_EVIDENCE_HASH_AUDIT",
		"no_lean_process_launched": true, "composition_manifest_files_checked": 151,
		"composition_manifest_files_matching": 151, "composition_receipt_rows": 134,
		"composition_receipt_rows_matching": 134, "m0_packet_sha256": packetSHA,
		"run_manifest_sha256": runSHA,
		"summary_sha256":      sha256Hex(summaryBytes), "final_olean_sha256": artifactSHA,
		"m4_promoted": false, "provider_calls": 0, "model_calls": 0, "search_calls": 0,
		"cost_usd": 0, "failures": []any{},
	}
	auditBytes, err := json.Marshal(verification)
	if err != nil {
		t.Fatal(err)
	}
	auditBytes = append(auditBytes, '\n')
	write(auditPath, auditBytes)

	evidenceFiles := make([]ownerResultEvidenceFile, 0, len(files))
	for path, data := range files {
		evidenceFiles = append(evidenceFiles, ownerResultEvidenceFile{Path: path, SHA256: sha256Hex(data)})
	}
	for i := 1; i < len(evidenceFiles); i++ {
		for j := i; j > 0 && evidenceFiles[j].Path < evidenceFiles[j-1].Path; j-- {
			evidenceFiles[j], evidenceFiles[j-1] = evidenceFiles[j-1], evidenceFiles[j]
		}
	}
	sourceHashes := sortedUniqueStrings([]string{targetSourceSHA, statementSourceSHA, artifactSHA})
	card = ownerLongFormResultCard{
		CaseID:              "mathcase:collatz:m20:all-scanned-families-descend-composed-v1",
		RecordKind:          "LONG_FORM_LEAN_RESULT_REFERENCE",
		EvidenceProfile:     "COLLATZ_M20_COMPOSITION_V1",
		Title:               "Finite composition of 2,652 scanned Collatz affine descent families",
		Summary:             "A stored pinned Lean composition combines 133 intermediate modules and 2,652 exact finite affine descent statements.",
		Topics:              []string{"affine", "collatz", "residue"},
		LeanTheoremName:     "CollatzM20CompositionV1.all_scanned_m20_families_descend_composed_v1",
		LeanStatementSHA256: statementSHA, StatementSourcePath: statementPath, StatementSourceSHA256: statementSourceSHA,
		M0TargetSourcePath: targetPath, LeanStatus: "PASSED_STORED_RECEIPT_RECHECK",
		Axioms: []string{"Quot.sound", "propext"}, ReceiptPath: receiptPath, ReceiptSHA256: sha256Hex(receipt),
		CompiledArtifactSHA256: artifactSHA, CompiledArtifactPath: artifactPath, SourceHashes: sourceHashes,
		M0Status: "YES", M0PacketPath: packetPath, M0PacketSHA256: packetSHA, M0RecordPath: m0Path,
		M0RecordSHA256: sha256Hex(m0Bytes), M4Status: "NOT_PROMOTED", NoveltyStatus: "NOT_CLAIMED",
		RunManifestPath: runPath, RunManifestSHA256: runSHA, RunManifestChecksumPath: runChecksumPath,
		PackageManifestPath: packagePath, PackageManifestSHA256: sha256Hex(packageBytes),
		FailedAttemptsPath: failedPath, FailedAttemptsSHA256: sha256Hex(failedBytes),
		HistoricalStopPath: stopPath, HistoricalStopSHA256: stopSHA,
		HistoricalReceiptPath: batchPath, HistoricalReceiptSHA256: batchSHA,
		ClaimLimit:  "Only the exact 2,652 listed affine descent statements; not global Collatz convergence, complete residue coverage, novelty, or M4 evidence.",
		SummaryPath: summaryPath, SummarySHA256: sha256Hex(summaryBytes), AuditPath: auditPath,
		AuditSHA256: sha256Hex(auditBytes), EvidenceFiles: evidenceFiles,
	}
	rowBytes, err := json.Marshal(card)
	if err != nil {
		t.Fatal(err)
	}
	rowBytes = append(rowBytes, '\n')
	overlayRoot = t.TempDir()
	if err := os.WriteFile(filepath.Join(overlayRoot, "result-records.jsonl"), rowBytes, 0o600); err != nil {
		t.Fatal(err)
	}
	manifest := ownerResultOverlayManifest{
		Schema: ownerResultOverlaySchema, Status: ownerResultOverlayStatus,
		CreatedAtLocal: "2026-11-16T10:00:00-05:00", BuilderSHA256: testDigest('b'),
		BaseGraphManifestSHA256: graphPin, BaseGraphIndexSHA256: graphIndexSHA256(t, graphRoot),
		RecordCount: 1, RecordsPath: "result-records.jsonl", RecordsSHA256: sha256Hex(rowBytes),
		M4Promotions: 0, ExternalCalls: 0, CostUSD: 0, PublicExport: false,
	}
	manifestBytes, err := json.MarshalIndent(manifest, "", "  ")
	if err != nil {
		t.Fatal(err)
	}
	manifestBytes = append(manifestBytes, '\n')
	if err := os.WriteFile(filepath.Join(overlayRoot, "manifest.json"), manifestBytes, 0o600); err != nil {
		t.Fatal(err)
	}
	overlayPin = sha256Hex(manifestBytes)
	if err := os.WriteFile(filepath.Join(overlayRoot, "manifest.sha256"), []byte(overlayPin+"  manifest.json\n"), 0o600); err != nil {
		t.Fatal(err)
	}
	return caseRoot, overlayRoot, overlayPin, card
}

func graphIndexSHA256(t *testing.T, graphRoot string) string {
	t.Helper()
	data, err := os.ReadFile(filepath.Join(graphRoot, "manifest.json"))
	if err != nil {
		t.Fatal(err)
	}
	var manifest ownerGraphManifest
	if err := json.Unmarshal(data, &manifest); err != nil {
		t.Fatal(err)
	}
	return manifest.IndexSHA256
}
