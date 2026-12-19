package main

import (
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"

	"github.com/DarthCeltic/MathCase/internal/catalog"
	"github.com/DarthCeltic/MathCase/internal/domain"
	"github.com/DarthCeltic/MathCase/internal/solver"
)

func TestQueueSolveProblemMustMatchTheIntakeDossierExactly(t *testing.T) {
	dossier := domain.MathProblem{
		ID: "queue-problem", Title: "A test problem", Statement: "n equals n",
		LeanStatement: "n = n", SourceIDs: []string{"source-a", "source-b"}, M0Status: "PROVEN",
	}
	if !queueSolveProblemMatchesDossier(dossier, dossier) {
		t.Fatal("identical frozen solver problem and intake dossier did not match")
	}
	changed := dossier
	changed.Statement = "n is not n"
	if queueSolveProblemMatchesDossier(changed, dossier) {
		t.Fatal("changed statement matched the intake dossier")
	}
	changed = dossier
	changed.SourceIDs = []string{"source-b", "source-a"}
	if queueSolveProblemMatchesDossier(changed, dossier) {
		t.Fatal("reordered source bindings matched the intake dossier")
	}
}

func TestQueueFirstProofPermissionRequiresReviewedStatementAndExactM0Uses(t *testing.T) {
	now := time.Date(2026, time.October, 25, 12, 0, 0, 0, time.UTC)
	snapshot := catalog.Snapshot{
		Problems: []catalog.Problem{{ID: "queue-problem", SourceIDs: []string{"source-a"}, StatementAudit: catalog.StatementAuditRecord{Passed: true}}},
		Sources: []catalog.SourceVersion{{
			ID: "source-a", URL: "https://example.invalid/source-a", ItemLocator: "Mathlib/Test.lean",
			Lane: catalog.LaneMathlibProofPairs, Revision: "test-revision", RetrievedAt: now,
			ContentSHA256: strings.Repeat("a", 64), AuthorOrHolder: "Synthetic test rights holder",
			License: "Apache-2.0", LicenseTermsURL: "https://www.apache.org/licenses/LICENSE-2.0",
			TermsNote: "Synthetic test fixture only.", Attribution: "Synthetic test fixture.",
			RightsReviewerID: "synthetic-reviewer", RightsReviewedAt: now, RightsEvidenceID: "synthetic-rights",
			Rights: catalog.RightsCleared, AllowedUses: []catalog.SourceUse{catalog.UseLocalStorage, catalog.UseLocalProofAttempt, catalog.UseDerivative},
		}},
	}
	if err := validateQueueFirstProofPermission(snapshot, "queue-problem"); err != nil {
		t.Fatalf("valid exact local permission rejected: %v", err)
	}
	withoutProofUse := snapshot
	withoutProofUse.Sources = []catalog.SourceVersion{{ID: "source-a", Rights: catalog.RightsCleared, AllowedUses: []catalog.SourceUse{catalog.UseLocalStorage}}}
	if err := validateQueueFirstProofPermission(withoutProofUse, "queue-problem"); err == nil || !strings.Contains(err.Error(), "not cleared") {
		t.Fatalf("missing local proof permission error = %v", err)
	}
	withoutDerivative := snapshot
	withoutDerivative.Sources = []catalog.SourceVersion{{ID: "source-a", Rights: catalog.RightsCleared, AllowedUses: []catalog.SourceUse{catalog.UseLocalStorage, catalog.UseLocalProofAttempt}}}
	if err := validateQueueFirstProofPermission(withoutDerivative, "queue-problem"); err == nil || !strings.Contains(err.Error(), "not cleared") {
		t.Fatalf("missing derivative permission error = %v", err)
	}
	mathCaseAuthoredLocalOnly := snapshot
	mathCaseAuthoredLocalOnly.Sources = []catalog.SourceVersion{{ID: "source-a", Lane: catalog.LaneMathCaseAuthored,
		Rights: catalog.RightsCleared, AllowedUses: []catalog.SourceUse{catalog.UseLocalStorage, catalog.UseLocalComputation}}}
	if err := validateQueueFirstProofPermission(mathCaseAuthoredLocalOnly, "queue-problem"); err == nil || !strings.Contains(err.Error(), "not cleared") {
		t.Fatalf("MathCase-authored storage/computation-only source unexpectedly allowed first proof attachment: %v", err)
	}
	withoutReview := snapshot
	withoutReview.Problems = []catalog.Problem{{ID: "queue-problem", SourceIDs: []string{"source-a"}}}
	if err := validateQueueFirstProofPermission(withoutReview, "queue-problem"); err == nil || !strings.Contains(err.Error(), "statement review") {
		t.Fatalf("missing statement review error = %v", err)
	}
}

