package solver

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"path/filepath"
	"reflect"
	"sort"
	"strings"

	"github.com/DarthCeltic/MathCase/internal/catalog"
	"github.com/DarthCeltic/MathCase/internal/domain"
)

const ExperimentalLemmaReuseSchemaVersion = "mathcase-experimental-lemma-reuse-admission-v2"

const ExperimentalLemmaReuseTargetReference = "{{MATHCASE_REUSED_LEMMA}}"

var experimentalLemmaReuseUses = []catalog.SourceUse{
	catalog.UseLocalStorage,
	catalog.UseIndex,
	catalog.UseLocalProofAttempt,
	catalog.UseDerivative,
}

// ExperimentalLemmaReuseSourceBinding records the exact M0 source version
// whose explicit permissions were reopened for an experimental lemma use.
type ExperimentalLemmaReuseSourceBinding struct {
	SourceID       string              `json:"source_id"`
	Revision       string              `json:"revision"`
	ContentSHA256  string              `json:"content_sha256"`
	RightsEvidence string              `json:"rights_evidence_id"`
	RequiredUses   []catalog.SourceUse `json:"required_uses"`
}

// ExperimentalLemmaReuseSummary is a preflight record only. It is not an M0
// status update, M4 result for the target, M8 dossier, or source-rights grant.
type ExperimentalLemmaReuseSummary struct {
	SchemaVersion                 string                                `json:"schema_version"`
	Status                        string                                `json:"status"`
	EvidenceClass                 string                                `json:"evidence_class"`
	M0SnapshotTrustBoundary       string                                `json:"m0_snapshot_trust_boundary"`
	M0SnapshotCanonicalPayload    json.RawMessage                       `json:"m0_snapshot_canonical_payload"`
	TargetProblemID               string                                `json:"target_problem_id"`
	TargetM0Status                catalog.ProblemStatus                 `json:"target_m0_status"`
	TargetStatementAuditPassed    bool                                  `json:"target_statement_audit_passed"`
	LemmaProblemID                string                                `json:"lemma_problem_id"`
	LemmaM0Status                 catalog.ProblemStatus                 `json:"lemma_m0_status"`
	LemmaStatementAuditPassed     bool                                  `json:"lemma_statement_audit_passed"`
	CatalogSnapshotSHA256         string                                `json:"catalog_snapshot_sha256"`
	LemmaStatementSHA256          string                                `json:"lemma_statement_sha256"`
	M4ReceiptSHA256               string                                `json:"m4_receipt_sha256"`
	M4EvidenceID                  string                                `json:"m4_evidence_id"`
	M4ExecutionAuthentication     string                                `json:"m4_execution_authentication"`
	LemmaProofSHA256              string                                `json:"lemma_proof_sha256"`
	LemmaGeneratedSourceSHA256    string                                `json:"lemma_generated_source_sha256"`
	LeanImports                   []string                              `json:"lean_imports"`
	DependencyPolicy              string                                `json:"dependency_policy"`
	TargetSources                 []ExperimentalLemmaReuseSourceBinding `json:"target_sources"`
	LemmaSources                  []ExperimentalLemmaReuseSourceBinding `json:"lemma_sources"`
	LocalProofAttemptDispatched   bool                                  `json:"local_proof_attempt_dispatched"`
	TargetM0StatusPromoted        bool                                  `json:"target_m0_status_promoted"`
	DossierGatePromoted           bool                                  `json:"dossier_gate_promoted"`
	SourceRightsGranted           bool                                  `json:"source_rights_granted"`
	HumanStatementReviewPerformed bool                                  `json:"human_statement_review_performed"`
}

// ExperimentalLemmaReuseAdmission is an opaque M4- and M0-bound capability
// for a later experimental consumer. It cannot be passed to the production
// poser or dossier APIs, which require their own typed evidence.
type ExperimentalLemmaReuseAdmission struct {
	summary         ExperimentalLemmaReuseSummary
	snapshotPayload []byte
	m0Snapshot      catalog.Snapshot
	openM4          OpenedLeanVerificationReceipt
	target          catalog.Problem
	lemma           catalog.Problem
}

