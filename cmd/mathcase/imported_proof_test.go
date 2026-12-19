package main

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"os"
	"path/filepath"
	"reflect"
	"strings"
	"testing"
	"time"

	"github.com/DarthCeltic/MathCase/internal/catalog"
	"github.com/DarthCeltic/MathCase/internal/domain"
	"github.com/DarthCeltic/MathCase/internal/solver"
)

type importedProofVerifierFunc func(context.Context, domain.MathProblem, string) (solver.Verification, error)

func (f importedProofVerifierFunc) Verify(ctx context.Context, problem domain.MathProblem, proof string) (solver.Verification, error) {
	return f(ctx, problem, proof)
}

func TestVerifyImportedProofRequiresExplicitPinnedInputsWithoutStartingDocker(t *testing.T) {
	var stdout, stderr bytes.Buffer
	if code := run([]string{"verify-imported-proof", "--problem", "missing.json"}, &stdout, &stderr); code != 2 ||
		stdout.Len() != 0 || !strings.Contains(stderr.String(), "--catalog-snapshot") {
		t.Fatalf("missing M0 catalog = code %d stdout=%q stderr=%q; want early catalog refusal", code, stdout.String(), stderr.String())
	}
}

func TestVerifyImportedProofRequiresExactlyOneProofInput(t *testing.T) {
	for _, args := range [][]string{
		{"verify-imported-proof", "--problem", "problem.json", "--catalog-snapshot", "catalog.json", "--packet-output", "packet.json"},
		{"verify-imported-proof", "--problem", "problem.json", "--catalog-snapshot", "catalog.json", "--proof-term", "proof.txt", "--proof-response", "response.json", "--packet-output", "packet.json"},
	} {
		var stdout, stderr bytes.Buffer
		if code := run(args, &stdout, &stderr); code != 2 || stdout.Len() != 0 || !strings.Contains(stderr.String(), "exactly one of --proof-term or --proof-response") {
			t.Fatalf("run(%v) = (%d, %q, %q); want early refusal unless exactly one proof input is supplied", args, code, stdout.String(), stderr.String())
		}
	}
}

func TestVerifyImportedProofRequiresOperatorAttestationForRawTerm(t *testing.T) {
	var stdout, stderr bytes.Buffer
	code := run([]string{"verify-imported-proof", "--problem", "problem.json", "--catalog-snapshot", "catalog.json",
		"--proof-term", "proof.txt", "--packet-output", "packet.json"}, &stdout, &stderr)
	if code != 2 || stdout.Len() != 0 || !strings.Contains(stderr.String(), "--operator-authored-proof") || !strings.Contains(stderr.String(), "--proof-response") {
		t.Fatalf("verify-imported-proof(raw worker-shaped term without attestation) = exit %d stdout %q stderr %q, want preflight rejection directing workers to the bound JSON path", code, stdout.String(), stderr.String())
	}
}

