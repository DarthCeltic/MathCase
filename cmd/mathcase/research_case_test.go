package main

import (
	"bytes"
	"crypto/sha256"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"os"
	"path/filepath"
	"strings"
	"testing"

	"github.com/DarthCeltic/MathCase/internal/catalog"
	"github.com/DarthCeltic/MathCase/internal/domain"
	"github.com/DarthCeltic/MathCase/internal/researchctl"
)

func TestResearchCaseCLIRecordsReviewAndExactGraphSearch(t *testing.T) {
	problem := domain.MathProblem{
		ID: "research-case-cli-test", Title: "Coprime divisor", Statement: "If a and b are coprime and a divides b, then a equals one.",
		LeanStatement: "theorem research_case_cli_test (a b : Nat) : Nat.Coprime a b → a ∣ b → a = 1",
		M0Status:      "UNASSESSED", SourceIDs: []string{"source-research-case-cli-test"},
	}
	problemBytes, err := json.Marshal(problem)
	if err != nil {
		t.Fatal(err)
	}
	snapshot := importedProofCatalog(t, problem, true, []catalog.SourceUse{catalog.UseLocalStorage, catalog.UseLocalComputation})
	snapshotBytes, err := json.Marshal(snapshot)
	if err != nil {
		t.Fatal(err)
	}
	root := t.TempDir()
	problemPath := filepath.Join(root, "problem.json")
	catalogPath := filepath.Join(root, "catalog.json")
	evidenceRoot := filepath.Join(root, "evidence")
	packetPath := filepath.Join(root, "m0-question.md")
	mismatchedPacketPath := filepath.Join(root, "m0-question-mismatched.md")
	for path, data := range map[string][]byte{
		problemPath: problemBytes, catalogPath: snapshotBytes,
		packetPath:           []byte("Exact M0 packet fixture for local CLI test.\n\n" + problem.Statement + "\n\n```lean\n" + problem.LeanStatement + "\n```\n"),
		mismatchedPacketPath: []byte("Mismatched statement for local CLI test.\n\n```lean\n" + problem.LeanStatement + "\n```\n"),
	} {
		if err := os.WriteFile(path, data, 0o600); err != nil {
			t.Fatal(err)
		}
	}

	created := runResearchCaseAndDecode(t, "create", "--problem", problemPath, "--catalog-snapshot", catalogPath, "--evidence-root", evidenceRoot)
	if created.Status.M0 != "UNASSESSED" || created.Status.M4 != "UNASSESSED" || created.Status.AttemptsStarted != 0 {
		t.Fatalf("research-case create status = %+v, want pending review, no attempts, and M4 unchanged", created.Status)
	}
	ownerGraphDir, ownerManifestSHA := writeOwnerResearchGraphFixture(t, problem.LeanStatement)
	var pendingSuggestionStdout, pendingSuggestionStderr bytes.Buffer
	if code := run([]string{"research-case", "suggest-related", "--evidence-root", evidenceRoot, "--case-id", created.CaseID,
		"--problem", problemPath, "--catalog-snapshot", catalogPath, "--graph-dir", ownerGraphDir,
		"--manifest-sha256", ownerManifestSHA}, &pendingSuggestionStdout, &pendingSuggestionStderr); code != 2 ||
		!strings.Contains(pendingSuggestionStderr.String(), "M0 YES") {
		t.Fatalf("unreviewed suggest-related exit=%d stdout=%q stderr=%q, want explicit M0 gate", code, pendingSuggestionStdout.String(), pendingSuggestionStderr.String())
	}
	pendingAfterSuggestion := runResearchCaseAndDecode(t, "status", "--evidence-root", evidenceRoot, "--case-id", created.CaseID)
	if pendingAfterSuggestion.Status.M0 != "UNASSESSED" || pendingAfterSuggestion.Status.M4 != "UNASSESSED" || pendingAfterSuggestion.Status.AttemptsStarted != 0 {
		t.Fatalf("status after blocked suggestion = %+v, want unchanged gates and no attempts", pendingAfterSuggestion.Status)
	}
	var mismatchStdout, mismatchStderr bytes.Buffer
	if code := run([]string{"research-case", "review", "--evidence-root", evidenceRoot, "--case-id", created.CaseID,
		"--problem", problemPath, "--catalog-snapshot", catalogPath, "--decision", "YES", "--reviewer-id", "human-reviewer", "--m0-packet", mismatchedPacketPath}, &mismatchStdout, &mismatchStderr); code != 2 {
		t.Fatalf("research-case review with a mismatched packet exit=%d stdout=%q stderr=%q, want exit 2", code, mismatchStdout.String(), mismatchStderr.String())
	}
	if !strings.Contains(mismatchStderr.String(), "exact informal and Lean statements") {
		t.Fatalf("research-case review mismatch error = %q, want exact statement binding error", mismatchStderr.String())
	}
	pending := runResearchCaseAndDecode(t, "status", "--evidence-root", evidenceRoot, "--case-id", created.CaseID)
	if pending.Status.M0 != "UNASSESSED" || pending.Status.AttemptsStarted != 0 || pending.Status.M4 != "UNASSESSED" {
		t.Fatalf("research-case status after mismatched review = %+v, want unchanged M0/M4 and no attempts", pending.Status)
	}
	reviewed := runResearchCaseAndDecode(t, "review", "--evidence-root", evidenceRoot, "--case-id", created.CaseID,
		"--problem", problemPath, "--catalog-snapshot", catalogPath,
		"--decision", "YES", "--reviewer-id", "human-reviewer", "--m0-packet", packetPath)
	if reviewed.Status.M0 != "YES" || reviewed.Status.M4 != "UNASSESSED" {
		t.Fatalf("research-case review status = %+v, want only M0 recorded and M4 unchanged", reviewed.Status)
	}

	graphDir, graphManifestSHA := writeResearchGraphFixture(t, problem.LeanStatement)
	searched := runResearchCaseAndDecode(t, "search", "--evidence-root", evidenceRoot, "--case-id", created.CaseID,
		"--graph-scope", "public", "--graph-dir", graphDir, "--manifest-sha256", graphManifestSHA)
	if searched.Search == nil || searched.Search.GraphScope != "PUBLIC_SAFE_PARTIAL_SLICE" || searched.Search.MatchCount != 1 ||
		len(searched.Search.MatchedCaseIDs) != 1 || searched.Search.MatchedCaseIDs[0] != "prior:known-result" ||
		!validCLIHash(searched.Search.SearchReceiptSHA256) || searched.Status.M4 != "UNASSESSED" {
		t.Fatalf("research-case search output = %+v, want one exact match and unchanged M4", searched)
	}
	ownerSearched := runResearchCaseAndDecode(t, "search", "--evidence-root", evidenceRoot, "--case-id", created.CaseID,
		"--graph-scope", "owner-local", "--graph-dir", ownerGraphDir, "--manifest-sha256", ownerManifestSHA)
	if ownerSearched.Search == nil || ownerSearched.Search.GraphScope != "OWNER_LOCAL_ONLY" || ownerSearched.Search.MatchCount != 1 ||
		len(ownerSearched.Search.MatchedCaseIDs) != 1 || ownerSearched.Search.MatchedCaseIDs[0] != "mathcase:owner-known" ||
		ownerSearched.Search.StatementHashCorrectionCount != 1 || !validCLIHash(ownerSearched.Search.SearchReceiptSHA256) || ownerSearched.Status.M4 != "UNASSESSED" {
		t.Fatalf("research-case owner-local search output = %+v, want exact owner-only match and visible correction count", ownerSearched)
	}
	_, beforeSuggestion, err := loadResearchCase(evidenceRoot, created.CaseID)
	if err != nil {
		t.Fatalf("load case before read-only related suggestions: %v", err)
	}
	var suggestionStdout, suggestionStderr bytes.Buffer
	if code := run([]string{"research-case", "suggest-related", "--evidence-root", evidenceRoot, "--case-id", created.CaseID,
		"--problem", problemPath, "--catalog-snapshot", catalogPath, "--graph-dir", ownerGraphDir,
		"--manifest-sha256", ownerManifestSHA, "--limit", "3"}, &suggestionStdout, &suggestionStderr); code != 0 {
		t.Fatalf("research-case suggest-related exit=%d stdout=%q stderr=%q", code, suggestionStdout.String(), suggestionStderr.String())
	}
	var suggestion researchRelatedSuggestionCLIOutput
	if err := json.Unmarshal(suggestionStdout.Bytes(), &suggestion); err != nil {
		t.Fatalf("decode related-suggestion output: %v; bytes=%q", err, suggestionStdout.String())
	}
	var suggestionReceipt researchctl.RelatedKnowledgeSuggestionReceipt
	if err := json.Unmarshal(suggestion.Receipt, &suggestionReceipt); err != nil {
		t.Fatalf("decode related-suggestion receipt: %v; bytes=%q", err, suggestion.Receipt)
	}
	if suggestion.SchemaVersion != researchRelatedSuggestionOutputSchema || suggestion.Action != "SUGGEST_RELATED" ||
		suggestion.CaseID != created.CaseID || suggestion.Status.M0 != "YES" || suggestion.Status.M4 != "UNASSESSED" ||
		!validCLIHash(suggestion.ReceiptSHA256) || shaBytes(suggestion.Receipt) != suggestion.ReceiptSHA256 ||
		suggestion.EventRecorded || suggestion.ProofUseAuthorized || suggestionReceipt.ProofUseDisposition != "NOT_AUTHORIZED_BY_RETRIEVAL" ||
		len(suggestionReceipt.Candidates) != 1 || suggestionReceipt.Candidates[0].CaseID != "mathcase:owner-related" ||
		suggestionReceipt.Candidates[0].M0Status != "YES" || suggestionReceipt.Candidates[0].M4Status != "NOT_PROMOTED" ||
		strings.Contains(string(suggestion.Receipt), problem.LeanStatement) || strings.Contains(string(suggestion.Receipt), "theorem related_coprime_one") ||
		!strings.Contains(string(suggestion.Receipt), suggestionReceipt.Candidates[0].StatementSHA256) {
		t.Fatalf("related-suggestion output=%+v receipt=%+v; want hash-bound candidate reference, context-only status, and unchanged gates", suggestion, suggestionReceipt)
	}
	_, afterSuggestion, err := loadResearchCase(evidenceRoot, created.CaseID)
	if err != nil {
		t.Fatalf("load case after read-only related suggestions: %v", err)
	}
	if len(afterSuggestion.Events) != len(beforeSuggestion.Events) || afterSuggestion.Events[len(afterSuggestion.Events)-1].EventHash != beforeSuggestion.Events[len(beforeSuggestion.Events)-1].EventHash {
		t.Fatal("suggest-related appended to the case's immutable event history")
	}
	status := runResearchCaseAndDecode(t, "status", "--evidence-root", evidenceRoot, "--case-id", created.CaseID)
	if status.Status.M0 != "YES" || status.Status.AttemptsStarted != 0 || status.Status.M4 != "UNASSESSED" || len(status.Binding.LeanStatementSHA256) != 64 {
		t.Fatalf("research-case status output = %+v, want review/search history without attempts or gate promotion", status)
	}
	var planStdout, planStderr bytes.Buffer
	if code := run([]string{"research-case", "plan", "--evidence-root", evidenceRoot, "--case-id", created.CaseID}, &planStdout, &planStderr); code != 0 {
		t.Fatalf("research-case plan exit=%d stdout=%q stderr=%q", code, planStdout.String(), planStderr.String())
	}
	var controllerPlan researchctl.ControllerPlan
	if err := json.Unmarshal(planStdout.Bytes(), &controllerPlan); err != nil {
		t.Fatalf("decode research-case plan: %v; bytes=%q", err, planStdout.String())
	}
	if controllerPlan.SchemaVersion != researchctl.ControllerPlanSchemaVersion || controllerPlan.CaseID != created.CaseID ||
		controllerPlan.KnowledgeSearch == nil || controllerPlan.KnowledgeSearch.GraphScope != researchctl.GraphScopeOwnerLocal ||
		len(controllerPlan.KnowledgeSearch.MatchedCaseIDs) != 1 ||
		controllerPlan.KnowledgeSearch.MatchedCaseIDs[0] != "mathcase:owner-known" || controllerPlan.CanStartProofAttempt ||
		controllerPlan.ExecutionStarted || controllerPlan.CaseStatus.M4 != "UNASSESSED" || len(controllerPlan.Stages) != 5 {
		t.Fatalf("research-case plan output = %+v, want graph-bound read-only role plan", controllerPlan)
	}
	relatedSuggestionPath := filepath.Join(root, "related-suggestions.json")
	if err := os.WriteFile(relatedSuggestionPath, suggestionStdout.Bytes(), 0o600); err != nil {
		t.Fatalf("write bound related-suggestion fixture: %v", err)
	}
	var relatedPlanStdout, relatedPlanStderr bytes.Buffer
	if code := run([]string{"research-case", "plan", "--evidence-root", evidenceRoot, "--case-id", created.CaseID,
		"--related-suggestions", relatedSuggestionPath}, &relatedPlanStdout, &relatedPlanStderr); code != 0 {
		t.Fatalf("research-case plan with related suggestions exit=%d stdout=%q stderr=%q", code, relatedPlanStdout.String(), relatedPlanStderr.String())
	}
	var relatedPlan researchctl.ControllerPlan
	if err := json.Unmarshal(relatedPlanStdout.Bytes(), &relatedPlan); err != nil {
		t.Fatalf("decode related controller plan: %v; bytes=%q", err, relatedPlanStdout.String())
	}
	if relatedPlan.SchemaVersion != researchctl.ControllerPlanRelatedSuggestionsSchemaVersion ||
		relatedPlan.RelatedSuggestions == nil || relatedPlan.RelatedSuggestions.ReceiptSHA256 != suggestion.ReceiptSHA256 ||
		relatedPlan.RelatedSuggestions.CandidateCount != len(suggestionReceipt.Candidates) ||
		relatedPlan.RelatedSuggestions.ProofUseDisposition != "NOT_AUTHORIZED_BY_RETRIEVAL" ||
		relatedPlan.TransferExperiment.RelatedSuggestions == nil ||
		relatedPlan.TransferExperiment.RelatedSuggestions.ReceiptSHA256 != suggestion.ReceiptSHA256 ||
		relatedPlan.TransferExperiment.CanStartProofAttempt || relatedPlan.ExecutionStarted ||
		relatedPlan.CaseStatus.M4 != "UNASSESSED" {
		t.Fatalf("related controller plan lost the receipt binding or crossed a safety boundary: %+v", relatedPlan)
	}
	oldRetrievalBlocker, rightsBlocker, exactMatchBlocker := false, false, false
	for _, blocker := range relatedPlan.TransferExperiment.Blockers {
		oldRetrievalBlocker = oldRetrievalBlocker || blocker == "RELATED_LEMMA_RETRIEVAL_NOT_WIRED_EXACT_LOOKUP_ONLY"
		rightsBlocker = rightsBlocker || blocker == "RELATED_SUGGESTIONS_ARE_LEXICAL_REFERENCES_WITHOUT_PROOF_USE_RIGHTS"
		exactMatchBlocker = exactMatchBlocker || blocker == "EXACT_GRAPH_MATCH_TARGET_NOT_HELD_OUT"
	}
	if oldRetrievalBlocker || !rightsBlocker || !exactMatchBlocker || relatedPlan.Stages[2].State != researchctl.ControllerStageBlocked {
		t.Fatalf("related plan readiness blockers = %+v; want lexical retrieval bound, proof-use and held-out limits preserved", relatedPlan.TransferExperiment.Blockers)
	}
	wrongCaseSuggestion := suggestion
	wrongCaseSuggestion.CaseID = "different-case"
	wrongCaseBytes, err := json.Marshal(wrongCaseSuggestion)
	if err != nil {
		t.Fatalf("encode mismatched related-suggestion envelope: %v", err)
	}
	wrongCasePath := filepath.Join(root, "wrong-case-related-suggestions.json")
	if err := os.WriteFile(wrongCasePath, wrongCaseBytes, 0o600); err != nil {
		t.Fatalf("write mismatched related-suggestion envelope: %v", err)
	}
	var wrongPlanStdout, wrongPlanStderr bytes.Buffer
	if code := run([]string{"research-case", "plan", "--evidence-root", evidenceRoot, "--case-id", created.CaseID,
		"--related-suggestions", wrongCasePath}, &wrongPlanStdout, &wrongPlanStderr); code != 2 ||
		!strings.Contains(wrongPlanStderr.String(), "not a read-only result for this exact current case") {
		t.Fatalf("mismatched related-suggestion plan exit=%d stdout=%q stderr=%q", code, wrongPlanStdout.String(), wrongPlanStderr.String())
	}
	_, caseBeforeLocalRun, err := loadResearchCase(evidenceRoot, created.CaseID)
	if err != nil {
		t.Fatalf("load case before local role run: %v", err)
	}
	beforeLocalRunEventCount := len(caseBeforeLocalRun.Events)
	receiptRoot := filepath.Join(root, "controller-runs")
	var localRunStdout, localRunStderr bytes.Buffer
	if code := run([]string{"research-case", "run-local-roles", "--evidence-root", evidenceRoot,
		"--case-id", created.CaseID, "--receipt-root", receiptRoot}, &localRunStdout, &localRunStderr); code != 0 {
		t.Fatalf("research-case run-local-roles exit=%d stdout=%q stderr=%q", code, localRunStdout.String(), localRunStderr.String())
	}
	var localRunOutput researchLocalControllerRunCLIOutput
	if err := json.Unmarshal(localRunStdout.Bytes(), &localRunOutput); err != nil {
		t.Fatalf("decode local controller CLI output: %v; bytes=%q", err, localRunStdout.String())
	}
	if localRunOutput.SchemaVersion != researchLocalControllerRunOutputSchema ||
		localRunOutput.Action != "RUN_LOCAL_ROLES" ||
		localRunOutput.StoredReceipt.CaseID != created.CaseID ||
		localRunOutput.StoredReceipt.ReceiptSHA256 == "" ||
		localRunOutput.StoredReceipt.FileSHA256 == "" {
		t.Fatalf("local controller CLI output = %+v", localRunOutput)
	}
	runStore, err := researchctl.NewLocalControllerRunStore(receiptRoot)
	if err != nil {
		t.Fatal(err)
	}
	localReceipt, _, err := runStore.Load(localRunOutput.StoredReceipt.CaseID, localRunOutput.StoredReceipt.RunID)
	if err != nil {
		t.Fatalf("load local controller CLI receipt: %v", err)
	}
	_, caseAfterLocalRun, err := loadResearchCase(evidenceRoot, created.CaseID)
	if err != nil {
		t.Fatalf("reload case after local role run: %v", err)
	}
	if err := researchctl.ValidateLocalControllerRun(caseAfterLocalRun, localReceipt); err != nil {
		t.Fatalf("validate local controller CLI receipt against case: %v", err)
	}
	if len(caseAfterLocalRun.Events) != beforeLocalRunEventCount ||
		localReceipt.StatusAfter.M4 != "UNASSESSED" || localReceipt.ProofAttemptStarted {
		t.Fatalf("local role run changed the case event chain or crossed M4: %+v", localReceipt)
	}
	var listStdout, listStderr bytes.Buffer
	if code := run([]string{"research-case", "list", "--evidence-root", evidenceRoot}, &listStdout, &listStderr); code != 0 {
		t.Fatalf("research-case list exit=%d stdout=%q stderr=%q", code, listStdout.String(), listStderr.String())
	}
	var listing researchCaseListCLIOutput
	if err := json.Unmarshal(listStdout.Bytes(), &listing); err != nil {
		t.Fatalf("decode research-case list output: %v; bytes=%q", err, listStdout.String())
	}
	if listing.SchemaVersion != researchCaseOutputSchema || listing.Action != "LIST" || listing.Count != 1 || len(listing.Cases) != 1 ||
		listing.Cases[0].CaseID != created.CaseID || listing.Cases[0].Status.M0 != "YES" || listing.Cases[0].Status.M4 != "UNASSESSED" {
		t.Fatalf("research-case list output = %+v, want the exact verified case with separate gates", listing)
	}
	var exportStdout, exportStderr bytes.Buffer
	if code := run([]string{"research-case", "export", "--evidence-root", evidenceRoot, "--case-id", created.CaseID}, &exportStdout, &exportStderr); code != 0 {
		t.Fatalf("research-case export exit=%d stdout=%q stderr=%q", code, exportStdout.String(), exportStderr.String())
	}
	var exported researchCaseExportCLIOutput
	if err := json.Unmarshal(exportStdout.Bytes(), &exported); err != nil {
		t.Fatalf("decode research-case export: %v; bytes=%q", err, exportStdout.String())
	}
	if exported.SchemaVersion != researchCaseExportSchema || exported.Action != "EXPORT" ||
		exported.Record.CaseID != created.CaseID || len(exported.Record.Events) != listing.Cases[0].EventCount ||
		len(exported.EventHashPreimagesBase64) != len(exported.Record.Events) {
		t.Fatalf("research-case export envelope = %+v, want one exact complete event chain", exported)
	}
	previousHash := ""
	for index, event := range exported.Record.Events {
		preimage, err := base64.StdEncoding.Strict().DecodeString(exported.EventHashPreimagesBase64[index])
		if err != nil {
			t.Fatalf("decode research-case export event %d preimage: %v", index+1, err)
		}
		if got, want := shaBytes(preimage), event.EventHash; got != want {
			t.Fatalf("research-case export event %d hash = %q, want %q", index+1, got, want)
		}
		wantEvent := event
		wantEvent.EventHash = ""
		wantPreimage, err := json.Marshal(wantEvent)
		if err != nil {
			t.Fatalf("marshal research-case export event %d: %v", index+1, err)
		}
		if !bytes.Equal(preimage, wantPreimage) || event.Sequence != uint64(index+1) || event.PreviousEventHash != previousHash {
			t.Fatalf("research-case export event %d preimage or chain link is inconsistent", index+1)
		}
		previousHash = event.EventHash
	}
	var stdout, stderr bytes.Buffer
	if code := run([]string{"research-case", "attempt", "--case-id", created.CaseID}, &stdout, &stderr); code != 2 || !strings.Contains(stderr.String(), "does not start proof attempts") {
		t.Fatalf("research-case attempt exit=%d stderr=%q, want explicit no-attempt boundary", code, stderr.String())
	}
}