// ExperimentalLemmaReuseAttempt records one target verification that replays
// the exact M4 lemma proof body locally inside the target proof. A pass is an
// experimental proof result only; it does not review or promote either M0
// statement or any dossier gate.
type ExperimentalLemmaReuseAttempt struct {
	SchemaVersion                   string                        `json:"schema_version"`
	Status                          string                        `json:"status"`
	EvidenceClass                   string                        `json:"evidence_class"`
	Admission                       ExperimentalLemmaReuseSummary `json:"admission"`
	TargetProblemID                 string                        `json:"target_problem_id"`
	TargetM0Status                  catalog.ProblemStatus         `json:"target_m0_status"`
	TargetStatementAuditPassed      bool                          `json:"target_statement_audit_passed"`
	TargetStatementSHA256           string                        `json:"target_statement_sha256"`
	LemmaProblemID                  string                        `json:"lemma_problem_id"`
	LemmaM4ReceiptSHA256            string                        `json:"lemma_m4_receipt_sha256"`
	LemmaProofSHA256                string                        `json:"lemma_proof_sha256"`
	LemmaLocalName                  string                        `json:"lemma_local_name"`
	LemmaReferencedInTargetBody     bool                          `json:"lemma_referenced_in_target_body"`
	LemmaDependencyAblationDone     bool                          `json:"lemma_dependency_ablation_performed"`
	CandidateProofSHA256            string                        `json:"candidate_proof_sha256"`
	TargetM4EvidenceID              string                        `json:"target_m4_evidence_id,omitempty"`
	TargetM4ReceiptSHA256           string                        `json:"target_m4_receipt_sha256,omitempty"`
	TargetM4Status                  string                        `json:"target_m4_status,omitempty"`
	TargetM4ExecutionAuthentication string                        `json:"target_m4_execution_authentication"`
	TargetM4KernelPassed            bool                          `json:"target_m4_kernel_passed"`
	TargetM4AxiomsPassed            bool                          `json:"target_m4_axioms_passed"`
	TargetLeanImage                 string                        `json:"target_lean_image,omitempty"`
	TargetSnapshotID                string                        `json:"target_snapshot_id,omitempty"`
	TargetSnapshotManifestSHA256    string                        `json:"target_snapshot_manifest_sha256,omitempty"`
	VerifierSummary                 string                        `json:"verifier_summary,omitempty"`
	LocalProofAttemptDispatched     bool                          `json:"local_proof_attempt_dispatched"`
	TargetM0StatusPromoted          bool                          `json:"target_m0_status_promoted"`
	DossierGatePromoted             bool                          `json:"dossier_gate_promoted"`
	SourceRightsGranted             bool                          `json:"source_rights_granted"`
	HumanStatementReviewPerformed   bool                          `json:"human_statement_review_performed"`
}

