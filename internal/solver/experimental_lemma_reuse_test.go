package solver

import (
	"bytes"
	"context"
	"encoding/json"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"

	"github.com/DarthCeltic/MathCase/internal/catalog"
	"github.com/DarthCeltic/MathCase/internal/domain"
)

func TestAdmitExperimentalLemmaReuseRequiresExactM4AndPreservesUnreviewedStatus(t *testing.T) {
	lemmaDomainProblem, receipt := newSyntheticExecutionBoundAttemptReceipt(t, "PASSED")
	receiptBytes, err := json.Marshal(receipt)
	if err != nil {
		t.Fatal(err)
	}
	snapshot := experimentalLemmaReuseSnapshot(t, catalog.StatusUnassessed, catalog.StatusUnassessed, fullExperimentalReuseUses(), fullExperimentalReuseUses())

	admission, err := AdmitExperimentalLemmaReuse(snapshot, "target-problem", lemmaDomainProblem.ID, receiptBytes)
	if err != nil {
		t.Fatalf("AdmitExperimentalLemmaReuse(exact synthetic M4) error = %v, want nil", err)
	}
	summary := admission.Summary()
	if summary.Status != "STRUCTURALLY_VALIDATED_EXPERIMENTAL_PREFLIGHT_ONLY" || summary.EvidenceClass != "REOPENABLE_M0_SNAPSHOT_BYTES_M4_RECEIPT_STRUCTURE_AND_LOCAL_RIGHTS_PREFLIGHT" ||
		summary.M0SnapshotTrustBoundary != "CALLER_SUPPLIED_CANONICAL_DIGEST_ONLY" ||
		summary.M4ExecutionAuthentication != "STRUCTURAL_RECEIPT_VALIDATION_ONLY" {
		t.Fatalf("experimental admission status = %q/%q, want candidate-only preflight", summary.Status, summary.EvidenceClass)
	}
	if summary.TargetM0Status != catalog.StatusUnassessed || summary.LemmaM0Status != catalog.StatusUnassessed ||
		summary.TargetStatementAuditPassed || summary.LemmaStatementAuditPassed {
		t.Fatalf("experimental admission promoted an unreviewed M0 statement: target=%#v lemma=%#v", summary.TargetM0Status, summary.LemmaM0Status)
	}
	if summary.LocalProofAttemptDispatched || summary.TargetM0StatusPromoted || summary.DossierGatePromoted ||
		summary.SourceRightsGranted || summary.HumanStatementReviewPerformed {
		t.Fatalf("experimental admission claims a side effect or gate promotion: %#v", summary)
	}
	if summary.M4ReceiptSHA256 == "" || summary.LemmaProofSHA256 != receipt.ProofSHA256 || summary.LeanImports == nil ||
		len(summary.LeanImports) != 1 || summary.LeanImports[0] != "Init" {
		t.Fatalf("experimental admission lost exact M4 bindings: %#v", summary)
	}
	wantSnapshotPayload, err := snapshot.CanonicalPayload()
	if err != nil {
		t.Fatalf("Snapshot.CanonicalPayload() error = %v, want nil", err)
	}
	if !bytes.Equal(summary.M0SnapshotCanonicalPayload, wantSnapshotPayload) || summary.CatalogSnapshotSHA256 != snapshot.ContentSHA256 {
		t.Fatal("experimental admission did not retain the exact canonical M0 snapshot payload")
	}
	summary.M0SnapshotCanonicalPayload[0] ^= 0xff
	if bytes.Equal(admission.Summary().M0SnapshotCanonicalPayload, summary.M0SnapshotCanonicalPayload) {
		t.Fatal("Summary() exposed mutable canonical M0 snapshot bytes")
	}
}