func runResearchCaseAndDecode(t *testing.T, action string, args ...string) researchCaseCLIOutput {
	t.Helper()
	var stdout, stderr bytes.Buffer
	code := run(append([]string{"research-case", action}, args...), &stdout, &stderr)
	if code != 0 {
		t.Fatalf("research-case %s exit=%d stdout=%q stderr=%q", action, code, stdout.String(), stderr.String())
	}
	var output researchCaseCLIOutput
	if err := json.Unmarshal(stdout.Bytes(), &output); err != nil {
		t.Fatalf("decode research-case %s output: %v; bytes=%q", action, err, stdout.String())
	}
	if output.SchemaVersion != researchCaseOutputSchema {
		t.Fatalf("research-case %s schema=%q, want %q", action, output.SchemaVersion, researchCaseOutputSchema)
	}
	return output
}

func writeResearchGraphFixture(t *testing.T, leanStatement string) (string, string) {
	t.Helper()
	root := t.TempDir()
	leanDigest := shaString(leanStatement)
	indexBytes, err := json.Marshal(map[string]string{
		"case_id": "prior:known-result", "statement_sha256": leanDigest,
	})
	if err != nil {
		t.Fatal(err)
	}
	indexBytes = append(indexBytes, '\n')
	if err := os.WriteFile(filepath.Join(root, "index.jsonl"), indexBytes, 0o600); err != nil {
		t.Fatal(err)
	}
	manifest := map[string]any{
		"schema_version": "mathcase-public-knowledge-graph-v1", "status": "PUBLIC_SAFE_PARTIAL_SLICE",
		"record_count": 1, "cohort_counts": map[string]int{"fixture": 1}, "index_path": "index.jsonl",
		"index_sha256": shaBytes(indexBytes), "m4_promotions": 0, "external_calls": 0,
		"external_spend_usd": 0, "excluded_owner_only_records": 1, "exclusion_note": "test fixture",
		"excluded_source_graph_records": 0, "excluded_historical_aggregate_records": 0,
	}
	manifestBytes, err := json.MarshalIndent(manifest, "", "  ")
	if err != nil {
		t.Fatal(err)
	}
	manifestBytes = append(manifestBytes, '\n')
	if err := os.WriteFile(filepath.Join(root, "manifest.json"), manifestBytes, 0o600); err != nil {
		t.Fatal(err)
	}
	checksum := shaBytes(manifestBytes) + "  manifest.json\n"
	if err := os.WriteFile(filepath.Join(root, "manifest.sha256"), []byte(checksum), 0o600); err != nil {
		t.Fatal(err)
	}
	return root, shaBytes(manifestBytes)
}