func TestParseLeanProofCandidateResponseBindsExactTargetAndCatalog(t *testing.T) {
	problem := domain.MathProblem{
		ID: "proof-response-reflexivity", Title: "Reflexivity", Statement: "Every natural number equals itself.",
		LeanStatement: "theorem proof_response_reflexivity (n : Nat) : n = n", M0Status: "UNASSESSED",
		SourceIDs: []string{"source-proof-response-reflexivity"},
	}
	snapshot := importedProofCatalog(t, problem, true, []catalog.SourceUse{catalog.UseLocalStorage, catalog.UseLocalComputation, catalog.UseLocalProofAttempt, catalog.UseDerivative})
	statementSHA, err := domain.ProblemStatementDigest(problem.ID, problem.Statement, problem.LeanStatement)
	if err != nil {
		t.Fatal(err)
	}
	leanSHA := digestBytes([]byte(problem.LeanStatement))
	response := leanProofCandidateResponse{
		SchemaVersion: leanProofResponseSchemaVersion, CandidateID: "candidate-reflexivity-r1", ProblemID: problem.ID,
		ProblemStatementSHA256: statementSHA, LeanStatementSHA256: leanSHA,
		CatalogSnapshotSHA256: snapshot.ContentSHA256, ProofTerm: "by\n  rfl",
	}
	raw, err := json.Marshal(response)
	if err != nil {
		t.Fatal(err)
	}
	parsed, err := parseLeanProofCandidateResponse(raw, problem, snapshot.ContentSHA256)
	if err != nil || parsed != response {
		t.Fatalf("parseLeanProofCandidateResponse(valid) = (%#v, %v), want exact response %#v", parsed, err, response)
	}

	mutations := []struct {
		name   string
		mutate func(*leanProofCandidateResponse)
	}{
		{name: "wrong problem", mutate: func(value *leanProofCandidateResponse) { value.ProblemID = "other-problem" }},
		{name: "wrong statement hash", mutate: func(value *leanProofCandidateResponse) { value.ProblemStatementSHA256 = strings.Repeat("0", 64) }},
		{name: "wrong Lean target hash", mutate: func(value *leanProofCandidateResponse) { value.LeanStatementSHA256 = strings.Repeat("1", 64) }},
		{name: "wrong catalog hash", mutate: func(value *leanProofCandidateResponse) { value.CatalogSnapshotSHA256 = strings.Repeat("2", 64) }},
		{name: "not a Lean by-block", mutate: func(value *leanProofCandidateResponse) {
			value.ProofTerm = "theorem proof_response_reflexivity : True := by trivial"
		}},
		{name: "unbalanced Lean proof delimiters", mutate: func(value *leanProofCandidateResponse) {
			value.ProofTerm = "by\n  exact Nat.le_trans hab (Nat.le_trans hbc hcd"
		}},
	}
	for _, test := range mutations {
		t.Run(test.name, func(t *testing.T) {
			mutated := response
			test.mutate(&mutated)
			encoded, marshalErr := json.Marshal(mutated)
			if marshalErr != nil {
				t.Fatal(marshalErr)
			}
			if _, parseErr := parseLeanProofCandidateResponse(encoded, problem, snapshot.ContentSHA256); parseErr == nil {
				t.Fatal("mismatched or malformed proof response was accepted")
			}
		})
	}
	if _, err := parseLeanProofCandidateResponse(append(raw, []byte(` {}`)...), problem, snapshot.ContentSHA256); err == nil {
		t.Fatal("proof response with a second JSON value was accepted")
	}
	unknownField := strings.TrimSuffix(string(raw), "}") + `,"unreviewed_claim":"ignore me"}`
	if _, err := parseLeanProofCandidateResponse([]byte(unknownField), problem, snapshot.ContentSHA256); err == nil {
		t.Fatal("proof response with an unknown field was accepted")
	}
	duplicateField := strings.TrimSuffix(string(raw), "}") + `,"problem_id":"other-problem"}`
	if _, err := parseLeanProofCandidateResponse([]byte(duplicateField), problem, snapshot.ContentSHA256); err == nil {
		t.Fatal("proof response with a duplicate field was accepted")
	}
}

func TestVerifyImportedProofPreservesRejectedStructuredResponseBeforeLean(t *testing.T) {
	problem := domain.MathProblem{
		ID: "proof-response-rejection", Title: "Reflexivity", Statement: "Every natural number equals itself.",
		LeanStatement: "theorem proof_response_rejection (n : Nat) : n = n", M0Status: "UNASSESSED",
		SourceIDs: []string{"source-proof-response-rejection"},
	}
	snapshot := importedProofCatalog(t, problem, true, []catalog.SourceUse{catalog.UseLocalStorage, catalog.UseLocalComputation, catalog.UseLocalProofAttempt, catalog.UseDerivative})
	if _, err := validateImportedProofSourceUse(snapshot, problem); err != nil {
		t.Fatalf("test source-use fixture is invalid before JSON serialization: %v", err)
	}
	problemBytes, err := json.Marshal(problem)
	if err != nil {
		t.Fatal(err)
	}
	catalogBytes, err := json.Marshal(snapshot)
	if err != nil {
		t.Fatal(err)
	}
	statementSHA, err := domain.ProblemStatementDigest(problem.ID, problem.Statement, problem.LeanStatement)
	if err != nil {
		t.Fatal(err)
	}
	response := leanProofCandidateResponse{
		SchemaVersion: leanProofResponseSchemaVersion, CandidateID: "candidate-rejection-r1", ProblemID: problem.ID,
		ProblemStatementSHA256: statementSHA, LeanStatementSHA256: digestBytes([]byte(problem.LeanStatement)),
		CatalogSnapshotSHA256: snapshot.ContentSHA256, ProofTerm: "by\n  rfl",
	}
	response.LeanStatementSHA256 = strings.Repeat("f", 64)
	responseBytes, err := json.Marshal(response)
	if err != nil {
		t.Fatal(err)
	}
	root := t.TempDir()
	problemPath := filepath.Join(root, "problem.json")
	catalogPath := filepath.Join(root, "catalog.json")
	responsePath := filepath.Join(root, "response.json")
	packetPath := filepath.Join(root, "packet.json")
	for path, data := range map[string][]byte{
		problemPath: problemBytes, catalogPath: catalogBytes, responsePath: responseBytes,
	} {
		if err := os.WriteFile(path, data, 0o600); err != nil {
			t.Fatal(err)
		}
	}
	var stdout, stderr bytes.Buffer
	code := run([]string{"verify-imported-proof", "--problem", problemPath, "--catalog-snapshot", catalogPath,
		"--proof-response", responsePath, "--packet-output", packetPath}, &stdout, &stderr)
	if code != 1 {
		t.Fatalf("rejected structured response exit=%d stdout=%q stderr=%q; want a preserved pre-Lean rejection", code, stdout.String(), stderr.String())
	}
	var packet importedProofPacket
	if err := json.Unmarshal(stdout.Bytes(), &packet); err != nil {
		t.Fatalf("decode rejected response packet: %v; output=%q", err, stdout.String())
	}
	if packet.Status != "PROOF_RESPONSE_REJECTED" || packet.ProofResponseSHA256 != digestBytes(responseBytes) ||
		packet.ProofResponseFormatStatus != "REJECTED" || packet.LeanReceiptFile != "" || packet.LeanEvidenceID != "" ||
		packet.DossierAttachmentStatus != "NOT_ATTACHED" || !strings.Contains(packet.VerificationError, "Lean-statement digest") {
		t.Fatalf("rejected response packet = %#v; want raw response hash, exact rejection, and no Lean evidence", packet)
	}
	if got, err := os.ReadFile(packetPath); err != nil || !bytes.Equal(got, stdout.Bytes()) {
		t.Fatalf("preserved rejection packet bytes differ from stdout: read err=%v", err)
	}
}

