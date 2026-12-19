package solver

import (
	"encoding/json"
	"os"
	"path/filepath"
	"strings"
	"testing"

	"github.com/DarthCeltic/MathCase/internal/domain"
)

func TestLeanImportedArtifactReopensM0BoundSourceEvidence(t *testing.T) {
	problem, receipt := newSyntheticExecutionBoundAttemptReceipt(t, "PASSED")
	problemJSON, err := json.Marshal(problem)
	if err != nil {
		t.Fatal(err)
	}
	receiptJSON, err := json.Marshal(receipt)
	if err != nil {
		t.Fatal(err)
	}
	problemDigest := digestHex(problemJSON)
	receiptDigest := digestHex(receiptJSON)
	packet := map[string]any{
		"schema_version": "mathcase-imported-proof-packet-v1", "status": "VERIFIED_FOR_EXACT_FORMAL_STATEMENT",
		"problem_id": problem.ID, "problem_json_sha256": problemDigest, "problem_statement_sha256": receipt.ProblemStatementSHA256,
		"m0_catalog_snapshot_sha256": strings.Repeat("a", 64), "m0_statement_audit_evidence_id": "human-m0-synthetic-reviewer",
		"proof_sha256": receipt.ProofSHA256, "rights_status": domain.ImportedProofRightsClearedByCatalog,
		"source_use_authorization_status": domain.ImportedProofRightsClearedByCatalog,
		"lean_evidence_id":                receipt.EvidenceID, "lean_receipt_sha256": receiptDigest, "lean_status": "PASSED",
		"kernel_passed": true, "axioms_passed": true, "human_review_required": true,
	}
	packetJSON, err := json.Marshal(packet)
	if err != nil {
		t.Fatal(err)
	}
	artifact := &LeanImportedArtifact{
		ModuleName: "MathCaseCandidate", EvidenceID: receipt.EvidenceID, SourceProblemID: receipt.ProblemID,
		SourceProofSHA256: receipt.ProofSHA256, SourceReceiptSHA256: receiptDigest, SourceReceiptJSON: receiptJSON,
		SourceProblemJSONSHA256: problemDigest, SourceProblemJSON: problemJSON,
		SourcePacketSHA256: digestHex(packetJSON), SourcePacketJSON: packetJSON,
		SourceM0CatalogSnapshotSHA256: strings.Repeat("a", 64), SourceM0StatementAuditID: "human-m0-synthetic-reviewer",
		SourceSnapshotID: receipt.SnapshotID, SourceSnapshotManifestSHA256: receipt.SnapshotManifestSHA256,
		SourceImage: receipt.ExecutionImage, SourceToolchain: receipt.Toolchain,
		ArtifactSHA256: receipt.CompiledArtifactSHA256, ArtifactBytes: append([]byte(nil), receipt.CompiledArtifact...),
	}
	if err := artifact.Validate([]string{"Init", artifact.ModuleName}); err != nil {
		t.Fatalf("Validate(valid source receipt and M0 packet) error = %v", err)
	}

	artifact.ArtifactBytes[0] ^= 0xff
	if err := artifact.Validate([]string{"Init", artifact.ModuleName}); err == nil || !strings.Contains(err.Error(), "do not match") {
		t.Fatalf("Validate(tampered module bytes) error = %v, want digest refusal", err)
	}
}

func TestLeanSnapshotDockerArgsMountImportedModuleReadOnly(t *testing.T) {
	base := newTestLeanSnapshot(t)
	root := filepath.Join(t.TempDir(), "imports")
	if err := os.Mkdir(root, 0o755); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(root, "MathCaseCandidate.olean"), []byte("checked artifact"), 0o444); err != nil {
		t.Fatal(err)
	}
	args, err := buildLeanSnapshotDockerArgs(base.Manifest.ImageDigest, "mathcase-transfer-synthetic", base.Manifest,
		"", "", "", "", []string{"--version"}, root)
	if err != nil {
		t.Fatalf("buildLeanSnapshotDockerArgs(imported module) error = %v", err)
	}
	wantSearchPath := "--env=LEAN_PATH=/mathcase/imports:" + strings.Join(base.Manifest.ModuleSearchPath, ":")
	if !containsArg(args, wantSearchPath) || !containsArgPrefix(args, "type=bind,source=", ",target=/mathcase/imports,readonly") {
		t.Fatalf("Docker argv does not bind the imported artifact read-only at its leading Lean path: %v", args)
	}
	if err := os.WriteFile(filepath.Join(root, "Unexpected.olean"), []byte("extra"), 0o444); err != nil {
		t.Fatal(err)
	}
	if _, err := buildLeanSnapshotDockerArgs(base.Manifest.ImageDigest, "mathcase-transfer-synthetic", base.Manifest,
		"", "", "", "", []string{"--version"}, root); err == nil || !strings.Contains(err.Error(), "exactly one supported .olean file") {
		t.Fatalf("buildLeanSnapshotDockerArgs(extra import file) error = %v, want dedicated-module refusal", err)
	}
}