func writeOwnerResearchGraphFixture(t *testing.T, leanStatement string) (string, string) {
	t.Helper()
	root := t.TempDir()
	statementSHA := shaString(leanStatement)
	oldStatementSHA := strings.Repeat("a", 64)
	rowBytes, err := json.Marshal(map[string]any{
		"case_id": "mathcase:owner-known", "lean_statement_exact": leanStatement,
		"statement_sha256": statementSHA, "statement_hash_basis": "SHA256_UTF8_LEAN_STATEMENT_EXACT",
		"source_statement_sha256": oldStatementSHA,
	})
	if err != nil {
		t.Fatal(err)
	}
	relatedStatement := "theorem related_coprime_one : ∀ b : Nat, Nat.Coprime 1 b"
	relatedBytes, err := json.Marshal(map[string]any{
		"case_id": "mathcase:owner-related", "lean_statement_exact": relatedStatement,
		"statement_sha256": shaString(relatedStatement), "statement_hash_basis": "SHA256_UTF8_LEAN_STATEMENT_EXACT",
		"lean_status": "PASSED_LOCAL_CHECK", "axioms": []string{}, "m0_status": "YES",
		"m4_status": "NOT_PROMOTED", "novelty_status": "NOT_REVIEWED",
		"receipt": map[string]string{"sha256": strings.Repeat("6", 64)},
		"source":  map[string]string{"build_report_sha256": strings.Repeat("7", 64)},
	})
	if err != nil {
		t.Fatal(err)
	}
	indexBytes := append(rowBytes, '\n')
	indexBytes = append(indexBytes, relatedBytes...)
	indexBytes = append(indexBytes, '\n')
	attemptsBytes := []byte("{\"attempt_id\":\"failed-owner-search\",\"status\":\"FAILED_NOT_A_PROOF\"}\n")
	if err := os.WriteFile(filepath.Join(root, "index.jsonl"), indexBytes, 0o600); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(root, "attempts.jsonl"), attemptsBytes, 0o600); err != nil {
		t.Fatal(err)
	}
	manifest := map[string]any{
		"schema_version": "mathcase-owner-knowledge-graph-v2", "status": "OWNER_LOCAL_NORMALIZED",
		"statement_hash_basis":       "SHA256_UTF8_LEAN_STATEMENT_EXACT",
		"normalizer_script_sha256":   strings.Repeat("9", 64),
		"source_build_report_sha256": strings.Repeat("b", 64), "source_index_sha256": strings.Repeat("c", 64),
		"source_attempts_sha256": strings.Repeat("d", 64), "record_count": 2,
		"statement_hash_correction_count": 1,
		"statement_hash_corrections": []map[string]string{{
			"case_id": "mathcase:owner-known", "source_statement_sha256": oldStatementSHA,
			"recomputed_statement_sha256": statementSHA, "source_row_sha256": strings.Repeat("e", 64),
		}},
		"index_path": "index.jsonl", "index_sha256": shaBytes(indexBytes),
		"attempts_path": "attempts.jsonl", "attempts_sha256": shaBytes(attemptsBytes),
		"m4_promotions": 0, "external_calls": 0, "cost_usd": 0, "public_export": false,
	}
	manifestBytes, err := json.MarshalIndent(manifest, "", "  ")
	if err != nil {
		t.Fatal(err)
	}
	manifestBytes = append(manifestBytes, '\n')
	if err := os.WriteFile(filepath.Join(root, "manifest.json"), manifestBytes, 0o600); err != nil {
		t.Fatal(err)
	}
	manifestSHA := shaBytes(manifestBytes)
	if err := os.WriteFile(filepath.Join(root, "manifest.sha256"), []byte(manifestSHA+"  manifest.json\n"), 0o600); err != nil {
		t.Fatal(err)
	}
	return root, manifestSHA
}

func shaString(value string) string { return shaBytes([]byte(value)) }

func shaBytes(value []byte) string {
	digest := sha256.Sum256(value)
	return hex.EncodeToString(digest[:])
}

func validCLIHash(value string) bool {
	return len(value) == sha256.Size*2 && value == strings.ToLower(value)
}