func TestValidateImportedProofCandidateBindingIsBoundToExactParent(t *testing.T) {
	problem := domain.MathProblem{
		ID:            "hero-prime-divisibility-r1",
		Statement:     "Known-result replay: a prime dividing a square divides the underlying natural number; no novelty claim.",
		LeanStatement: "∀ (p n : Nat), p.Prime → p ∣ n ^ 2 → p ∣ n",
	}
	imports := []string{"MathCaseSqrtTwoInfiniteDescent"}
	binding := solver.LeanCandidateBindingPrimeSqrt2ParentReplayR2
	if err := validateImportedProofCandidateBinding(binding, problem, imports, 0); err != nil {
		t.Fatalf("valid exact parent binding rejected: %v", err)
	}

	mutated := problem
	mutated.LeanStatement = "True"
	if err := validateImportedProofCandidateBinding(binding, mutated, imports, 0); err == nil {
		t.Fatal("versioned binding accepted a different Lean target")
	}
	if err := validateImportedProofCandidateBinding(binding, problem, []string{"MathCaseSqrtTwoInfiniteDescent", "Init"}, 0); err == nil {
		t.Fatal("versioned binding accepted an expanded import closure")
	}
	if err := validateImportedProofCandidateBinding(binding, problem, imports, 1); err == nil {
		t.Fatal("versioned standalone binding accepted imported proof dependencies")
	}
}

func TestLoadImportedProofProjectAllowsSealedSnapshotWithoutCheckout(t *testing.T) {
	project, toolchain, err := loadImportedProofProject("")
	if err != nil || project != "" || toolchain != "" {
		t.Fatalf("loadImportedProofProject(empty) = (%q, %q, %v), want empty project and toolchain for sealed-snapshot-only use", project, toolchain, err)
	}
}

func TestLoadImportedProofProjectChecksOptionalCheckoutToolchain(t *testing.T) {
	projectRoot := t.TempDir()
	if err := os.WriteFile(filepath.Join(projectRoot, "lean-toolchain"), []byte("leanprover/lean4:v4.33.1\n"), 0o600); err != nil {
		t.Fatalf("write optional project toolchain pin: %v", err)
	}

	project, toolchain, err := loadImportedProofProject(projectRoot)
	if err != nil {
		t.Fatalf("loadImportedProofProject(%q) error = %v, want valid optional checkout", projectRoot, err)
	}
	expectedProject, err := filepath.Abs(projectRoot)
	if err != nil {
		t.Fatalf("resolve test project %q: %v", projectRoot, err)
	}
	if project != expectedProject || toolchain != "leanprover/lean4:v4.33.1" {
		t.Fatalf("loadImportedProofProject(%q) = (%q, %q), want (%q, %q)", projectRoot, project, toolchain, expectedProject, "leanprover/lean4:v4.33.1")
	}
}

func TestLoadLeanImportedArtifactPreservesReceiptValidationReason(t *testing.T) {
	root := t.TempDir()
	problemPath := filepath.Join(root, "problem.json")
	receiptPath := filepath.Join(root, "receipt.json")
	packetPath := filepath.Join(root, "packet.json")
	inputs := map[string][]byte{
		problemPath: []byte(`{"id":"dependency-case","title":"Dependency","statement":"A statement.","lean_statement":"True"}`),
		receiptPath: []byte(`{"schema_version":"unexpected","problem_id":"dependency-case"}`),
		packetPath:  []byte(`{}`),
	}
	for path, content := range inputs {
		if err := os.WriteFile(path, content, 0o600); err != nil {
			t.Fatalf("write test input %q: %v", path, err)
		}
	}

	_, err := loadLeanImportedArtifact(problemPath, receiptPath, packetPath)
	if err == nil || !strings.Contains(err.Error(), `Lean receipt schema "unexpected"`) {
		t.Fatalf("loadLeanImportedArtifact() error = %v; want the underlying execution-bound receipt validation reason", err)
	}
}