// AdmitExperimentalLemmaReuse validates exact M0 bindings, the strict internal
// structure of a passed M4 receipt for the lemma's formal proposition,
// Init-only imports, and source permission for storage, indexing, local proof
// attempts, and derivatives. Receipt bytes are caller-supplied and the reader
// does not authenticate their execution origin. Admission has no side effects
// and does not dispatch a target proof attempt.
func AdmitExperimentalLemmaReuse(
	snapshot catalog.Snapshot,
	targetProblemID string,
	lemmaProblemID string,
	lemmaM4Receipt []byte,
) (ExperimentalLemmaReuseAdmission, error) {
	if err := snapshot.Validate(); err != nil {
		return ExperimentalLemmaReuseAdmission{}, fmt.Errorf("solver: validate experimental lemma M0 snapshot: %w", err)
	}
	claimedSnapshotDigest := snapshot.ContentSHA256
	canonicalSnapshot, err := catalog.NewSnapshot(snapshot.CapturedAt, snapshot.Sources, snapshot.Problems)
	if err != nil {
		return ExperimentalLemmaReuseAdmission{}, fmt.Errorf("solver: validate experimental lemma M0 snapshot: %w", err)
	}
	if canonicalSnapshot.ContentSHA256 != claimedSnapshotDigest {
		return ExperimentalLemmaReuseAdmission{}, errors.New("solver: experimental lemma M0 snapshot digest does not match its canonical content")
	}
	snapshot = canonicalSnapshot
	snapshotPayload, err := snapshot.CanonicalPayload()
	if err != nil {
		return ExperimentalLemmaReuseAdmission{}, fmt.Errorf("solver: retain canonical experimental lemma M0 snapshot: %w", err)
	}
	if targetProblemID == "" || lemmaProblemID == "" || targetProblemID == lemmaProblemID {
		return ExperimentalLemmaReuseAdmission{}, errors.New("solver: experimental lemma reuse requires distinct target and lemma problem IDs")
	}
	target, targetOK := catalogProblemByID(snapshot, targetProblemID)
	lemma, lemmaOK := catalogProblemByID(snapshot, lemmaProblemID)
	if !targetOK || !lemmaOK {
		return ExperimentalLemmaReuseAdmission{}, errors.New("solver: experimental lemma target and lemma must both exist in the exact M0 snapshot")
	}
	if !isFormalTheoremProblem(target) || !isFormalTheoremProblem(lemma) {
		return ExperimentalLemmaReuseAdmission{}, errors.New("solver: experimental lemma reuse requires theorem problems with exact Lean statements")
	}
	if target.Status == catalog.StatusProven || target.Status == catalog.StatusFalsified || lemma.Status == catalog.StatusFalsified {
		return ExperimentalLemmaReuseAdmission{}, errors.New("solver: experimental lemma target or lemma has an incompatible M0 epistemic status")
	}
	if err := requireExperimentalLemmaSourceUses(snapshot, target); err != nil {
		return ExperimentalLemmaReuseAdmission{}, fmt.Errorf("solver: target source use: %w", err)
	}
	if err := requireExperimentalLemmaSourceUses(snapshot, lemma); err != nil {
		return ExperimentalLemmaReuseAdmission{}, fmt.Errorf("solver: lemma source use: %w", err)
	}

	formalLemma := domain.MathProblem{
		ID:            lemma.ID,
		Title:         lemma.Title,
		Statement:     lemma.InformalStatement,
		LeanStatement: lemma.LeanStatement,
		M0Status:      string(lemma.Status),
		SourceIDs:     append([]string(nil), lemma.SourceIDs...),
	}
	opened, err := OpenLeanVerificationReceipt(lemmaM4Receipt, formalLemma)
	if err != nil {
		return ExperimentalLemmaReuseAdmission{}, fmt.Errorf("solver: reopen exact lemma M4 receipt: %w", err)
	}
	imports := opened.Imports()
	if len(imports) != 1 || imports[0] != "Init" {
		return ExperimentalLemmaReuseAdmission{}, errors.New("solver: experimental lemma reuse currently requires an Init-only M4 receipt; imported-source closure is not admitted")
	}
	if opened.Toolchain() != "leanprover/lean4:v4.33.1" || !strings.Contains(opened.LeanVersion(), "(version 4.33.1,") {
		return ExperimentalLemmaReuseAdmission{}, errors.New("solver: experimental lemma M4 receipt must use the pinned Lean 4.33.1 toolchain")
	}
	statementSHA, err := domain.ProblemStatementDigest(lemma.ID, lemma.InformalStatement, lemma.LeanStatement)
	if err != nil {
		return ExperimentalLemmaReuseAdmission{}, fmt.Errorf("solver: digest exact lemma statement: %w", err)
	}
	if !opened.IsValid() || opened.ProblemID() != lemma.ID || opened.ProblemStatementSHA256() != statementSHA {
		return ExperimentalLemmaReuseAdmission{}, errors.New("solver: opened lemma M4 capability does not match the exact M0 formal statement")
	}
	summary := ExperimentalLemmaReuseSummary{
		SchemaVersion:                 ExperimentalLemmaReuseSchemaVersion,
		Status:                        "STRUCTURALLY_VALIDATED_EXPERIMENTAL_PREFLIGHT_ONLY",
		EvidenceClass:                 "REOPENABLE_M0_SNAPSHOT_BYTES_M4_RECEIPT_STRUCTURE_AND_LOCAL_RIGHTS_PREFLIGHT",
		M0SnapshotTrustBoundary:       "CALLER_SUPPLIED_CANONICAL_DIGEST_ONLY",
		M0SnapshotCanonicalPayload:    append(json.RawMessage(nil), snapshotPayload...),
		TargetProblemID:               target.ID,
		TargetM0Status:                target.Status,
		TargetStatementAuditPassed:    target.StatementAudit.Passed,
		LemmaProblemID:                lemma.ID,
		LemmaM0Status:                 lemma.Status,
		LemmaStatementAuditPassed:     lemma.StatementAudit.Passed,
		CatalogSnapshotSHA256:         snapshot.ContentSHA256,
		LemmaStatementSHA256:          statementSHA,
		M4ReceiptSHA256:               opened.ReceiptSHA256(),
		M4EvidenceID:                  opened.EvidenceID(),
		M4ExecutionAuthentication:     "STRUCTURAL_RECEIPT_VALIDATION_ONLY",
		LemmaProofSHA256:              opened.ProofInputSHA256(),
		LemmaGeneratedSourceSHA256:    opened.GeneratedSourceSHA256(),
		LeanImports:                   imports,
		DependencyPolicy:              "INIT_ONLY; other imports require an explicit source-bound transitive dependency review",
		TargetSources:                 experimentalLemmaSourceBindings(snapshot, target),
		LemmaSources:                  experimentalLemmaSourceBindings(snapshot, lemma),
		LocalProofAttemptDispatched:   false,
		TargetM0StatusPromoted:        false,
		DossierGatePromoted:           false,
		SourceRightsGranted:           false,
		HumanStatementReviewPerformed: false,
	}
	return ExperimentalLemmaReuseAdmission{
		summary: summary, snapshotPayload: append([]byte(nil), snapshotPayload...), m0Snapshot: snapshot,
		openM4: opened, target: target, lemma: lemma,
	}, nil
}