func TestAdmitExperimentalLemmaReuseAllowsExplicitMathCaseAuthoredScopes(t *testing.T) {
	t.Parallel()

	lemmaDomainProblem, receipt := newSyntheticExecutionBoundAttemptReceipt(t, "PASSED")
	receiptBytes, err := json.Marshal(receipt)
	if err != nil {
		t.Fatal(err)
	}

	now := time.Date(2026, time.November, 1, 12, 0, 0, 0, time.UTC)
	localReuseUses := []catalog.SourceUse{
		catalog.UseLocalStorage,
		catalog.UseLocalComputation,
		catalog.UseIndex,
		catalog.UseLocalProofAttempt,
		catalog.UseDerivative,
	}
	ownerSource := func(id string, marker byte) catalog.SourceVersion {
		return catalog.SourceVersion{
			ID: id, URL: "local://mathcase-authored/" + id, ItemLocator: "exact local statement " + id,
			Lane: catalog.LaneMathCaseAuthored, Revision: "owner-authored-1", RetrievedAt: now,
			ContentSHA256: strings.Repeat(string(marker), 64), AuthorOrHolder: "MathCase owner",
			License:          "OWNER_AUTHORIZATION_LOCAL_ONLY",
			UsePolicyVersion: catalog.MathCaseAuthoredUsePolicyV2,
			TermsNote:        "Owner-reviewed local storage, computation, indexing, proof-attempt, and derivative use.",
			Attribution:      "MathCase-authored synthetic theorem.", AllowedUses: append([]catalog.SourceUse(nil), localReuseUses...),
			RightsReviewerID: "owner", RightsReviewedAt: now, RightsEvidenceID: "owner-rights-" + id, Rights: catalog.RightsCleared,
		}
	}
	target := catalog.Problem{
		ID: "target-problem", Title: "Synthetic owner-authored target", InformalStatement: "A synthetic target statement.",
		LeanStatement: "True", Status: catalog.StatusUnassessed, SourceIDs: []string{"target-source"},
	}
	lemma := catalog.Problem{
		ID: lemmaDomainProblem.ID, Title: "Synthetic owner-authored checked lemma", InformalStatement: lemmaDomainProblem.Statement,
		LeanStatement: lemmaDomainProblem.LeanStatement, Status: catalog.StatusUnassessed, SourceIDs: []string{"lemma-source"},
	}
	snapshot, err := catalog.NewSnapshot(now, []catalog.SourceVersion{
		ownerSource("target-source", 'a'),
		ownerSource("lemma-source", 'b'),
	}, []catalog.Problem{target, lemma})
	if err != nil {
		t.Fatalf("NewSnapshot(owner-authored local-use scope) error = %v, want nil", err)
	}

	admission, err := AdmitExperimentalLemmaReuse(snapshot, target.ID, lemma.ID, receiptBytes)
	if err != nil {
		t.Fatalf("AdmitExperimentalLemmaReuse(explicit owner-authored local-use scope) error = %v, want nil", err)
	}
	summary := admission.Summary()
	if summary.Status != "STRUCTURALLY_VALIDATED_EXPERIMENTAL_PREFLIGHT_ONLY" ||
		summary.TargetM0Status != catalog.StatusUnassessed || summary.LemmaM0Status != catalog.StatusUnassessed ||
		summary.LocalProofAttemptDispatched || summary.SourceRightsGranted || summary.DossierGatePromoted {
		t.Fatalf("owner-authored source admission changed status, rights, or gates: %#v", summary)
	}
	wantRequiredUses := []catalog.SourceUse{
		catalog.UseDerivative,
		catalog.UseIndex,
		catalog.UseLocalProofAttempt,
		catalog.UseLocalStorage,
	}
	for _, sourceCase := range []struct {
		bindings       []ExperimentalLemmaReuseSourceBinding
		sourceID       string
		contentSHA256  string
		rightsEvidence string
	}{
		{bindings: summary.TargetSources, sourceID: "target-source", contentSHA256: strings.Repeat("a", 64), rightsEvidence: "owner-rights-target-source"},
		{bindings: summary.LemmaSources, sourceID: "lemma-source", contentSHA256: strings.Repeat("b", 64), rightsEvidence: "owner-rights-lemma-source"},
	} {
		if len(sourceCase.bindings) != 1 {
			t.Fatalf("owner-authored source bindings = %#v, want one exact source binding", sourceCase.bindings)
		}
		binding := sourceCase.bindings[0]
		if binding.SourceID != sourceCase.sourceID || binding.Revision != "owner-authored-1" ||
			binding.ContentSHA256 != sourceCase.contentSHA256 || binding.RightsEvidence != sourceCase.rightsEvidence ||
			len(binding.RequiredUses) != len(wantRequiredUses) {
			t.Fatalf("owner-authored source binding omitted exact scope evidence: %#v", binding)
		}
		for index, want := range wantRequiredUses {
			if binding.RequiredUses[index] != want {
				t.Fatalf("owner-authored required uses = %v, want %v", binding.RequiredUses, wantRequiredUses)
			}
		}
	}

	limitedSources := append([]catalog.SourceVersion(nil), snapshot.Sources...)
	for index := range limitedSources {
		if limitedSources[index].ID == "lemma-source" {
			limitedSources[index].AllowedUses = []catalog.SourceUse{
				catalog.UseLocalStorage,
				catalog.UseLocalComputation,
				catalog.UseLocalProofAttempt,
			}
			limitedSources[index].UsePolicyVersion = ""
		}
	}
	limitedSnapshot, err := catalog.NewSnapshot(now, limitedSources, snapshot.Problems)
	if err != nil {
		t.Fatalf("NewSnapshot(owner-authored source without reuse permission) error = %v, want nil", err)
	}
	if _, err := AdmitExperimentalLemmaReuse(limitedSnapshot, target.ID, lemma.ID, receiptBytes); err == nil ||
		!strings.Contains(err.Error(), `M0 source "lemma-source" is not cleared for INDEX`) {
		t.Fatalf("AdmitExperimentalLemmaReuse(owner-authored source without explicit index scope) error = %v, want fail-closed refusal", err)
	}
}