func TestImportedProofCandidateModuleNameUsesVersionedReceiptBinding(t *testing.T) {
	if got := importedProofCandidateModuleName(solver.LeanVerificationReceipt{}); got != "MathCaseCandidate" {
		t.Fatalf("legacy receipt module = %q; want MathCaseCandidate", got)
	}
	receipt := solver.LeanVerificationReceipt{CandidateModuleName: "MathCasePrimeSqrt2ReplayR2"}
	if got := importedProofCandidateModuleName(receipt); got != "MathCasePrimeSqrt2ReplayR2" {
		t.Fatalf("versioned receipt module = %q; want its exact candidate module", got)
	}
}

func TestImportedProofPacketBindsRawInputAndNeverTrustsVerifierFlagsWithoutReceipt(t *testing.T) {
	problem := domain.MathProblem{
		ID: "imported-reflexivity", Title: "Reflexivity", Statement: "Every natural number equals itself.",
		LeanStatement: "∀ n : Nat, n = n", M0Status: "UNASSESSED",
	}
	problemBytes := []byte(`{"id":"imported-reflexivity","title":"Reflexivity","statement":"Every natural number equals itself.","lean_statement":"∀ n : Nat, n = n","m0_status":"UNASSESSED"}`)
	proofBytes := []byte("by\n  rfl\n")
	receiptRoot := t.TempDir()
	verifier := importedProofVerifierFunc(func(_ context.Context, got domain.MathProblem, proof string) (solver.Verification, error) {
		if got.ID != problem.ID || proof != string(proofBytes) {
			t.Fatalf("verifier received problem=%q proof=%q; want exact source bytes", got.ID, proof)
		}
		return solver.Verification{KernelPassed: true, AxiomsPassed: true, EvidenceID: "lean-11111111111111111111111111111111", Summary: "synthetic verifier result"}, nil
	})
	catalogDigest := strings.Repeat("9", 64)
	packet := runImportedProofVerification(context.Background(), verifier, problemBytes, problem, proofBytes,
		"Lean Grimoire tutorial 1.1", receiptRoot, catalogDigest, "human-review-evidence", nil)
	problemHash := sha256.Sum256(problemBytes)
	proofHash := sha256.Sum256(proofBytes)
	statementHash, err := domain.ProblemStatementDigest(problem.ID, problem.Statement, problem.LeanStatement)
	if err != nil {
		t.Fatal(err)
	}
	if packet.Status != "RECEIPT_MISSING_OR_UNSAFE" || packet.ProblemJSONSHA256 != hex.EncodeToString(problemHash[:]) ||
		packet.ProofSHA256 != hex.EncodeToString(proofHash[:]) || packet.ProblemStatementSHA256 != statementHash {
		t.Fatalf("packet = %#v; want exact raw-byte hashes and failed receipt qualification", packet)
	}
	if packet.RightsStatus != domain.ImportedProofRightsClearedByCatalog || packet.SourceUseAuthorizationStatus != "CLEARED_BY_PINNED_M0_CATALOG" ||
		packet.M0CatalogSnapshotSHA256 != catalogDigest || packet.ExecutionScope != domain.ImportedProofSingleCheckDisposition ||
		packet.NoveltyStatus != "NOT_ASSESSED" || packet.MathCaseDiscoveryClaim || !packet.HumanReviewRequired ||
		packet.ProblemM0StatusInput != "UNASSESSED" || packet.M0AssessmentStatus != "NOT_ASSESSED_OR_CHANGED" ||
		packet.SourceLabelStatus != "OPERATOR_ENTERED_NOT_VERIFIED" ||
		packet.DossierAttachmentStatus != "NOT_ATTACHED" {
		t.Fatalf("import packet overstated rights, M0, novelty, discovery, or dossier status: %#v", packet)
	}
}