func TestBuildQueueFirstProofRevisionAcceptsOnlySyntheticExactAuthorizedResult(t *testing.T) {
	now := time.Date(2026, time.October, 25, 12, 0, 0, 0, time.UTC)
	recordedAt := now.Add(time.Minute)
	original := syntheticReadyDossierForCLI()
	original.Case.Status = domain.CaseStatusActive
	original.Case.Phase = domain.PhaseDraft
	original.Case.UpdatedAt = now
	original.Case.Version = 1
	original.Claims = nil
	original.Evidence = nil
	original.Attempts = nil
	original.Argument = domain.Argument{}
	original.M4Receipt = nil
	original.Verifications = []domain.VerificationRecord{
		{Gate: domain.GateKernelBuild, Status: domain.VerificationPending, Summary: "Not yet assessed.", RecordedAt: now},
		{Gate: domain.GateAxiomAudit, Status: domain.VerificationPending, Summary: "Not yet assessed.", RecordedAt: now},
		{Gate: domain.GateStatementFidelity, Status: domain.VerificationPending, Summary: "Not yet assessed.", RecordedAt: now},
		{Gate: domain.GateFalsification, Status: domain.VerificationPending, Summary: "Not yet assessed.", RecordedAt: now},
		{Gate: domain.GateEssentiality, Status: domain.VerificationPending, Summary: "Not yet assessed.", RecordedAt: now},
		{Gate: domain.GateProvenanceLeakage, Status: domain.VerificationPending, Summary: "Not yet assessed.", RecordedAt: now},
		{Gate: domain.GateLiteratureAndStatus, Status: domain.VerificationPending, Summary: "Not yet assessed.", RecordedAt: now},
	}
	original.Expositions = nil
	original.ExpositionEvaluations = nil
	original.AuthorCallAccounting = nil
	original.AuthorAgentRunReceipt = nil
	original.Verdict = domain.Verdict{Status: domain.VerdictUnresolved, Summary: "Synthetic intake fixture only.", RecordedAt: now}

	const snapshotSHA = "dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd"
	source := catalog.SourceVersion{
		ID: original.Problem.SourceIDs[0], URL: "https://example.invalid/synthetic-first-proof-source",
		ItemLocator: original.Problem.ID, Lane: catalog.LaneMathlibProofPairs, Revision: "synthetic-rights-fixture",
		RetrievedAt: now, ContentSHA256: strings.Repeat("a", 64), AuthorOrHolder: "Synthetic rights holder",
		License: "Apache-2.0", LicenseTermsURL: "https://www.apache.org/licenses/LICENSE-2.0",
		TermsNote: "Synthetic unit-test permission only.", Attribution: "Synthetic unit-test attribution.",
		RightsReviewerID: "synthetic-reviewer", RightsReviewedAt: now, RightsEvidenceID: "synthetic-rights",
		Rights: catalog.RightsCleared, AllowedUses: []catalog.SourceUse{catalog.UseLocalStorage, catalog.UseLocalProofAttempt, catalog.UseDerivative},
	}
	snapshot := catalog.Snapshot{
		ContentSHA256: snapshotSHA,
		Sources:       []catalog.SourceVersion{source},
		Problems: []catalog.Problem{{
			ID: original.Problem.ID, Title: original.Problem.Title, InformalStatement: original.Problem.Statement,
			LeanStatement: original.Problem.LeanStatement, Status: catalog.StatusProven,
			SourceIDs:      append([]string(nil), original.Problem.SourceIDs...),
			StatementAudit: catalog.StatementAuditRecord{Passed: true},
		}},
	}
	original.CatalogSnapshotSHA256 = snapshotSHA
	statementSHA, err := domain.ProblemStatementDigest(original.Problem.ID, original.Problem.Statement, original.Problem.LeanStatement)
	if err != nil {
		t.Fatal(err)
	}
	const runID = "synthetic-first-proof-run"
	const receiptID = "synthetic-first-proof-receipt"
	proof := "by rfl"
	proofSHA := sha256TextForTest(proof)
	result := queueDossierAttachSolveResult{
		RunID: runID, ProblemID: original.Problem.ID, Solved: true, Proof: proof,
		Attempts: []domain.SolverAttempt{{
			ID: "synthetic-first-proof-attempt", RunID: runID, ProblemID: original.Problem.ID,
			CandidateID: "synthetic-first-proof-candidate", Stage: domain.SolverStageS0,
			Toolchain: "leanprover/lean4:v4.33.1", CandidateSHA256: proofSHA, VerifiedProofSHA256: proofSHA,
			Outcome: domain.SolverOutcomePass, StartedAt: now, FinishedAt: now.Add(time.Second), EvidenceIDs: []string{receiptID},
		}},
	}
	receipt := solver.LeanVerificationReceipt{
		EvidenceID: receiptID, RecordedAtUTC: recordedAt, ProblemID: original.Problem.ID,
		ProblemStatementSHA256: statementSHA, ProofSHA256: proofSHA, Toolchain: "leanprover/lean4:v4.33.1",
	}
	validated := solver.ValidatedSolveLocalResult{
		Status: "VALIDATED", RunID: runID, ProblemID: original.Problem.ID, ProofSHA256: proofSHA,
		StatementSHA256: statementSHA, AttemptID: result.Attempts[0].ID, EvidenceID: receiptID,
		ReceiptSHA256: strings.Repeat("b", 64),
	}

	revision, err := buildQueueFirstProofRevision(original, snapshot, original.Problem, result, receipt, validated)
	if err != nil {
		t.Fatalf("synthetic exact authorized first-proof attachment rejected: %v", err)
	}
	if revision.Case.Version != original.Case.Version+1 || revision.M4Receipt == nil || revision.M4Receipt.EvidenceID != receiptID ||
		revision.M4Receipt.ReceiptSHA256 != validated.ReceiptSHA256 || len(revision.Attempts) != 1 || len(revision.Evidence) != 1 || len(revision.Claims) != 1 {
		t.Fatalf("first-proof revision lost exact receipt/run/evidence binding: %#v", revision)
	}
	if revision.Claims[0].Status != domain.ClaimStatusOpen || revision.Verdict.Status != domain.VerdictUnresolved {
		t.Fatalf("synthetic V1/V2 attachment overstated the open claim: claim=%s verdict=%s", revision.Claims[0].Status, revision.Verdict.Status)
	}
	for _, record := range revision.Verifications {
		if record.Gate == domain.GateKernelBuild || record.Gate == domain.GateAxiomAudit {
			if record.Status != domain.VerificationPassed || len(record.EvidenceIDs) != 1 || record.EvidenceIDs[0] != receiptID {
				t.Fatalf("exact synthetic receipt did not bind %s: %#v", record.Gate, record)
			}
		} else if record.Status != domain.VerificationPending {
			t.Fatalf("first-proof attachment changed independent %s status to %s", record.Gate, record.Status)
		}
	}

	storageOnly := snapshot
	storageOnly.Sources = []catalog.SourceVersion{source}
	storageOnly.Sources[0].AllowedUses = []catalog.SourceUse{catalog.UseLocalStorage, catalog.UseLocalComputation}
	if _, err := buildQueueFirstProofRevision(original, storageOnly, original.Problem, result, receipt, validated); err == nil || !strings.Contains(err.Error(), "not cleared") {
		t.Fatalf("storage/computation-only source was allowed through first-proof attachment: %v", err)
	}
}

func TestQueueDossierReceiptDirectoryMustBeRealAndCreationIsExplicit(t *testing.T) {
	root := t.TempDir()
	missing := filepath.Join(root, "receipts")
	if err := ensureQueueDossierReceiptDirectory(missing, false); err == nil {
		t.Fatal("missing receipt directory was accepted during idempotent recovery")
	}
	if err := ensureQueueDossierReceiptDirectory(missing, true); err != nil {
		t.Fatalf("explicit receipt-directory creation failed: %v", err)
	}
	info, err := os.Lstat(missing)
	if err != nil || !info.IsDir() || info.Mode()&os.ModeSymlink != 0 {
		t.Fatalf("created receipt path is not a real directory: info=%v err=%v", info, err)
	}
	filePath := filepath.Join(root, "not-a-directory")
	if err := os.WriteFile(filePath, []byte("fixture"), 0o600); err != nil {
		t.Fatal(err)
	}
	if err := ensureQueueDossierReceiptDirectory(filePath, true); err == nil || !strings.Contains(err.Error(), "real directory") {
		t.Fatalf("regular file was accepted as receipt directory: %v", err)
	}
}
