package researchctl

import (
	"bytes"
	"encoding/json"
	"errors"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestRunLocalControllerProducesBoundedReceiptWithoutChangingCase(t *testing.T) {
	record := controllerPlanTestRecord(t, true, true)
	before, err := json.Marshal(record)
	if err != nil {
		t.Fatal(err)
	}

	receipt, err := RunLocalController(record, testTime(8))
	if err != nil {
		t.Fatalf("RunLocalController() error = %v", err)
	}
	after, err := json.Marshal(record)
	if err != nil {
		t.Fatal(err)
	}
	if !bytes.Equal(before, after) {
		t.Fatal("local controller mutated the immutable case record")
	}
	if err := ValidateLocalControllerRun(record, receipt); err != nil {
		t.Fatalf("ValidateLocalControllerRun() error = %v", err)
	}
	if receipt.CaseID != record.CaseID || receipt.Binding != record.Binding ||
		receipt.InputEventCount != len(record.Events) ||
		receipt.InputHeadEventSHA256 != record.Events[len(record.Events)-1].EventHash ||
		receipt.StatusBefore.M0 != string(ReviewYes) || receipt.StatusBefore.M4 != "UNASSESSED" ||
		receipt.StatusBefore != receipt.StatusAfter || !receipt.ControllerExecutionStarted ||
		receipt.ProofAttemptStarted || receipt.RunID == "" {
		t.Fatalf("local controller run identity or state = %+v", receipt)
	}
	if receipt.PreflightPlan.KnowledgeSearch == nil ||
		receipt.PreflightPlan.KnowledgeSearch.SearchReceiptSHA256 == "" ||
		receipt.PreflightPlanSHA256 == "" {
		t.Fatalf("run receipt lost the graph-bound search result: %+v", receipt.PreflightPlan)
	}
	wantStates := []LocalControllerRoleState{
		LocalRoleBlocked, LocalRoleBlocked, LocalRoleCompleted,
		LocalRoleBlocked, LocalRoleCompleted,
	}
	for index, want := range wantStates {
		if receipt.RoleResults[index].State != want {
			t.Fatalf("role %s state = %s, want %s", receipt.RoleResults[index].Role, receipt.RoleResults[index].State, want)
		}
	}
	if receipt.Effects.LocalWorkersInvoked != 2 ||
		receipt.Effects.ModelCalls != 0 || receipt.Effects.ProviderCalls != 0 ||
		receipt.Effects.NetworkRequests != 0 || receipt.Effects.LeanRuns != 0 ||
		receipt.Effects.ProofAttempts != 0 || receipt.Effects.EvidenceAppends != 0 ||
		receipt.Effects.M4Transitions != 0 {
		t.Fatalf("local controller side-effect receipt = %+v", receipt.Effects)
	}

	var design localExperimentDesignOutput
	if err := json.Unmarshal(receipt.RoleResults[2].Output, &design); err != nil {
		t.Fatalf("decode local experiment design output: %v", err)
	}
	if design.Disposition != "PROTOCOL_DRAFTED" || design.Design.ExecutionAuthorized ||
		design.Design.CanStartProofAttempt || design.Design.ExactGraphMatchCount == 0 ||
		len(design.Design.Blockers) == 0 {
		t.Fatalf("local design output implies execution or lost blockers: %+v", design)
	}
	var audit localEvidenceAuditOutput
	if err := json.Unmarshal(receipt.RoleResults[4].Output, &audit); err != nil {
		t.Fatalf("decode evidence audit output: %v", err)
	}
	if audit.CaseID != record.CaseID || audit.M4Status != "UNASSESSED" ||
		audit.EventCount != len(record.Events) || audit.HeadEventSHA256 != receipt.InputHeadEventSHA256 {
		t.Fatalf("local evidence audit output = %+v", audit)
	}

	tampered := receipt
	tampered.PreflightPlanSHA256 = testDigest('0')
	if err := ValidateLocalControllerRunReceipt(tampered); err == nil {
		t.Fatal("ValidateLocalControllerRunReceipt() accepted a changed plan binding")
	}
}

func TestRunLocalControllerBlocksStatementDependentDesignWithoutM0OrGraph(t *testing.T) {
	record := controllerPlanTestRecord(t, false, false)
	receipt, err := RunLocalController(record, testTime(8))
	if err != nil {
		t.Fatalf("RunLocalController() error = %v", err)
	}
	design := receipt.RoleResults[2]
	if design.State != LocalRoleBlocked ||
		!containsString(design.Blockers, "M0_REVIEW_YES_REQUIRED") ||
		!containsString(design.Blockers, "EXACT_KNOWLEDGE_GRAPH_SEARCH_REQUIRED") {
		t.Fatalf("unreviewed or unsearched design role = %+v", design)
	}
	if receipt.RoleResults[4].State != LocalRoleCompleted || receipt.Effects.LocalWorkersInvoked != 1 ||
		receipt.StatusBefore.M4 != "UNASSESSED" || receipt.ProofAttemptStarted {
		t.Fatalf("local controller crossed an evidence or gate boundary: %+v", receipt)
	}
	if err := ValidateLocalControllerRun(record, receipt); err != nil {
		t.Fatalf("ValidateLocalControllerRun() error = %v", err)
	}
}

func TestRunLocalControllerRefusesPausedCase(t *testing.T) {
	record := controllerPlanTestRecord(t, true, false)
	paused, err := record.Pause("keep paused", testTime(8))
	if err != nil {
		t.Fatal(err)
	}
	if _, err := RunLocalController(paused, testTime(9)); err == nil ||
		!strings.Contains(err.Error(), "refuses to run a paused case") {
		t.Fatalf("RunLocalController(paused) error = %v, want fail-closed pause refusal", err)
	}
}

func TestRunLocalControllerAfterResumePreservesPauseHistory(t *testing.T) {
	t.Parallel()
	record := controllerPlanTestRecord(t, true, true)
	paused, err := record.Pause("pause at safe boundary", testTime(8))
	if err != nil {
		t.Fatalf("Record.Pause(active reviewed case) error = %v", err)
	}
	if _, err := RunLocalController(paused, testTime(9)); err == nil ||
		!strings.Contains(err.Error(), "refuses to run a paused case") {
		t.Fatalf("RunLocalController(paused case) error = %v, want fail-closed refusal", err)
	}

	resumed, err := paused.Resume("owner resumed at safe boundary", testTime(10))
	if err != nil {
		t.Fatalf("Record.Resume(paused case) error = %v", err)
	}
	receipt, err := RunLocalController(resumed, testTime(11))
	if err != nil {
		t.Fatalf("RunLocalController(explicitly resumed case) error = %v", err)
	}
	if err := ValidateLocalControllerRun(resumed, receipt); err != nil {
		t.Fatalf("ValidateLocalControllerRun(resumed case) error = %v", err)
	}
	if receipt.StatusBefore.Lifecycle != "ACTIVE" || receipt.StatusAfter.Lifecycle != "ACTIVE" ||
		receipt.StatusBefore.M0 != string(ReviewYes) || receipt.StatusAfter.M4 != "UNASSESSED" ||
		receipt.InputEventCount != len(resumed.Events) ||
		receipt.InputHeadEventSHA256 != resumed.Events[len(resumed.Events)-1].EventHash ||
		receipt.ProofAttemptStarted || receipt.Effects.ProofAttempts != 0 ||
		resumed.Events[len(resumed.Events)-2].Kind != EventPaused ||
		resumed.Events[len(resumed.Events)-1].Kind != EventResumed {
		t.Fatalf("RunLocalController(resumed case) receipt = %+v, want active status, full pause/resume history, and no proof attempt", receipt)
	}
}

func TestLocalControllerRunStoreAppendLoadAndRejectOverwriteOrTamper(t *testing.T) {
	record := controllerPlanTestRecord(t, true, true)
	receipt, err := RunLocalController(record, testTime(8))
	if err != nil {
		t.Fatal(err)
	}
	store, err := NewLocalControllerRunStore(filepath.Join(t.TempDir(), "runs"))
	if err != nil {
		t.Fatal(err)
	}
	forged := receipt
	forged.RoleResults = append([]LocalControllerRoleResult(nil), receipt.RoleResults...)
	forged.RoleResults[2].Summary = "invented result with a valid self-hash"
	forged.RunID, err = localControllerRunID(forged)
	if err != nil {
		t.Fatal(err)
	}
	if err := ValidateLocalControllerRunReceipt(forged); err != nil {
		t.Fatalf("forged fixture should be internally self-consistent: %v", err)
	}
	if _, err := store.Append(record, forged); err == nil ||
		!strings.Contains(err.Error(), "not reproduced by its case") {
		t.Fatalf("Append() error for self-hashed invented output = %v, want case-reconstruction refusal", err)
	}
	stored, err := store.Append(record, receipt)
	if err != nil {
		t.Fatalf("Append() error = %v", err)
	}
	if stored.CaseID != receipt.CaseID || stored.RunID != receipt.RunID ||
		stored.RelativePath != filepath.ToSlash(filepath.Join(receipt.CaseID, receipt.RunID+".json")) ||
		stored.ReceiptSHA256 == "" || stored.FileSHA256 == "" || stored.ByteLength < 1 {
		t.Fatalf("stored receipt summary = %+v", stored)
	}
	before, err := os.ReadFile(stored.Path)
	if err != nil {
		t.Fatal(err)
	}
	loaded, loadedFile, err := store.Load(receipt.CaseID, receipt.RunID)
	if err != nil {
		t.Fatalf("Load() error = %v", err)
	}
	if loadedFile.FileSHA256 != stored.FileSHA256 || loaded.RunID != receipt.RunID {
		t.Fatalf("loaded receipt = %+v, stored = %+v", loadedFile, stored)
	}
	if err := ValidateLocalControllerRun(record, loaded); err != nil {
		t.Fatalf("ValidateLocalControllerRun(loaded) error = %v", err)
	}
	failedReceipt := receipt
	failedReceipt.RoleResults = append([]LocalControllerRoleResult(nil), receipt.RoleResults...)
	failedReceipt.RoleResults[4] = failedLocalControllerRole(RoleEvidenceAuditor, errors.New("synthetic failure fixture"))
	failedRunID, err := localControllerRunID(failedReceipt)
	if err != nil {
		t.Fatal(err)
	}
	failedReceipt.RunID = failedRunID
	if err := ValidateLocalControllerRunReceipt(failedReceipt); err != nil {
		t.Fatalf("validate synthetic failed-role receipt: %v", err)
	}
	failedStored, err := store.appendValidatedReceipt(failedReceipt)
	if err != nil {
		t.Fatalf("append failed-role receipt: %v", err)
	}
	failedLoaded, _, err := store.Load(failedReceipt.CaseID, failedReceipt.RunID)
	if err != nil {
		t.Fatalf("load failed-role receipt: %v", err)
	}
	if failedLoaded.RoleResults[4].State != LocalRoleFailed ||
		failedLoaded.RoleResults[4].Failure != "synthetic failure fixture" ||
		failedStored.FileSHA256 == "" {
		t.Fatalf("failed role result was not preserved: %+v", failedLoaded.RoleResults[4])
	}
	listed, err := store.List(receipt.CaseID)
	if err != nil {
		t.Fatalf("LocalControllerRunStore.List(%q) error = %v, want both valid stored runs", receipt.CaseID, err)
	}
	if len(listed) != 2 || listed[0].RunID > listed[1].RunID {
		t.Fatalf("LocalControllerRunStore.List(%q) = %+v, want two run summaries sorted by run ID", receipt.CaseID, listed)
	}
	if listed[0].FileSHA256 == "" || listed[1].FileSHA256 == "" {
		t.Fatalf("LocalControllerRunStore.List(%q) omitted file hashes: %+v", receipt.CaseID, listed)
	}
	if _, err := store.Append(record, receipt); err == nil || !strings.Contains(err.Error(), "refusing overwrite") {
		t.Fatalf("duplicate Append() error = %v, want refusal to overwrite", err)
	}
	afterDuplicate, err := os.ReadFile(stored.Path)
	if err != nil {
		t.Fatal(err)
	}
	if !bytes.Equal(before, afterDuplicate) {
		t.Fatal("duplicate append changed the original run receipt")
	}

	digestAt := bytes.Index(afterDuplicate, []byte(stored.ReceiptSHA256))
	if digestAt < 0 {
		t.Fatal("stored envelope does not contain its receipt digest")
	}
	tampered := append([]byte(nil), afterDuplicate...)
	if tampered[digestAt] == '0' {
		tampered[digestAt] = '1'
	} else {
		tampered[digestAt] = '0'
	}
	if err := os.WriteFile(stored.Path, tampered, 0o600); err != nil {
		t.Fatal(err)
	}
	if _, _, err := store.Load(receipt.CaseID, receipt.RunID); err == nil ||
		!strings.Contains(err.Error(), "receipt hash mismatch") {
		t.Fatalf("Load() after tampering error = %v, want hash mismatch", err)
	}
	if _, err := store.List(receipt.CaseID); err == nil || !strings.Contains(err.Error(), "receipt hash mismatch") {
		t.Fatalf("List(%q) after receipt tampering error = %v, want fail-closed hash mismatch", receipt.CaseID, err)
	}
}

func TestLocalControllerRunStoreListEmptyAndRejectsUnexpectedEntries(t *testing.T) {
	t.Parallel()
	record := controllerPlanTestRecord(t, true, false)
	storeRoot := filepath.Join(t.TempDir(), "runs")
	store, err := NewLocalControllerRunStore(storeRoot)
	if err != nil {
		t.Fatalf("NewLocalControllerRunStore(%q) error = %v", storeRoot, err)
	}
	listed, err := store.List(record.CaseID)
	if err != nil || len(listed) != 0 {
		t.Fatalf("LocalControllerRunStore.List(%q) for missing case directory = %v, %v; want empty list, nil", record.CaseID, listed, err)
	}
	caseDir := filepath.Join(storeRoot, record.CaseID)
	if err := os.MkdirAll(caseDir, 0o700); err != nil {
		t.Fatalf("os.MkdirAll(%q) error = %v", caseDir, err)
	}
	unexpectedPath := filepath.Join(caseDir, "notes.txt")
	if err := os.WriteFile(unexpectedPath, []byte("unexpected"), 0o600); err != nil {
		t.Fatalf("os.WriteFile(%q) error = %v", unexpectedPath, err)
	}
	if _, err := store.List(record.CaseID); err == nil || !strings.Contains(err.Error(), "unexpected entry") {
		t.Fatalf("LocalControllerRunStore.List(%q) with an unexpected entry error = %v, want fail-closed refusal", record.CaseID, err)
	}
}