func TestImportedProofSourceUseRequiresExactM0ReviewAndAllRequestedUses(t *testing.T) {
	problem := domain.MathProblem{
		ID: "grimoire-intro-pair", Title: "Conjunction introduction", Statement: "From A, B, and C, prove (A and B) and C.",
		LeanStatement: "theorem imported_pair (A B C : Prop) (hA : A) (hB : B) (hC : C) : (A ∧ B) ∧ C",
		M0Status:      "UNASSESSED", SourceIDs: []string{"source-grimoire-lesson"},
	}
	snapshot := importedProofCatalog(t, problem, true, []catalog.SourceUse{catalog.UseLocalStorage, catalog.UseLocalProofAttempt, catalog.UseDerivative})
	evidenceID, err := validateImportedProofSourceUse(snapshot, problem)
	if err != nil || evidenceID != "review-grimoire-statement" {
		t.Fatalf("authorized exact M0 source-use check = %q, %v", evidenceID, err)
	}
	storageOnly := importedProofCatalog(t, problem, true, []catalog.SourceUse{catalog.UseLocalStorage, catalog.UseLocalComputation})
	if _, err := validateImportedProofSourceUse(storageOnly, problem); err == nil || !strings.Contains(err.Error(), "not cleared") {
		t.Fatalf("storage/computation-only source-use policy returned %v; want local proof-attempt refusal", err)
	}
	problemPath := filepath.Join(t.TempDir(), "problem.json")
	problemBytes, err := json.Marshal(problem)
	if err != nil {
		t.Fatal(err)
	}
	catalogPath := filepath.Join(t.TempDir(), "catalog.json")
	catalogBytes, err := json.Marshal(storageOnly)
	if err != nil {
		t.Fatal(err)
	}
	proofPath := filepath.Join(t.TempDir(), "proof.txt")
	packetPath := filepath.Join(t.TempDir(), "packet.json")
	for path, data := range map[string][]byte{problemPath: problemBytes, catalogPath: catalogBytes, proofPath: []byte("by\n  exact And.intro (And.intro hA hB) hC\n")} {
		if err := os.WriteFile(path, data, 0o600); err != nil {
			t.Fatal(err)
		}
	}
	var stdout, stderr bytes.Buffer
	code := run([]string{"verify-imported-proof", "--problem", problemPath, "--catalog-snapshot", catalogPath,
		"--proof-term", proofPath, "--operator-authored-proof", "--packet-output", packetPath}, &stdout, &stderr)
	if code != 1 {
		t.Fatalf("storage-only CLI import exit=%d stdout=%q stderr=%q; want local-use refusal", code, stdout.String(), stderr.String())
	}
	var blockedPacket importedProofPacket
	if err := json.Unmarshal(stdout.Bytes(), &blockedPacket); err != nil {
		t.Fatalf("decode source-use refusal packet: %v; output=%q", err, stdout.String())
	}
	if blockedPacket.Status != "SOURCE_USE_BLOCKED" || blockedPacket.RightsStatus != domain.ImportedProofRightsUnassessed ||
		blockedPacket.LeanEvidenceID != "" || !strings.Contains(blockedPacket.Summary, "not cleared") {
		t.Fatalf("storage-only CLI import packet = %#v; want blocked without Lean evidence", blockedPacket)
	}
	unreviewed := importedProofCatalog(t, problem, false, []catalog.SourceUse{catalog.UseLocalStorage, catalog.UseLocalProofAttempt, catalog.UseDerivative})
	if _, err := validateImportedProofSourceUse(unreviewed, problem); err == nil || !strings.Contains(err.Error(), "statement review") {
		t.Fatalf("unreviewed exact statement returned %v; want M0 human-review refusal", err)
	}
	changed := problem
	changed.LeanStatement = "theorem imported_pair (A B C : Prop) (hA : A) (hB : B) (hC : C) : (A ∧ B) ∧ C ∧ A"
	if _, err := validateImportedProofSourceUse(snapshot, changed); err == nil || !strings.Contains(err.Error(), "does not exactly match") {
		t.Fatalf("changed formal statement returned %v; want exact M0 binding refusal", err)
	}
}

func TestImportedProofAllowsOwnerAuthoredLocalAttemptWithoutDerivativePermission(t *testing.T) {
	now := time.Date(2026, time.November, 12, 12, 0, 0, 0, time.UTC)
	problem := domain.MathProblem{
		ID: "mathcase-no-largest-natural", Kind: string(catalog.ProblemKindTheorem),
		Title: "Every natural number has a larger one", Statement: "For every natural number, there is a larger natural number.",
		LeanStatement: "theorem every_nat_has_larger : ∀ m : Nat, ∃ n : Nat, m < n",
		M0Status:      string(catalog.StatusUnassessed), SourceIDs: []string{"source-mathcase-owner-no-largest"},
	}
	source := catalog.SourceVersion{
		ID: problem.SourceIDs[0], URL: "local://mathcase-authored/no-largest-natural", ItemLocator: "owner-authored statement and proof r1",
		Lane: catalog.LaneMathCaseAuthored, Revision: "owner-local-r1", RetrievedAt: now,
		ContentSHA256: strings.Repeat("a", 64), AuthorOrHolder: "MathCase owner",
		License: "OWNER_AUTHORIZATION_LOCAL_ONLY", TermsNote: "Owner authorized local storage, computation, and proof attempt only; no third-party source is included.",
		Attribution:      "Original MathCase-authored statement and proof.",
		AllowedUses:      []catalog.SourceUse{catalog.UseLocalStorage, catalog.UseLocalComputation, catalog.UseLocalProofAttempt},
		RightsReviewerID: "owner", RightsReviewedAt: now, RightsEvidenceID: "owner-local-r1", Rights: catalog.RightsCleared,
	}
	problemRecord := catalog.Problem{
		ID: problem.ID, Kind: catalog.ProblemKindTheorem, Title: problem.Title,
		InformalStatement: problem.Statement, LeanStatement: problem.LeanStatement,
		Status: catalog.StatusUnassessed, SourceIDs: append([]string(nil), problem.SourceIDs...),
		StatementAudit: catalog.StatementAuditRecord{
			BackTranslation: "For each m, a witness n satisfies m < n.", ReviewerID: "synthetic-human-reviewer",
			ReviewedAt: now, Passed: true, EvidenceID: "synthetic-owner-statement-review",
		},
	}
	snapshot, err := catalog.NewSnapshot(now, []catalog.SourceVersion{source}, []catalog.Problem{problemRecord})
	if err != nil {
		t.Fatalf("construct owner-authored local proof catalog: %v", err)
	}
	evidenceID, err := validateImportedProofSourceUse(snapshot, problem)
	if err != nil || evidenceID != "synthetic-owner-statement-review" {
		t.Fatalf("validateImportedProofSourceUse(owner-authored local proof) = (%q, %v), want passed M0 with owner-local proof permission", evidenceID, err)
	}
	if source.EligibleFor(catalog.UseDerivative) || source.EligibleFor(catalog.UsePublicExport) || source.EligibleFor(catalog.UseTraining) {
		t.Fatal("owner-authored local proof scope unexpectedly permits derivative, public export, or training use")
	}
}