func TestExperimentalLemmaReuseRejectsMutatedRetainedM0SnapshotPayload(t *testing.T) {
	lemmaProblem, receipt := newSyntheticExecutionBoundAttemptReceipt(t, "PASSED")
	receiptBytes, err := json.Marshal(receipt)
	if err != nil {
		t.Fatal(err)
	}
	snapshot := experimentalLemmaReuseSnapshot(t, catalog.StatusUnassessed, catalog.StatusUnassessed, fullExperimentalReuseUses(), fullExperimentalReuseUses())
	admission, err := AdmitExperimentalLemmaReuse(snapshot, "target-problem", lemmaProblem.ID, receiptBytes)
	if err != nil {
		t.Fatalf("AdmitExperimentalLemmaReuse() error = %v, want nil", err)
	}
	admission.summary.M0SnapshotCanonicalPayload = json.RawMessage(`{}`)
	if _, err := admission.BuildTargetProofBody("by\n  exact " + ExperimentalLemmaReuseTargetReference); err == nil || !strings.Contains(err.Error(), "internally inconsistent") {
		t.Fatalf("BuildTargetProofBody(mutated retained M0 payload) error = %v, want fail-closed refusal", err)
	}
}

func TestAdmitExperimentalLemmaReuseRejectsUnsupportedSnapshotSchema(t *testing.T) {
	lemmaProblem, receipt := newSyntheticExecutionBoundAttemptReceipt(t, "PASSED")
	receiptBytes, err := json.Marshal(receipt)
	if err != nil {
		t.Fatal(err)
	}
	snapshot := experimentalLemmaReuseSnapshot(t, catalog.StatusUnassessed, catalog.StatusUnassessed, fullExperimentalReuseUses(), fullExperimentalReuseUses())
	snapshot.SchemaVersion = "mathcase-catalog-v999"
	if _, err := AdmitExperimentalLemmaReuse(snapshot, "target-problem", lemmaProblem.ID, receiptBytes); err == nil || !strings.Contains(err.Error(), "unsupported snapshot schema") {
		t.Fatalf("AdmitExperimentalLemmaReuse(unsupported schema) error = %v, want schema refusal", err)
	}
}