func (a ExperimentalLemmaReuseAdmission) validate() error {
	if !a.openM4.IsValid() || a.summary.SchemaVersion != ExperimentalLemmaReuseSchemaVersion ||
		a.summary.Status != "STRUCTURALLY_VALIDATED_EXPERIMENTAL_PREFLIGHT_ONLY" ||
		a.summary.M4ExecutionAuthentication != "STRUCTURAL_RECEIPT_VALIDATION_ONLY" ||
		a.summary.TargetProblemID != a.target.ID || a.summary.LemmaProblemID != a.lemma.ID ||
		a.openM4.ProblemID() != a.lemma.ID || a.summary.M4ReceiptSHA256 != a.openM4.ReceiptSHA256() ||
		a.summary.M4EvidenceID != a.openM4.EvidenceID() || len(a.snapshotPayload) == 0 ||
		!bytes.Equal(a.snapshotPayload, a.summary.M0SnapshotCanonicalPayload) {
		return errors.New("solver: experimental lemma admission is empty or internally inconsistent")
	}
	if err := a.m0Snapshot.Validate(); err != nil {
		return fmt.Errorf("solver: retained experimental M0 snapshot is invalid: %w", err)
	}
	snapshotDigest := sha256.Sum256(a.snapshotPayload)
	if hex.EncodeToString(snapshotDigest[:]) != a.summary.CatalogSnapshotSHA256 {
		return errors.New("solver: retained experimental M0 snapshot bytes do not match their canonical digest")
	}
	target, targetOK := catalogProblemByID(a.m0Snapshot, a.target.ID)
	lemma, lemmaOK := catalogProblemByID(a.m0Snapshot, a.lemma.ID)
	if !targetOK || !lemmaOK || !reflect.DeepEqual(target, a.target) || !reflect.DeepEqual(lemma, a.lemma) {
		return errors.New("solver: retained experimental M0 snapshot does not bind the exact target and lemma records")
	}
	if err := requireExperimentalLemmaSourceUses(a.m0Snapshot, target); err != nil {
		return fmt.Errorf("solver: retained experimental target source rights changed: %w", err)
	}
	if err := requireExperimentalLemmaSourceUses(a.m0Snapshot, lemma); err != nil {
		return fmt.Errorf("solver: retained experimental lemma source rights changed: %w", err)
	}
	if !reflect.DeepEqual(a.summary.TargetSources, experimentalLemmaSourceBindings(a.m0Snapshot, target)) ||
		!reflect.DeepEqual(a.summary.LemmaSources, experimentalLemmaSourceBindings(a.m0Snapshot, lemma)) {
		return errors.New("solver: experimental lemma admission source bindings differ from retained M0 rights records")
	}
	formalLemma := domain.MathProblem{
		ID: a.lemma.ID, Title: a.lemma.Title, Statement: a.lemma.InformalStatement,
		LeanStatement: a.lemma.LeanStatement, M0Status: string(a.lemma.Status),
		SourceIDs: append([]string(nil), a.lemma.SourceIDs...),
	}
	if err := ValidateExecutionBoundReceipt(a.openM4.receipt, formalLemma); err != nil {
		return fmt.Errorf("solver: experimental lemma capability no longer matches exact M0/M4 bytes: %w", err)
	}
	return nil
}

