package solver

import (
	"bytes"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"strings"

	"github.com/DarthCeltic/MathCase/internal/domain"
	"github.com/DarthCeltic/MathCase/internal/state"
)

const (
	maxLeanImportedArtifactBytes      = 4 << 20
	maxLeanImportedSourceReceiptBytes = 8 << 20
	maxLeanImportedSourceProblemBytes = 64 << 10
	maxLeanImportedSourcePacketBytes  = 64 << 10
)

// LeanImportedArtifact is a previously passed, M0-bound MathCase proof module
// that a later local candidate imports. Its full source evidence is retained
// so the consumer receipt can reopen the dependency without mutable side files.
type LeanImportedArtifact struct {
	ModuleName                    string
	EvidenceID                    string
	SourceProblemID               string
	SourceProofSHA256             string
	SourceReceiptSHA256           string
	SourceReceiptJSON             []byte
	SourceProblemJSONSHA256       string
	SourceProblemJSON             []byte
	SourcePacketSHA256            string
	SourcePacketJSON              []byte
	SourceM0CatalogSnapshotSHA256 string
	SourceM0StatementAuditID      string
	SourceSnapshotID              string
	SourceSnapshotManifestSHA256  string
	SourceImage                   string
	SourceToolchain               string
	ArtifactSHA256                string
	ArtifactBytes                 []byte
}

// LeanImportedArtifactReceipt preserves exact module bytes and the source
// receipt, source problem, and M0-reviewed imported-proof packet.
type LeanImportedArtifactReceipt struct {
	ModuleName                    string `json:"module_name"`
	EvidenceID                    string `json:"evidence_id"`
	SourceProblemID               string `json:"source_problem_id"`
	SourceProofSHA256             string `json:"source_proof_sha256"`
	SourceReceiptSHA256           string `json:"source_receipt_sha256"`
	SourceReceiptJSON             []byte `json:"source_receipt_json_base64"`
	SourceProblemJSONSHA256       string `json:"source_problem_json_sha256"`
	SourceProblemJSON             []byte `json:"source_problem_json_base64"`
	SourcePacketSHA256            string `json:"source_packet_sha256"`
	SourcePacketJSON              []byte `json:"source_packet_json_base64"`
	SourceM0CatalogSnapshotSHA256 string `json:"source_m0_catalog_snapshot_sha256"`
	SourceM0StatementAuditID      string `json:"source_m0_statement_audit_evidence_id"`
	SourceSnapshotID              string `json:"source_snapshot_id"`
	SourceSnapshotManifestSHA256  string `json:"source_snapshot_manifest_sha256"`
	SourceImage                   string `json:"source_image"`
	SourceToolchain               string `json:"source_toolchain"`
	ArtifactSHA256                string `json:"artifact_sha256"`
	ArtifactBytes                 []byte `json:"artifact_base64"`
}

func (a *LeanImportedArtifact) Validate(imports []string) error {
	if a == nil {
		return nil
	}
	if !supportedLeanImportedArtifactModule(a.ModuleName) || !leanImportPattern.MatchString(a.ModuleName) ||
		strings.Contains(a.ModuleName, ".") || !containsString(imports, a.ModuleName) {
		return errors.New("Lean imported artifact must bind a supported MathCase proof module in the exact import list")
	}
	if state.ValidateIdentifier("imported Lean evidence ID", a.EvidenceID) != nil ||
		state.ValidateIdentifier("imported Lean source problem ID", a.SourceProblemID) != nil ||
		state.ValidateIdentifier("imported source M0 statement audit evidence ID", a.SourceM0StatementAuditID) != nil {
		return errors.New("Lean imported artifact has an invalid source evidence or problem identity")
	}
	if !validSHA256(a.SourceProofSHA256) || !validSHA256(a.SourceReceiptSHA256) ||
		!validSHA256(a.SourceProblemJSONSHA256) || !validSHA256(a.SourcePacketSHA256) ||
		!validSHA256(a.SourceM0CatalogSnapshotSHA256) || !validSHA256(a.SourceSnapshotID) ||
		!validSHA256(a.SourceSnapshotManifestSHA256) || !validImageDigest(a.SourceImage) ||
		a.SourceToolchain != defaultLeanToolchain {
		return errors.New("Lean imported artifact is missing a valid source receipt, review, snapshot, image, or toolchain identity")
	}
	if len(a.SourceReceiptJSON) == 0 || len(a.SourceReceiptJSON) > maxLeanImportedSourceReceiptBytes ||
		len(a.SourceProblemJSON) == 0 || len(a.SourceProblemJSON) > maxLeanImportedSourceProblemBytes ||
		len(a.SourcePacketJSON) == 0 || len(a.SourcePacketJSON) > maxLeanImportedSourcePacketBytes {
		return errors.New("Lean imported artifact source receipt, problem, or review packet is empty or oversized")
	}
	if !bytesMatchSHA256(a.SourceReceiptJSON, a.SourceReceiptSHA256) ||
		!bytesMatchSHA256(a.SourceProblemJSON, a.SourceProblemJSONSHA256) ||
		!bytesMatchSHA256(a.SourcePacketJSON, a.SourcePacketSHA256) {
		return errors.New("Lean imported artifact source receipt, problem, or review packet bytes do not match their digests")
	}
	if len(a.ArtifactBytes) == 0 || len(a.ArtifactBytes) > maxLeanImportedArtifactBytes || !validSHA256(a.ArtifactSHA256) {
		return errors.New("Lean imported artifact is empty, oversized, or missing its digest")
	}
	if !bytesMatchSHA256(a.ArtifactBytes, a.ArtifactSHA256) {
		return errors.New("Lean imported artifact bytes do not match the source receipt digest")
	}
	return a.validateSourceEvidence()
}