func TestExperimentalLemmaReuseBuildsTargetProofFromExactM4Body(t *testing.T) {
	lemmaProblem, receipt := newSyntheticExecutionBoundAttemptReceipt(t, "PASSED")
	receiptBytes, err := json.Marshal(receipt)
	if err != nil {
		t.Fatal(err)
	}
	snapshot := experimentalLemmaReuseSnapshot(t, catalog.StatusUnassessed, catalog.StatusUnassessed, fullExperimentalReuseUses(), fullExperimentalReuseUses())
	admission, err := AdmitExperimentalLemmaReuse(snapshot, "target-problem", lemmaProblem.ID, receiptBytes)
	if err != nil {
		t.Fatalf("AdmitExperimentalLemmaReuse(exact synthetic M4) error = %v, want nil", err)
	}
	localName, err := admission.LemmaLocalName()
	if err != nil {
		t.Fatalf("LemmaLocalName(valid admission) error = %v, want nil", err)
	}
	body, err := admission.BuildTargetProofBody("by\n  exact " + ExperimentalLemmaReuseTargetReference)
	if err != nil {
		t.Fatalf("BuildTargetProofBody(exact M4 proof and target reference) error = %v, want nil", err)
	}
	want := "by\nhave " + localName + " : (True) := by\n  exact True.intro\nexact " + localName
	if body != want {
		t.Fatalf("BuildTargetProofBody(exact M4 proof and target reference) = %q, want %q", body, want)
	}
	if _, err := admission.BuildTargetProofBody("by\n  run_tac unsafe\n  exact " + ExperimentalLemmaReuseTargetReference); err == nil || !strings.Contains(err.Error(), "blocked command") {
		t.Fatalf("BuildTargetProofBody(blocked target proof) error = %v, want blocked-command refusal", err)
	}
	if _, err := admission.BuildTargetProofBody("by\n  trivial"); err == nil || !strings.Contains(err.Error(), "reference the admitted lemma token") {
		t.Fatalf("BuildTargetProofBody(independent target proof) error = %v, want explicit-lemma-reference refusal", err)
	}
	if _, err := (ExperimentalLemmaReuseAdmission{}).BuildTargetProofBody("by\n  trivial"); err == nil {
		t.Fatal("BuildTargetProofBody(zero admission) accepted an unbound lemma capability")
	}
}

func TestExperimentalLemmaReusePreservesLemmaTheoremBinders(t *testing.T) {
	lemmaProblem := domain.MathProblem{
		ID: "synthetic-attempt", Statement: "Truth is true.",
		LeanStatement: "theorem lemma (n : Nat) : n = n",
	}
	lemmaProblem, receipt := newSyntheticExecutionBoundAttemptReceiptFor(t, "PASSED", lemmaProblem, "by\n  rfl")
	receiptBytes, err := json.Marshal(receipt)
	if err != nil {
		t.Fatal(err)
	}
	snapshot := experimentalLemmaReuseSnapshotWithStatements(t,
		catalog.StatusUnassessed, catalog.StatusUnassessed,
		fullExperimentalReuseUses(), fullExperimentalReuseUses(),
		"theorem target (n : Nat) : n = n", lemmaProblem.LeanStatement,
	)
	admission, err := AdmitExperimentalLemmaReuse(snapshot, "target-problem", lemmaProblem.ID, receiptBytes)
	if err != nil {
		t.Fatalf("AdmitExperimentalLemmaReuse(binder lemma) error = %v, want nil", err)
	}
	body, err := admission.BuildTargetProofBody("by\n  exact " + ExperimentalLemmaReuseTargetReference + " n")
	if err != nil {
		t.Fatalf("BuildTargetProofBody(binder lemma) error = %v, want nil", err)
	}
	localName, err := admission.LemmaLocalName()
	if err != nil {
		t.Fatal(err)
	}
	wantDeclaration := "have " + localName + " (n : Nat) : n = n := by"
	if !strings.Contains(body, wantDeclaration) || !strings.Contains(body, "exact "+localName+" n") {
		t.Fatalf("BuildTargetProofBody(binder lemma) = %q; want declaration %q and explicit target use", body, wantDeclaration)
	}
}