func TestLeanSnapshotDockerArgsMountVersionedParentReplayModuleReadOnly(t *testing.T) {
	base := newTestLeanSnapshot(t)
	root := filepath.Join(t.TempDir(), "imports")
	if err := os.Mkdir(root, 0o755); err != nil {
		t.Fatal(err)
	}
	moduleName := leanSqrt2ParentReplayModuleR2
	if err := os.WriteFile(filepath.Join(root, moduleName+".olean"), []byte("checked versioned parent artifact"), 0o444); err != nil {
		t.Fatal(err)
	}
	args, err := buildLeanSnapshotDockerArgs(base.Manifest.ImageDigest, "mathcase-transfer-versioned-synthetic", base.Manifest,
		"", "", "", "", []string{"--version"}, root)
	if err != nil {
		t.Fatalf("buildLeanSnapshotDockerArgs(versioned imported module) error = %v", err)
	}
	wantSearchPath := "--env=LEAN_PATH=/mathcase/imports:" + strings.Join(base.Manifest.ModuleSearchPath, ":")
	if !containsArg(args, wantSearchPath) || !containsArgPrefix(args, "type=bind,source=", ",target=/mathcase/imports,readonly") {
		t.Fatalf("Docker argv does not bind the versioned module read-only at the leading Lean path: %v", args)
	}
}

func TestGeneratedLeanTransferSourceUsesDistinctConsumerTheoremName(t *testing.T) {
	source := generatedLeanSourceNamed("∀ n : Nat, True", "by\n  exact True.intro", []string{"Init", "MathCaseCandidate"}, leanTransferTheoremName)
	if !strings.Contains(source, "import MathCaseCandidate") || !strings.Contains(source, "theorem mathcase_transfer_candidate") ||
		!strings.Contains(source, "#print axioms mathcase_transfer_candidate") || strings.Contains(source, "theorem mathcase_candidate ") {
		t.Fatalf("transfer source does not separate the imported theorem from its consumer declaration:\n%s", source)
	}
}

func TestLeanSqrt2ReplayBindingAvoidsImportedDuplicateDeclaration(t *testing.T) {
	if leanSqrt2ParentStatement != "Known-result replay: a prime dividing a square divides the underlying natural number; no novelty claim." {
		t.Fatalf("parent replay binding statement = %q; want the exact M0-reviewed catalog wording", leanSqrt2ParentStatement)
	}
	imports := []string{leanSqrt2ChildImportModule}
	binding, err := resolveLeanCandidateBinding(leanSqrt2ParentReplayBindingR2, imports, false)
	if err != nil {
		t.Fatalf("resolveLeanCandidateBinding(versioned parent replay) error = %v", err)
	}
	if binding.module != leanSqrt2ParentReplayModuleR2 || binding.theorem != leanSqrt2ParentReplayTheoremR2 ||
		binding.module == leanCandidateModuleName || binding.theorem == leanDefaultTheoremName || binding.namespace != leanSqrt2ParentReplayNamespace {
		t.Fatalf("versioned parent replay binding = %#v; want a scoped module and theorem distinct from the imported candidate", binding)
	}
	source := generatedLeanSourceForBinding("True", "by\n  exact True.intro", imports, binding)
	for _, required := range []string{
		"import " + leanSqrt2ChildImportModule,
		"namespace " + leanSqrt2ParentReplayNamespace,
		"theorem prime_divisibility_r2 : (True) := by",
		"#print axioms " + leanSqrt2ParentReplayTheoremR2,
		"end " + leanSqrt2ParentReplayNamespace,
	} {
		if !strings.Contains(source, required) {
			t.Fatalf("versioned parent replay source lacks %q:\n%s", required, source)
		}
	}
	if strings.Contains(source, "theorem mathcase_candidate") || strings.Contains(source, "import "+leanCandidateModuleName) {
		t.Fatalf("versioned parent replay source reuses the collision-prone declaration or module:\n%s", source)
	}
	if _, err := resolveLeanCandidateBinding(leanSqrt2ParentReplayBindingR2, []string{leanSqrt2ChildImportModule, "Init"}, false); err == nil {
		t.Fatal("versioned parent replay binding accepted an unpinned import closure")
	}
	if _, err := resolveLeanCandidateBinding(leanSqrt2ParentReplayBindingR2, imports, true); err == nil {
		t.Fatal("versioned standalone parent binding was accepted for an imported-artifact consumer")
	}
	problem := domain.MathProblem{
		ID:            leanSqrt2ParentProblemID,
		Statement:     leanSqrt2ParentStatement,
		LeanStatement: leanSqrt2ParentLeanStatement,
	}
	if err := ValidateLeanCandidateBinding(leanSqrt2ParentReplayBindingR2, problem, imports, false); err != nil {
		t.Fatalf("exact reviewed parent problem was rejected for versioned binding: %v", err)
	}
	problem.Statement += " Extra claim."
	if err := ValidateLeanCandidateBinding(leanSqrt2ParentReplayBindingR2, problem, imports, false); err == nil {
		t.Fatal("versioned binding accepted a changed informal statement")
	}
}

func TestLeanImportedArtifactRejectsWrongModuleName(t *testing.T) {
	artifact := &LeanImportedArtifact{ModuleName: "OtherModule"}
	if err := artifact.Validate([]string{"Init", "OtherModule"}); err == nil || !strings.Contains(err.Error(), "supported MathCase proof module") {
		t.Fatalf("Validate(unsupported module) error = %v, want module refusal", err)
	}
}