func supportedLeanImportedArtifactModule(moduleName string) bool {
	return moduleName == leanCandidateModuleName || moduleName == leanSqrt2ParentReplayModuleR2
}

func (a *LeanImportedArtifact) validateSourceEvidence() error {
	var problem domain.MathProblem
	if err := decodeLeanImportedSourceJSON(a.SourceProblemJSON, &problem); err != nil {
		return fmt.Errorf("Lean imported artifact source problem is invalid: %w", err)
	}
	var source LeanVerificationReceipt
	if err := decodeLeanImportedSourceJSON(a.SourceReceiptJSON, &source); err != nil {
		return fmt.Errorf("Lean imported artifact source receipt is invalid: %w", err)
	}
	disposition, err := ValidateExecutionBoundAttemptReceipt(source, problem)
	if err != nil || disposition != LeanAttemptProofPassed || len(source.ImportedArtifacts) != 0 {
		return errors.New("Lean imported artifact source receipt is not a standalone, passed execution-bound proof")
	}
	if source.EvidenceID != a.EvidenceID || source.ProblemID != a.SourceProblemID ||
		source.ProofSHA256 != a.SourceProofSHA256 || source.SnapshotID != a.SourceSnapshotID ||
		source.SnapshotManifestSHA256 != a.SourceSnapshotManifestSHA256 || source.ExecutionImage != a.SourceImage ||
		source.Toolchain != a.SourceToolchain || source.CompiledArtifactStatus != "CAPTURED" ||
		source.CompiledArtifactSHA256 != a.ArtifactSHA256 || !bytes.Equal(source.CompiledArtifact, a.ArtifactBytes) {
		return errors.New("Lean imported artifact does not exactly match its passed source proof receipt")
	}
	statementDigest, err := domain.ProblemStatementDigest(problem.ID, problem.Statement, problem.LeanStatement)
	if err != nil || statementDigest != source.ProblemStatementSHA256 {
		return errors.New("Lean imported artifact source problem does not match its proof receipt statement")
	}
	var packet leanImportedSourcePacket
	if err := json.Unmarshal(a.SourcePacketJSON, &packet); err != nil {
		return fmt.Errorf("Lean imported artifact source review packet is invalid: %w", err)
	}
	if packet.SchemaVersion != "mathcase-imported-proof-packet-v1" || packet.Status != "VERIFIED_FOR_EXACT_FORMAL_STATEMENT" ||
		packet.ProblemID != source.ProblemID || packet.ProblemJSONSHA256 != a.SourceProblemJSONSHA256 ||
		packet.ProblemStatementSHA256 != source.ProblemStatementSHA256 || packet.M0CatalogSnapshotSHA256 != a.SourceM0CatalogSnapshotSHA256 ||
		packet.M0StatementAuditEvidenceID != a.SourceM0StatementAuditID || packet.ProofSHA256 != source.ProofSHA256 ||
		packet.RightsStatus != domain.ImportedProofRightsClearedByCatalog ||
		packet.SourceUseAuthorizationStatus != domain.ImportedProofRightsClearedByCatalog || packet.LeanEvidenceID != source.EvidenceID ||
		packet.LeanReceiptSHA256 != a.SourceReceiptSHA256 || packet.LeanStatus != "PASSED" ||
		!packet.KernelPassed || !packet.AxiomsPassed || !packet.HumanReviewRequired {
		return errors.New("Lean imported artifact source packet does not bind its M0-reviewed problem and passed receipt")
	}
	return nil
}