func TestExperimentalLemmaReuseTargetAttemptFailsClosedBeforeDispatch(t *testing.T) {
	lemmaProblem, receipt := newSyntheticExecutionBoundAttemptReceipt(t, "PASSED")
	receiptBytes, err := json.Marshal(receipt)
	if err != nil {
		t.Fatal(err)
	}
	snapshot := experimentalLemmaReuseSnapshot(t, catalog.StatusUnassessed, catalog.StatusUnassessed, fullExperimentalReuseUses(), fullExperimentalReuseUses())
	admission, err := AdmitExperimentalLemmaReuse(snapshot, "target-problem", lemmaProblem.ID, receiptBytes)
	if err != nil {
		t.Fatalf("AdmitExperimentalLemmaReuse(exact synthetic M4) error = %v, want nil", err)
	}
	verifier := LeanVerifier{Imports: []string{"Mathlib.Data.Nat.Prime.Basic"}, ReceiptRoot: t.TempDir()}
	attempt, err := admission.RunTargetAttempt(context.Background(), verifier, "by\n  trivial")
	if err == nil || !strings.Contains(err.Error(), "Init-only imports") {
		t.Fatalf("RunTargetAttempt(non-Init imports) = (%#v, %v), want pre-dispatch import-policy refusal", attempt, err)
	}
	if attempt.LocalProofAttemptDispatched || attempt.TargetM0StatusPromoted || attempt.DossierGatePromoted || attempt.SourceRightsGranted || attempt.HumanStatementReviewPerformed {
		t.Fatalf("RunTargetAttempt(preflight refusal) reports dispatch or promotion: %#v", attempt)
	}
}

func TestExperimentalLemmaReusePassingSyntheticReceiptRemainsCandidateOnly(t *testing.T) {
	lemmaProblem, receipt := newSyntheticExecutionBoundAttemptReceipt(t, "PASSED")
	dockerPath := filepath.Join(t.TempDir(), "docker.exe")
	if err := os.WriteFile(dockerPath, []byte("synthetic Docker identity; never executed"), 0o600); err != nil {
		t.Fatal(err)
	}
	// The verifier compares the canonical spelling of the executable's path. A temporary folder
	// reached through a short (8.3) or linked name has a different canonical spelling, so the
	// receipt is given the one the verifier will compute.
	dockerPath, err := filepath.EvalSymlinks(dockerPath)
	if err != nil {
		t.Fatal(err)
	}
	receipt.SandboxExecution.DockerExecutable = dockerPath
	receipt.SandboxExecution.CommandArgv[0] = dockerPath
	receipt.LeanVersionCheck.Execution.DockerExecutable = dockerPath
	receipt.LeanVersionCheck.Execution.CommandArgv[0] = dockerPath
	receiptBytes, err := json.Marshal(receipt)
	if err != nil {
		t.Fatal(err)
	}
	snapshot := experimentalLemmaReuseSnapshot(t, catalog.StatusUnassessed, catalog.StatusUnassessed, fullExperimentalReuseUses(), fullExperimentalReuseUses())
	admission, err := AdmitExperimentalLemmaReuse(snapshot, "target-problem", lemmaProblem.ID, receiptBytes)
	if err != nil {
		t.Fatalf("AdmitExperimentalLemmaReuse(exact synthetic M4) error = %v, want nil", err)
	}
	receiptRoot := t.TempDir()
	verifier := LeanVerifier{
		DockerExecutable: dockerPath, SandboxImage: receipt.ExecutionImage,
		SnapshotManifestPath: receipt.SnapshotManifestPath, ReceiptRoot: receiptRoot,
		ExpectedToolchain: receipt.Toolchain, Imports: []string{"Init"},
	}
	verify := func(_ context.Context, problem domain.MathProblem, proof string) (Verification, error) {
		targetReceipt := receipt
		targetReceipt.EvidenceID = "synthetic-reuse-target"
		targetReceipt.ProblemID = problem.ID
		targetReceipt.InputProof = proof
		targetReceipt.ProblemStatementSHA256, err = domain.ProblemStatementDigest(problem.ID, problem.Statement, problem.LeanStatement)
		if err != nil {
			return Verification{}, err
		}
		targetReceipt.ProofSHA256 = digestHex([]byte(proof))
		proofBody, normalizeErr := normalizeLeanProof(proof)
		if normalizeErr != nil {
			return Verification{}, normalizeErr
		}
		targetReceipt.GeneratedSource = generatedLeanSource(problem.LeanStatement, proofBody, targetReceipt.Imports)
		targetReceipt.GeneratedSourceSHA256 = digestHex([]byte(targetReceipt.GeneratedSource))
		oldContainer := targetReceipt.SandboxExecution.ContainerName
		targetReceipt.SandboxExecution.ContainerName = "mathcase-synthetic-reuse-target"
		for index, argument := range targetReceipt.SandboxExecution.CommandArgv {
			if argument == oldContainer {
				targetReceipt.SandboxExecution.CommandArgv[index] = targetReceipt.SandboxExecution.ContainerName
			}
		}
		targetBytes, marshalErr := json.Marshal(targetReceipt)
		if marshalErr != nil {
			return Verification{}, marshalErr
		}
		if writeErr := os.WriteFile(filepath.Join(receiptRoot, targetReceipt.EvidenceID+".json"), targetBytes, 0o600); writeErr != nil {
			return Verification{}, writeErr
		}
		return Verification{KernelPassed: true, AxiomsPassed: true, EvidenceID: targetReceipt.EvidenceID, Summary: "synthetic receipt reader fixture"}, nil
	}
	attempt, err := admission.runTargetAttempt(context.Background(), verifier, "by\n  exact "+ExperimentalLemmaReuseTargetReference, verify)
	if err != nil {
		t.Fatalf("runTargetAttempt(synthetic passing receipt) error = %v, want nil", err)
	}
	if attempt.Status != "EXPERIMENTAL_TARGET_PROOF_M4_PASS_CANDIDATE_ONLY" || attempt.TargetM4Status != "PASSED" ||
		!attempt.TargetM4KernelPassed || !attempt.TargetM4AxiomsPassed || attempt.TargetM4ReceiptSHA256 == "" {
		t.Fatalf("runTargetAttempt(synthetic passing receipt) = %#v, want structurally reopened candidate-only pass", attempt)
	}
	if attempt.TargetM0Status != catalog.StatusUnassessed || attempt.TargetM0StatusPromoted || attempt.DossierGatePromoted ||
		attempt.SourceRightsGranted || attempt.HumanStatementReviewPerformed {
		t.Fatalf("passing synthetic reuse promoted M0, source rights, human review, or dossier state: %#v", attempt)
	}
	if attempt.Admission.TargetM0Status != catalog.StatusUnassessed || attempt.Admission.TargetM0StatusPromoted ||
		attempt.Admission.DossierGatePromoted || attempt.Admission.SourceRightsGranted || attempt.Admission.HumanStatementReviewPerformed {
		t.Fatalf("passing synthetic reuse changed admission status or gates: %#v", attempt.Admission)
	}
}