// LemmaLocalName is a deterministic identifier for the locally replayed lemma
// declaration. It is derived from the exact opened M4 receipt bytes.
func (a ExperimentalLemmaReuseAdmission) LemmaLocalName() (string, error) {
	if err := a.validate(); err != nil {
		return "", err
	}
	return "mathcase_reused_lemma_" + a.openM4.ReceiptSHA256()[:16], nil
}

// BuildTargetProofBody embeds the exact lemma proof bytes retained in its M4
// receipt as a local have-declaration, then appends a separate target proof
// body. Lean will recheck both together; no compiled lemma artifact or imported
// source closure is trusted by this path.
func (a ExperimentalLemmaReuseAdmission) BuildTargetProofBody(targetProof string) (string, error) {
	if err := a.validate(); err != nil {
		return "", err
	}
	if strings.ContainsAny(targetProof, "\"\x00") || strings.Contains(targetProof, "--") || strings.Contains(targetProof, "/-") || strings.Contains(targetProof, "-/") {
		return "", errors.New("solver: experimental target proof must omit comments and string literals so lemma references remain auditable")
	}
	if count := strings.Count(targetProof, ExperimentalLemmaReuseTargetReference); count < 1 || count > 8 {
		return "", errors.New("solver: experimental target proof must reference the admitted lemma token between one and eight times")
	}
	localName, err := a.LemmaLocalName()
	if err != nil {
		return "", err
	}
	targetProof = strings.ReplaceAll(targetProof, ExperimentalLemmaReuseTargetReference, localName)
	lemmaBody, err := normalizeLeanProof(a.openM4.receipt.InputProof)
	if err != nil {
		return "", fmt.Errorf("solver: normalize exact M4 lemma proof body: %w", err)
	}
	targetBody, err := normalizeLeanProof(targetProof)
	if err != nil {
		return "", fmt.Errorf("solver: normalize experimental target proof body: %w", err)
	}
	lemmaProposition, theoremSignature, err := normalizeLeanProblemStatement(a.lemma.LeanStatement)
	if err != nil {
		return "", fmt.Errorf("solver: normalize exact M0 lemma proposition: %w", err)
	}
	lemmaDeclaration := ""
	if theoremSignature != "" {
		lemmaDeclaration = fmt.Sprintf("have %s %s := by", localName, theoremSignature)
	} else {
		lemmaDeclaration = fmt.Sprintf("have %s : (%s) := by", localName, lemmaProposition)
	}
	lemmaProof := strings.TrimRight(indentLeanBlock(lemmaBody), "\n")
	body := fmt.Sprintf("%s\n%s\n%s", lemmaDeclaration, lemmaProof, targetBody)
	proof := "by\n" + body
	if len(proof) > maxLeanProofBytes {
		return "", errors.New("solver: combined experimental lemma and target proof exceeds the local input limit")
	}
	return proof, nil
}

// RunTargetAttempt uses the ordinary pinned LeanVerifier for one exact target
// statement. It accepts only Init imports so the lemma dependency closure is
// explicit, reopens the saved target M4 receipt, and returns candidate-only
// evidence without changing M0 or dossier state.
func (a ExperimentalLemmaReuseAdmission) RunTargetAttempt(
	ctx context.Context,
	verifier LeanVerifier,
	targetProof string,
) (ExperimentalLemmaReuseAttempt, error) {
	return a.runTargetAttempt(ctx, verifier, targetProof, verifier.Verify)
}