func TestImportedProofSourceUseBlockPreventsVerifierCall(t *testing.T) {
	called := false
	verifier := importedProofVerifierFunc(func(context.Context, domain.MathProblem, string) (solver.Verification, error) {
		called = true
		return solver.Verification{KernelPassed: true, AxiomsPassed: true}, nil
	})
	packet := runImportedProofVerification(context.Background(), verifier,
		[]byte(`{"problem":"input"}`), domain.MathProblem{ID: "imported-reflexivity", Statement: "reflexivity", LeanStatement: "True"},
		[]byte("by trivial"), "unreviewed source", t.TempDir(), strings.Repeat("9", 64), "", errors.New("source use not cleared"))
	if called || packet.Status != "SOURCE_USE_BLOCKED" || packet.RightsStatus != domain.ImportedProofRightsUnassessed ||
		packet.SourceUseAuthorizationStatus != "BLOCKED_NO_LEAN_RUN" || packet.LeanEvidenceID != "" {
		t.Fatalf("blocked proof-import result = %#v, verifier-called=%t; want no Lean run and no evidence", packet, called)
	}
}

func TestImportedProofCandidateRevisionKeepsM4AndIndependentGatesUntouched(t *testing.T) {
	dossier := importedProofTestDossier()
	statementHash, err := domain.ProblemStatementDigest(dossier.Problem.ID, dossier.Problem.Statement, dossier.Problem.LeanStatement)
	if err != nil {
		t.Fatal(err)
	}
	proofHash := sha256.Sum256([]byte("by rfl"))
	packetBytes := []byte(`{"synthetic":"packet"}`)
	packetHash := sha256.Sum256(packetBytes)
	receiptHash := strings.Repeat("b", 64)
	packet := importedProofPacket{
		SchemaVersion: importedProofSchema, Status: "VERIFIED_FOR_EXACT_FORMAL_STATEMENT",
		ProblemID: dossier.Problem.ID, ProblemStatementSHA256: statementHash,
		ProofSHA256: hex.EncodeToString(proofHash[:]), RightsStatus: domain.ImportedProofRightsClearedByCatalog,
		M0CatalogSnapshotSHA256: dossier.CatalogSnapshotSHA256, M0StatementAuditEvidenceID: "human-review-evidence",
		ProblemM0StatusInput: dossier.Problem.M0Status, SourceUseAuthorizationStatus: "CLEARED_BY_PINNED_M0_CATALOG",
		SourceLabelStatus: "OPERATOR_ENTERED_NOT_VERIFIED",
		ExecutionScope:    domain.ImportedProofSingleCheckDisposition, NoveltyStatus: "NOT_ASSESSED",
		MathCaseDiscoveryClaim: false, HumanReviewRequired: true,
		LeanEvidenceID: "lean-22222222222222222222222222222222", LeanReceiptFile: "lean-22222222222222222222222222222222.json",
		LeanReceiptSHA256: receiptHash, LeanStatus: "PASSED", KernelPassed: true, AxiomsPassed: true,
		DossierAttachmentStatus: "NOT_ATTACHED",
	}
	info := importedProofReceiptInfo{
		EvidenceID: packet.LeanEvidenceID, ReceiptSHA256: receiptHash, ProblemID: dossier.Problem.ID,
		StatementSHA256: statementHash, ProofSHA256: packet.ProofSHA256,
	}
	dossierBytes, err := json.Marshal(dossier)
	if err != nil {
		t.Fatal(err)
	}
	prepared, err := prepareImportedProofCandidateRevision(dossier, dossierBytes, packet, hex.EncodeToString(packetHash[:]), info)
	if err != nil {
		t.Fatalf("prepareImportedProofCandidateRevision() error = %v", err)
	}
	if prepared.revision.Case.Version != dossier.Case.Version+1 || prepared.revision.M4Receipt != nil ||
		len(prepared.revision.ImportedProofCandidates) != 1 || prepared.reference.Status != domain.ImportedProofCandidateOnlyStatus ||
		prepared.reference.RightsStatus != domain.ImportedProofRightsClearedByCatalog || prepared.reference.SourceUseDisposition != domain.ImportedProofSingleCheckDisposition {
		t.Fatalf("candidate revision = %#v; want one candidate ref, no M4, and only the pinned catalog's existing clearance", prepared)
	}
	if len(prepared.revision.Verifications) != len(dossier.Verifications) {
		t.Fatal("candidate attachment changed the number of dossier gates")
	}
	for index := range dossier.Verifications {
		if !reflect.DeepEqual(prepared.revision.Verifications[index], dossier.Verifications[index]) {
			t.Fatalf("candidate attachment changed verification gate %d", index)
		}
	}
	if err := prepared.revision.Validate(); err != nil {
		t.Fatalf("candidate-only dossier revision does not validate: %v", err)
	}
	structuredPacket := packet
	structuredPacket.CandidateID = "candidate-reflexivity-r1"
	structuredPacket.ProofResponseSHA256 = strings.Repeat("f", 64)
	structuredPacket.ProofResponseFormatStatus = "VALIDATED_STRUCTURED_PROOF_RESPONSE_V1"
	structuredPacket.SourceLabel = "structured Lean proof-worker response"
	structuredPacket.SourceLabelStatus = "MODEL_RESPONSE_CAPTURED_NOT_INDEPENDENTLY_VERIFIED"
	if err := validateImportedProofPacketForAttachment(structuredPacket, dossier.Problem); err != nil {
		t.Fatalf("valid structured proof response packet rejected for candidate-only attachment: %v", err)
	}
}