type leanImportedSourcePacket struct {
	SchemaVersion                string `json:"schema_version"`
	Status                       string `json:"status"`
	ProblemID                    string `json:"problem_id"`
	ProblemJSONSHA256            string `json:"problem_json_sha256"`
	ProblemStatementSHA256       string `json:"problem_statement_sha256"`
	M0CatalogSnapshotSHA256      string `json:"m0_catalog_snapshot_sha256"`
	M0StatementAuditEvidenceID   string `json:"m0_statement_audit_evidence_id"`
	ProofSHA256                  string `json:"proof_sha256"`
	RightsStatus                 string `json:"rights_status"`
	SourceUseAuthorizationStatus string `json:"source_use_authorization_status"`
	LeanEvidenceID               string `json:"lean_evidence_id"`
	LeanReceiptSHA256            string `json:"lean_receipt_sha256"`
	LeanStatus                   string `json:"lean_status"`
	KernelPassed                 bool   `json:"kernel_passed"`
	AxiomsPassed                 bool   `json:"axioms_passed"`
	HumanReviewRequired          bool   `json:"human_review_required"`
}

func (a *LeanImportedArtifact) receipt() *LeanImportedArtifactReceipt {
	if a == nil {
		return nil
	}
	return &LeanImportedArtifactReceipt{
		ModuleName: a.ModuleName, EvidenceID: a.EvidenceID, SourceProblemID: a.SourceProblemID,
		SourceProofSHA256: a.SourceProofSHA256, SourceReceiptSHA256: a.SourceReceiptSHA256,
		SourceReceiptJSON:       append([]byte(nil), a.SourceReceiptJSON...),
		SourceProblemJSONSHA256: a.SourceProblemJSONSHA256, SourceProblemJSON: append([]byte(nil), a.SourceProblemJSON...),
		SourcePacketSHA256: a.SourcePacketSHA256, SourcePacketJSON: append([]byte(nil), a.SourcePacketJSON...),
		SourceM0CatalogSnapshotSHA256: a.SourceM0CatalogSnapshotSHA256, SourceM0StatementAuditID: a.SourceM0StatementAuditID,
		SourceSnapshotID: a.SourceSnapshotID, SourceSnapshotManifestSHA256: a.SourceSnapshotManifestSHA256,
		SourceImage: a.SourceImage, SourceToolchain: a.SourceToolchain, ArtifactSHA256: a.ArtifactSHA256,
		ArtifactBytes: append([]byte(nil), a.ArtifactBytes...),
	}
}

func importedArtifactReceipts(artifact *LeanImportedArtifact) []LeanImportedArtifactReceipt {
	if artifact == nil {
		return nil
	}
	return []LeanImportedArtifactReceipt{*artifact.receipt()}
}

func validateLeanImportedArtifactReceipts(artifacts []LeanImportedArtifactReceipt, imports []string) ([]string, error) {
	if len(artifacts) > 1 {
		return nil, errors.New("Lean receipt contains more than one imported MathCase artifact")
	}
	modules := make([]string, 0, len(artifacts))
	for _, artifact := range artifacts {
		candidate := &LeanImportedArtifact{
			ModuleName: artifact.ModuleName, EvidenceID: artifact.EvidenceID, SourceProblemID: artifact.SourceProblemID,
			SourceProofSHA256: artifact.SourceProofSHA256, SourceReceiptSHA256: artifact.SourceReceiptSHA256,
			SourceReceiptJSON:       artifact.SourceReceiptJSON,
			SourceProblemJSONSHA256: artifact.SourceProblemJSONSHA256, SourceProblemJSON: artifact.SourceProblemJSON,
			SourcePacketSHA256: artifact.SourcePacketSHA256, SourcePacketJSON: artifact.SourcePacketJSON,
			SourceM0CatalogSnapshotSHA256: artifact.SourceM0CatalogSnapshotSHA256, SourceM0StatementAuditID: artifact.SourceM0StatementAuditID,
			SourceSnapshotID: artifact.SourceSnapshotID, SourceSnapshotManifestSHA256: artifact.SourceSnapshotManifestSHA256,
			SourceImage: artifact.SourceImage, SourceToolchain: artifact.SourceToolchain,
			ArtifactSHA256: artifact.ArtifactSHA256, ArtifactBytes: artifact.ArtifactBytes,
		}
		if err := candidate.Validate(imports); err != nil {
			return nil, fmt.Errorf("Lean receipt imported artifact is invalid: %w", err)
		}
		modules = append(modules, artifact.ModuleName)
	}
	return modules, nil
}

func decodeLeanImportedSourceJSON(data []byte, target any) error {
	decoder := json.NewDecoder(bytes.NewReader(data))
	decoder.DisallowUnknownFields()
	if err := decoder.Decode(target); err != nil {
		return err
	}
	var extra any
	if err := decoder.Decode(&extra); !errors.Is(err, io.EOF) {
		if err == nil {
			return errors.New("trailing JSON data")
		}
		return err
	}
	return nil
}

func bytesMatchSHA256(data []byte, expected string) bool {
	digest := sha256.Sum256(data)
	return hex.EncodeToString(digest[:]) == expected
}

func leanSnapshotModuleSearchPath(manifest LeanSnapshotManifest, importedModules []string) string {
	base := strings.Join(manifest.ModuleSearchPath, ":")
	if len(importedModules) == 0 {
		return base
	}
	return "/mathcase/imports:" + base
}