// runTargetAttempt keeps the public path bound to LeanVerifier.Verify while
// allowing package tests to exercise receipt reopening and candidate-only
// disposition without launching Docker or Lean.
func (a ExperimentalLemmaReuseAdmission) runTargetAttempt(
	ctx context.Context,
	verifier LeanVerifier,
	targetProof string,
	verify func(context.Context, domain.MathProblem, string) (Verification, error),
) (ExperimentalLemmaReuseAttempt, error) {
	if ctx == nil {
		return ExperimentalLemmaReuseAttempt{}, errors.New("solver: experimental lemma reuse requires a context")
	}
	if verify == nil {
		return ExperimentalLemmaReuseAttempt{}, errors.New("solver: experimental lemma reuse requires a proof verifier")
	}
	if err := a.validate(); err != nil {
		return ExperimentalLemmaReuseAttempt{}, err
	}
	if strings.TrimSpace(verifier.ReceiptRoot) == "" || verifier.RequireImportPreparation {
		return ExperimentalLemmaReuseAttempt{}, errors.New("solver: experimental lemma reuse requires a durable receipt root and cannot require unavailable import preparation")
	}
	imports, err := validateLeanImports(verifier.Imports)
	if err != nil {
		return ExperimentalLemmaReuseAttempt{}, err
	}
	if len(imports) != 1 || imports[0] != "Init" {
		return ExperimentalLemmaReuseAttempt{}, errors.New("solver: experimental lemma target verification currently requires Init-only imports")
	}
	if verifier.ExpectedToolchain != "" && verifier.ExpectedToolchain != a.openM4.Toolchain() {
		return ExperimentalLemmaReuseAttempt{}, errors.New("solver: target verifier toolchain differs from the opened lemma M4 receipt")
	}
	docker, image, err := verifier.resolveLeanSandbox()
	if err != nil {
		return ExperimentalLemmaReuseAttempt{}, fmt.Errorf("solver: resolve experimental target Lean runtime: %w", err)
	}
	if docker != a.openM4.SandboxDockerExecutable() || image != a.openM4.ExecutionImage() || strings.TrimSpace(verifier.SnapshotManifestPath) == "" {
		return ExperimentalLemmaReuseAttempt{}, errors.New("solver: target verifier must name the exact lemma M4 Docker executable, image, and qualified snapshot")
	}
	manifest, _, manifestSHA, err := ReadLeanSnapshotManifest(verifier.SnapshotManifestPath, image)
	if err != nil {
		return ExperimentalLemmaReuseAttempt{}, fmt.Errorf("solver: reopen exact experimental target snapshot: %w", err)
	}
	if manifest.SnapshotID != a.openM4.SnapshotID() || manifestSHA != a.openM4.SnapshotManifestSHA256() || manifest.Toolchain != a.openM4.Toolchain() {
		return ExperimentalLemmaReuseAttempt{}, errors.New("solver: target verifier snapshot differs from the exact lemma M4 snapshot")
	}
	proof, err := a.BuildTargetProofBody(targetProof)
	if err != nil {
		return ExperimentalLemmaReuseAttempt{}, err
	}
	targetProblem := domain.MathProblem{
		ID: a.target.ID, Title: a.target.Title, Statement: a.target.InformalStatement,
		LeanStatement: a.target.LeanStatement, M0Status: string(a.target.Status),
		SourceIDs: append([]string(nil), a.target.SourceIDs...),
	}
	statementSHA, err := domain.ProblemStatementDigest(targetProblem.ID, targetProblem.Statement, targetProblem.LeanStatement)
	if err != nil {
		return ExperimentalLemmaReuseAttempt{}, fmt.Errorf("solver: digest exact experimental target statement: %w", err)
	}
	proofDigest := sha256.Sum256([]byte(proof))
	localName, err := a.LemmaLocalName()
	if err != nil {
		return ExperimentalLemmaReuseAttempt{}, err
	}
	attempt := ExperimentalLemmaReuseAttempt{
		SchemaVersion: ExperimentalLemmaReuseSchemaVersion, Status: "EXPERIMENTAL_TARGET_ATTEMPT_DISPATCHED",
		EvidenceClass:   "EXPERIMENTAL_TARGET_M4_WITH_EXPLICIT_LEMMA_REFERENCE; NOT_TRANSFER_METRIC",
		Admission:       a.Summary(),
		TargetProblemID: targetProblem.ID, TargetM0Status: a.target.Status,
		TargetStatementAuditPassed: a.target.StatementAudit.Passed, TargetStatementSHA256: statementSHA,
		TargetM4ExecutionAuthentication: "STRUCTURAL_RECEIPT_VALIDATION_ONLY",
		LemmaProblemID:                  a.lemma.ID, LemmaM4ReceiptSHA256: a.openM4.ReceiptSHA256(),
		LemmaProofSHA256: a.openM4.ProofInputSHA256(), LemmaLocalName: localName,
		LemmaReferencedInTargetBody: true,
		LemmaDependencyAblationDone: false,
		CandidateProofSHA256:        hex.EncodeToString(proofDigest[:]),
		LocalProofAttemptDispatched: true, TargetM0StatusPromoted: false, DossierGatePromoted: false,
		SourceRightsGranted: false, HumanStatementReviewPerformed: false,
	}
	verification, verifyErr := verify(ctx, targetProblem, proof)
	attempt.TargetM4EvidenceID = verification.EvidenceID
	attempt.VerifierSummary = verification.Summary
	if verification.EvidenceID == "" {
		attempt.Status = "EXPERIMENTAL_TARGET_ATTEMPT_WITHOUT_RECEIPT"
		if verifyErr != nil {
			return attempt, verifyErr
		}
		return attempt, errors.New("solver: experimental target verifier returned no M4 evidence identity")
	}
	root, err := resolveReceiptRoot(verifier.ReceiptRoot)
	if err != nil {
		attempt.Status = "EXPERIMENTAL_TARGET_RECEIPT_UNAVAILABLE"
		return attempt, err
	}
	receiptBytes, err := readExactLeanReceipt(filepath.Join(root, verification.EvidenceID+".json"))
	if err != nil {
		attempt.Status = "EXPERIMENTAL_TARGET_RECEIPT_UNAVAILABLE"
		return attempt, err
	}
	opened, err := OpenLeanVerificationReceipt(receiptBytes, targetProblem)
	if err != nil {
		attempt.Status = "EXPERIMENTAL_TARGET_RECEIPT_INVALID"
		return attempt, fmt.Errorf("solver: reopen experimental target M4 receipt: %w", err)
	}
	attempt.TargetM4ReceiptSHA256 = opened.ReceiptSHA256()
	attempt.TargetM4Status = opened.receipt.Status
	attempt.TargetM4KernelPassed = opened.receipt.KernelPassed
	attempt.TargetM4AxiomsPassed = opened.receipt.AxiomsPassed
	attempt.TargetLeanImage = opened.ExecutionImage()
	attempt.TargetSnapshotID = opened.SnapshotID()
	attempt.TargetSnapshotManifestSHA256 = opened.SnapshotManifestSHA256()
	if opened.EvidenceID() != verification.EvidenceID || opened.ProblemID() != targetProblem.ID ||
		opened.ProofInputSHA256() != hex.EncodeToString(proofDigest[:]) || !reflect.DeepEqual(opened.Imports(), []string{"Init"}) ||
		opened.Toolchain() != a.openM4.Toolchain() || opened.LeanVersion() != a.openM4.LeanVersion() || opened.ExecutionImage() != a.openM4.ExecutionImage() ||
		opened.SnapshotID() != a.openM4.SnapshotID() || opened.SnapshotManifestSHA256() != a.openM4.SnapshotManifestSHA256() {
		attempt.Status = "EXPERIMENTAL_TARGET_RECEIPT_BINDING_MISMATCH"
		return attempt, errors.New("solver: target M4 receipt differs from the exact candidate, lemma runtime, or import policy")
	}
	if opened.IsValid() {
		if verifyErr != nil || !verification.KernelPassed || !verification.AxiomsPassed {
			attempt.Status = "EXPERIMENTAL_TARGET_RECEIPT_RESULT_MISMATCH"
			if verifyErr != nil {
				return attempt, verifyErr
			}
			return attempt, errors.New("solver: opened target M4 pass differs from the verifier result")
		}
		attempt.Status = "EXPERIMENTAL_TARGET_PROOF_M4_PASS_CANDIDATE_ONLY"
		return attempt, nil
	}
	attempt.Status = "EXPERIMENTAL_TARGET_PROOF_NOT_PASSED"
	if verifyErr != nil {
		return attempt, verifyErr
	}
	return attempt, nil
}