func TestAdmitExperimentalLemmaReuseRejectsMissingRightsByM0Source(t *testing.T) {
	lemmaDomainProblem, receipt := newSyntheticExecutionBoundAttemptReceipt(t, "PASSED")
	receiptBytes, err := json.Marshal(receipt)
	if err != nil {
		t.Fatal(err)
	}

	tests := []struct {
		name        string
		lemmaStatus catalog.ProblemStatus
		targetUses  []catalog.SourceUse
		lemmaUses   []catalog.SourceUse
		wantErr     string
	}{
		{name: "target proof-attempt scope", lemmaStatus: catalog.StatusUnassessed, targetUses: []catalog.SourceUse{catalog.UseLocalStorage, catalog.UseIndex, catalog.UseLocalComputation}, lemmaUses: fullExperimentalReuseUses(), wantErr: "LOCAL_PROOF_ATTEMPT"},
		{name: "lemma derivative scope", lemmaStatus: catalog.StatusUnassessed, targetUses: fullExperimentalReuseUses(), lemmaUses: []catalog.SourceUse{catalog.UseLocalStorage, catalog.UseIndex, catalog.UseLocalProofAttempt}, wantErr: "DERIVATIVE"},
		{name: "falsified M0 lemma status", lemmaStatus: catalog.StatusFalsified, targetUses: fullExperimentalReuseUses(), lemmaUses: fullExperimentalReuseUses(), wantErr: "incompatible M0 epistemic status"},
	}
	for _, test := range tests {
		t.Run(test.name, func(t *testing.T) {
			t.Parallel()
			snapshot := experimentalLemmaReuseSnapshot(t, catalog.StatusUnassessed, test.lemmaStatus, test.targetUses, test.lemmaUses)
			_, err := AdmitExperimentalLemmaReuse(snapshot, "target-problem", lemmaDomainProblem.ID, receiptBytes)
			if err == nil || !strings.Contains(err.Error(), test.wantErr) {
				t.Fatalf("AdmitExperimentalLemmaReuse() error = %v, want error containing %q", err, test.wantErr)
			}
		})
	}
}