func TestImportedProofCandidateRevisionRejectsRightsGrantAndExistingM4(t *testing.T) {
	dossier := importedProofTestDossier()
	statementHash, _ := domain.ProblemStatementDigest(dossier.Problem.ID, dossier.Problem.Statement, dossier.Problem.LeanStatement)
	proofHash := sha256.Sum256([]byte("by rfl"))
	packet := importedProofPacket{
		SchemaVersion: importedProofSchema, Status: "VERIFIED_FOR_EXACT_FORMAL_STATEMENT",
		ProblemID: dossier.Problem.ID, ProblemStatementSHA256: statementHash,
		ProofSHA256: hex.EncodeToString(proofHash[:]), RightsStatus: domain.ImportedProofRightsClearedByCatalog,
		M0CatalogSnapshotSHA256: dossier.CatalogSnapshotSHA256, M0StatementAuditEvidenceID: "human-review-evidence",
		ProblemM0StatusInput: dossier.Problem.M0Status, SourceUseAuthorizationStatus: "CLEARED_BY_PINNED_M0_CATALOG",
		SourceLabelStatus: "OPERATOR_ENTERED_NOT_VERIFIED",
		ExecutionScope:    domain.ImportedProofSingleCheckDisposition, NoveltyStatus: "NOT_ASSESSED",
		HumanReviewRequired: true, LeanEvidenceID: "lean-33333333333333333333333333333333",
		LeanReceiptFile: "lean-33333333333333333333333333333333.json", LeanReceiptSHA256: strings.Repeat("c", 64),
		LeanStatus: "PASSED", KernelPassed: true, AxiomsPassed: true, DossierAttachmentStatus: "NOT_ATTACHED",
	}
	info := importedProofReceiptInfo{EvidenceID: packet.LeanEvidenceID, ReceiptSHA256: packet.LeanReceiptSHA256,
		ProblemID: packet.ProblemID, StatementSHA256: statementHash, ProofSHA256: packet.ProofSHA256}
	dossierBytes, _ := json.Marshal(dossier)
	packetHash := strings.Repeat("d", 64)
	packet.RightsStatus = "CLEARED_FOR_PROOF_USE"
	if _, err := prepareImportedProofCandidateRevision(dossier, dossierBytes, packet, packetHash, info); err == nil {
		t.Fatal("attachment accepted a packet that asserts a source-rights grant")
	}
	packet.RightsStatus = domain.ImportedProofRightsClearedByCatalog
	dossier.M4Receipt = &domain.M4ReceiptReference{EvidenceID: "existing-m4", ReceiptSHA256: strings.Repeat("e", 64)}
	dossierBytes, _ = json.Marshal(dossier)
	if _, err := prepareImportedProofCandidateRevision(dossier, dossierBytes, packet, packetHash, info); err == nil || !strings.Contains(err.Error(), "already has an M4 receipt") {
		t.Fatalf("existing M4 refusal = %v; want first-attachment-only refusal", err)
	}
}