// Summary returns a detached, serializable description without exposing the
// private M4 capability carried by the admission value.
func (a ExperimentalLemmaReuseAdmission) Summary() ExperimentalLemmaReuseSummary {
	summary := a.summary
	summary.M0SnapshotCanonicalPayload = append(json.RawMessage(nil), a.summary.M0SnapshotCanonicalPayload...)
	summary.LeanImports = append([]string(nil), a.summary.LeanImports...)
	summary.TargetSources = cloneExperimentalLemmaSourceBindings(a.summary.TargetSources)
	summary.LemmaSources = cloneExperimentalLemmaSourceBindings(a.summary.LemmaSources)
	return summary
}

func catalogProblemByID(snapshot catalog.Snapshot, problemID string) (catalog.Problem, bool) {
	for _, problem := range snapshot.Problems {
		if problem.ID == problemID {
			return problem, true
		}
	}
	return catalog.Problem{}, false
}

func isFormalTheoremProblem(problem catalog.Problem) bool {
	return (problem.Kind == "" || problem.Kind == catalog.ProblemKindTheorem) &&
		problem.LocalComputationSpec == nil && strings.TrimSpace(problem.LeanStatement) != ""
}

func requireExperimentalLemmaSourceUses(snapshot catalog.Snapshot, problem catalog.Problem) error {
	sources := make(map[string]catalog.SourceVersion, len(snapshot.Sources))
	for _, source := range snapshot.Sources {
		sources[source.ID] = source
	}
	for _, sourceID := range problem.SourceIDs {
		source, exists := sources[sourceID]
		if !exists {
			return fmt.Errorf("M0 source %q is missing", sourceID)
		}
		for _, use := range experimentalLemmaReuseUses {
			if !source.EligibleFor(use) {
				return fmt.Errorf("M0 source %q is not cleared for %s use", sourceID, use)
			}
		}
	}
	return nil
}