func TestAdmitExperimentalLemmaReuseRejectsM4ReceiptForDifferentStatement(t *testing.T) {
	lemmaDomainProblem, receipt := newSyntheticExecutionBoundAttemptReceipt(t, "PASSED")
	receiptBytes, err := json.Marshal(receipt)
	if err != nil {
		t.Fatal(err)
	}
	snapshot := experimentalLemmaReuseSnapshot(t, catalog.StatusUnassessed, catalog.StatusUnassessed, fullExperimentalReuseUses(), fullExperimentalReuseUses())
	for index := range snapshot.Problems {
		if snapshot.Problems[index].ID == lemmaDomainProblem.ID {
			snapshot.Problems[index].LeanStatement = "False"
		}
	}
	snapshot, err = catalog.NewSnapshot(time.Date(2026, time.November, 1, 12, 0, 0, 0, time.UTC), snapshot.Sources, snapshot.Problems)
	if err != nil {
		t.Fatalf("NewSnapshot(changed lemma statement) error = %v, want nil", err)
	}
	if _, err := AdmitExperimentalLemmaReuse(snapshot, "target-problem", lemmaDomainProblem.ID, receiptBytes); err == nil || !strings.Contains(err.Error(), "statement digest does not match") {
		t.Fatalf("AdmitExperimentalLemmaReuse(misbound M4) error = %v, want exact-statement refusal", err)
	}
}

func experimentalLemmaReuseSnapshot(t *testing.T, targetStatus, lemmaStatus catalog.ProblemStatus, targetUses, lemmaUses []catalog.SourceUse) catalog.Snapshot {
	t.Helper()
	return experimentalLemmaReuseSnapshotWithStatements(t, targetStatus, lemmaStatus, targetUses, lemmaUses, "True", "True")
}

func experimentalLemmaReuseSnapshotWithStatements(t *testing.T, targetStatus, lemmaStatus catalog.ProblemStatus, targetUses, lemmaUses []catalog.SourceUse, targetLean, lemmaLean string) catalog.Snapshot {
	t.Helper()
	now := time.Date(2026, time.November, 1, 12, 0, 0, 0, time.UTC)
	source := func(id string, uses []catalog.SourceUse, marker byte) catalog.SourceVersion {
		return catalog.SourceVersion{
			ID: id, URL: "https://example.test/" + id, ItemLocator: "item " + id,
			Lane: catalog.LaneMathlibProofPairs, Revision: "revision-1", RetrievedAt: now,
			ContentSHA256: strings.Repeat(string(marker), 64), AuthorOrHolder: "Synthetic test rights holder",
			License: "Apache-2.0", LicenseTermsURL: "https://www.apache.org/licenses/LICENSE-2.0",
			TermsNote:   "Synthetic test rights permit local lemma admission only.",
			Attribution: "Synthetic test source, Apache-2.0.", AllowedUses: uses,
			RightsReviewerID: "synthetic-reviewer", RightsReviewedAt: now,
			RightsEvidenceID: "rights-" + id, Rights: catalog.RightsCleared,
		}
	}
	target := catalog.Problem{
		ID: "target-problem", Title: "Synthetic target", InformalStatement: "A target statement.",
		LeanStatement: targetLean, Status: targetStatus, SourceIDs: []string{"target-source"},
	}
	lemma := catalog.Problem{
		ID: "synthetic-attempt", Title: "Synthetic checked lemma", InformalStatement: "Truth is true.",
		LeanStatement: lemmaLean, Status: lemmaStatus, SourceIDs: []string{"lemma-source"},
	}
	snapshot, err := catalog.NewSnapshot(now, []catalog.SourceVersion{
		source("target-source", targetUses, 'a'),
		source("lemma-source", lemmaUses, 'b'),
	}, []catalog.Problem{target, lemma})
	if err != nil {
		t.Fatalf("NewSnapshot() error = %v, want nil", err)
	}
	return snapshot
}

func fullExperimentalReuseUses() []catalog.SourceUse {
	return []catalog.SourceUse{
		catalog.UseLocalStorage,
		catalog.UseIndex,
		catalog.UseLocalProofAttempt,
		catalog.UseDerivative,
	}
}