func TestImportedProofArtifactStoreIsImmutableAndReusesExactBytes(t *testing.T) {
	root := t.TempDir()
	packetBytes := []byte("packet bytes")
	receiptBytes := []byte("receipt bytes")
	packetDigest := sha256.Sum256(packetBytes)
	receiptDigest := sha256.Sum256(receiptBytes)
	packetRelative := "cases/case-draft/imported-proof-candidates/" + hex.EncodeToString(packetDigest[:]) + ".packet.json"
	receiptRelative := "cases/case-draft/imported-proof-candidates/" + hex.EncodeToString(receiptDigest[:]) + ".lean-receipt.json"
	if err := ensureImportedProofArtifactFiles(root, "case-draft", packetRelative, packetBytes, receiptRelative, receiptBytes); err != nil {
		t.Fatalf("write candidate artifacts: %v", err)
	}
	if err := ensureImportedProofArtifactFiles(root, "case-draft", packetRelative, packetBytes, receiptRelative, receiptBytes); err != nil {
		t.Fatalf("replay exact candidate artifacts: %v", err)
	}
	packetPath := filepath.Join(root, filepath.FromSlash(packetRelative))
	if err := os.WriteFile(packetPath, []byte("changed"), 0o600); err != nil {
		t.Fatal(err)
	}
	if err := ensureImportedProofArtifactFiles(root, "case-draft", packetRelative, packetBytes, receiptRelative, receiptBytes); err == nil || !strings.Contains(err.Error(), "different bytes") {
		t.Fatalf("changed content-addressed artifact error = %v; want immutability refusal", err)
	}
}

func importedProofTestDossier() domain.Dossier {
	dossier := minimalDossierForCLI()
	dossier.Case.Version = 4
	dossier.CatalogSnapshotSHA256 = strings.Repeat("9", 64)
	dossier.Problem = domain.MathProblem{
		ID: "problem-draft", Title: "Reflexivity", Statement: "Every natural number equals itself.",
		LeanStatement: "∀ n : Nat, n = n", M0Status: "UNASSESSED",
	}
	now := time.Date(2026, time.November, 12, 12, 0, 0, 0, time.UTC)
	dossier.Verifications = make([]domain.VerificationRecord, 0, 7)
	for _, gate := range []domain.VerificationGate{
		domain.GateKernelBuild, domain.GateAxiomAudit, domain.GateStatementFidelity,
		domain.GateFalsification, domain.GateEssentiality, domain.GateProvenanceLeakage,
		domain.GateLiteratureAndStatus,
	} {
		dossier.Verifications = append(dossier.Verifications, domain.VerificationRecord{
			Gate: gate, Status: domain.VerificationPending, Summary: "Not yet assessed.", RecordedAt: now,
		})
	}
	return dossier
}

func importedProofCatalog(t *testing.T, problem domain.MathProblem, statementAuditPassed bool, allowedUses []catalog.SourceUse) catalog.Snapshot {
	t.Helper()
	now := time.Date(2026, time.November, 12, 12, 0, 0, 0, time.UTC)
	source := catalog.SourceVersion{
		ID: problem.SourceIDs[0], URL: "https://example.invalid/grimoire-tutorial",
		ItemLocator: "tutorial/1.1", Lane: catalog.LaneMathlibProofPairs, Revision: "fixture-revision",
		RetrievedAt: now, ContentSHA256: strings.Repeat("a", 64), AuthorOrHolder: "Synthetic rights holder",
		License: "Apache-2.0", LicenseTermsURL: "https://www.apache.org/licenses/LICENSE-2.0",
		TermsNote: "Synthetic test permission only.", Attribution: "Synthetic fixture attribution.",
		RightsReviewerID: "synthetic-reviewer", RightsReviewedAt: now, RightsEvidenceID: "synthetic-rights-evidence",
		Rights: catalog.RightsCleared, AllowedUses: append([]catalog.SourceUse(nil), allowedUses...),
	}
	problemRecord := catalog.Problem{
		ID: problem.ID, Title: problem.Title, InformalStatement: problem.Statement, LeanStatement: problem.LeanStatement,
		Status: catalog.StatusUnassessed, SourceIDs: append([]string(nil), problem.SourceIDs...),
		StatementAudit: catalog.StatementAuditRecord{
			BackTranslation: "Synthetic exact back-translation.", ReviewerID: "synthetic-human-reviewer",
			ReviewedAt: now, Passed: statementAuditPassed, EvidenceID: "review-grimoire-statement",
		},
	}
	snapshot, err := catalog.NewSnapshot(now, []catalog.SourceVersion{source}, []catalog.Problem{problemRecord})
	if err != nil {
		t.Fatalf("construct synthetic M0 catalog snapshot: %v", err)
	}
	return snapshot
}