func experimentalLemmaSourceBindings(snapshot catalog.Snapshot, problem catalog.Problem) []ExperimentalLemmaReuseSourceBinding {
	sources := make(map[string]catalog.SourceVersion, len(snapshot.Sources))
	for _, source := range snapshot.Sources {
		sources[source.ID] = source
	}
	ids := append([]string(nil), problem.SourceIDs...)
	sort.Strings(ids)
	bindings := make([]ExperimentalLemmaReuseSourceBinding, 0, len(ids))
	for _, sourceID := range ids {
		source := sources[sourceID]
		uses := append([]catalog.SourceUse(nil), experimentalLemmaReuseUses...)
		sort.Slice(uses, func(i, j int) bool { return uses[i] < uses[j] })
		bindings = append(bindings, ExperimentalLemmaReuseSourceBinding{
			SourceID:       source.ID,
			Revision:       source.Revision,
			ContentSHA256:  source.ContentSHA256,
			RightsEvidence: source.RightsEvidenceID,
			RequiredUses:   uses,
		})
	}
	return bindings
}

func cloneExperimentalLemmaSourceBindings(bindings []ExperimentalLemmaReuseSourceBinding) []ExperimentalLemmaReuseSourceBinding {
	cloned := make([]ExperimentalLemmaReuseSourceBinding, len(bindings))
	for index, binding := range bindings {
		cloned[index] = binding
		cloned[index].RequiredUses = append([]catalog.SourceUse(nil), binding.RequiredUses...)
	}
	return cloned
}
