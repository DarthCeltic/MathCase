package main

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"strings"
	"time"
	"unicode/utf8"

	"github.com/DarthCeltic/MathCase/internal/catalog"
	"github.com/DarthCeltic/MathCase/internal/domain"
	"github.com/DarthCeltic/MathCase/internal/solver"
	"github.com/DarthCeltic/MathCase/internal/state"
)

const (
	maxImportedProofBytes = 64 << 10
	maxImportedReceipt    = 32 << 20
	importedProofSchema   = "mathcase-imported-proof-packet-v1"
)

type importedProofPacket struct {
	SchemaVersion                string                   `json:"schema_version"`
	CreatedAtUTC                 time.Time                `json:"created_at_utc"`
	Status                       string                   `json:"status"`
	ProblemID                    string                   `json:"problem_id"`
	ProblemJSONSHA256            string                   `json:"problem_json_sha256"`
	ProblemStatementSHA256       string                   `json:"problem_statement_sha256"`
	M0CatalogSnapshotSHA256      string                   `json:"m0_catalog_snapshot_sha256"`
	M0StatementAuditEvidenceID   string                   `json:"m0_statement_audit_evidence_id"`
	ProblemM0StatusInput         string                   `json:"problem_m0_status_input,omitempty"`
	M0AssessmentStatus           string                   `json:"m0_assessment_status"`
	ProofSHA256                  string                   `json:"proof_sha256"`
	CandidateID                  string                   `json:"candidate_id,omitempty"`
	ProofResponseSHA256          string                   `json:"proof_response_sha256,omitempty"`
	ProofResponseFormatStatus    string                   `json:"proof_response_format_status,omitempty"`
	SourceLabel                  string                   `json:"source_label,omitempty"`
	SourceLabelStatus            string                   `json:"source_label_status"`
	ExecutionScope               string                   `json:"execution_scope"`
	RightsStatus                 string                   `json:"rights_status"`
	SourceUseAuthorizationStatus string                   `json:"source_use_authorization_status"`
	NoveltyStatus                string                   `json:"novelty_status"`
	MathCaseDiscoveryClaim       bool                     `json:"mathcase_discovery_claim"`
	HumanReviewRequired          bool                     `json:"human_review_required"`
	LeanEvidenceID               string                   `json:"lean_evidence_id,omitempty"`
	LeanReceiptFile              string                   `json:"lean_receipt_file,omitempty"`
	LeanReceiptSHA256            string                   `json:"lean_receipt_sha256,omitempty"`
	LeanStatus                   string                   `json:"lean_status,omitempty"`
	KernelPassed                 bool                     `json:"kernel_passed"`
	AxiomsPassed                 bool                     `json:"axioms_passed"`
	Summary                      string                   `json:"summary"`
	VerificationError            string                   `json:"verification_error,omitempty"`
	DossierAttachmentStatus      string                   `json:"dossier_attachment_status"`
	ImportedDependency           *importedProofDependency `json:"imported_dependency,omitempty"`
}

const leanProofResponseSchemaVersion = "mathcase-lean-proof-response-v1"

// leanProofCandidateResponse is the only supported structured response from a
// proof proposer. Its target and catalog hashes are checked before Lean is
// invoked; the proof term remains an untrusted candidate.
type leanProofCandidateResponse struct {
	SchemaVersion          string `json:"schema_version"`
	CandidateID            string `json:"candidate_id"`
	ProblemID              string `json:"problem_id"`
	ProblemStatementSHA256 string `json:"problem_statement_sha256"`
	LeanStatementSHA256    string `json:"lean_statement_sha256"`
	CatalogSnapshotSHA256  string `json:"catalog_snapshot_sha256"`
	ProofTerm              string `json:"proof_term"`
}

type importedProofDependency struct {
	ModuleName                    string `json:"module_name"`
	EvidenceID                    string `json:"evidence_id"`
	SourceProblemID               string `json:"source_problem_id"`
	SourceProofSHA256             string `json:"source_proof_sha256"`
	SourceReceiptSHA256           string `json:"source_receipt_sha256"`
	SourceProblemJSONSHA256       string `json:"source_problem_json_sha256"`
	SourcePacketSHA256            string `json:"source_packet_sha256"`
	SourceM0CatalogSnapshotSHA256 string `json:"source_m0_catalog_snapshot_sha256"`
	SourceM0StatementAuditID      string `json:"source_m0_statement_audit_evidence_id"`
	ArtifactSHA256                string `json:"artifact_sha256"`
	SnapshotID                    string `json:"source_snapshot_id"`
	SnapshotManifestSHA256        string `json:"source_snapshot_manifest_sha256"`
	Image                         string `json:"source_image"`
	Toolchain                     string `json:"source_toolchain"`
}

type importedProofVerifier interface {
	Verify(context.Context, domain.MathProblem, string) (solver.Verification, error)
}

func runVerifyImportedProof(args []string, stdout, stderr io.Writer) int {
	flags := flag.NewFlagSet("verify-imported-proof", flag.ContinueOnError)
	flags.SetOutput(stderr)
	problemPath := flags.String("problem", "", "exact MathProblem JSON with informal and Lean statements")
	catalogPath := flags.String("catalog-snapshot", "", "validated M0 catalog snapshot with exact statement review and source-use permissions")
	proofPath := flags.String("proof-term", "", "operator-authored regular file containing one Lean by-block; use --proof-response for worker output")
	proofResponsePath := flags.String("proof-response", "", "strict JSON proof-worker response bound to this exact problem and M0 catalog snapshot")
	operatorAuthoredProof := flags.Bool("operator-authored-proof", false, "attest that --proof-term was entered by the operator, not returned by a proof worker")
	projectRoot := flags.String("lean-project", "", "optional Lake project checked against the qualified snapshot; omit to use the sealed snapshot only")
	snapshotManifest := flags.String("lean-snapshot-manifest", "", "qualified Lean snapshot manifest; no environment fallback")
	imageDefault := strings.TrimSpace(os.Getenv("MATHCASE_LEAN_SANDBOX_IMAGE"))
	leanImage := flags.String("lean-image", imageDefault, "immutable sha256 Lean sandbox image ID; defaults to MATHCASE_LEAN_SANDBOX_IMAGE")
	dockerExecutable := flags.String("docker-executable", "docker", "local Docker executable")
	importsValue := flags.String("imports", "Init", "comma-separated imports covered by the qualified snapshot")
	candidateBinding := flags.String("candidate-binding", "", "optional versioned MathCase candidate module/theorem binding")
	dependencyProblemPath := flags.String("dependency-problem", "", "exact source problem JSON for one previously passed MathCase module")
	dependencyReceiptPath := flags.String("dependency-receipt", "", "execution-bound Lean receipt for the imported source proof")
	dependencyPacketPath := flags.String("dependency-packet", "", "M0-reviewed imported-proof packet for the source proof")
	workspaceRoot := flags.String("workspace-root", "", "optional temporary verification workspace root")
	receiptRoot := flags.String("receipt-root", "", "local durable Lean receipt directory")
	packetPath := flags.String("packet-output", "", "new imported-proof packet path; existing files are never overwritten")
	sourceLabel := flags.String("source-label", "", "optional operator-entered origin label; not a rights or provenance review")
	timeout := flags.Duration("timeout", 2*time.Minute, "bounded Lean verification timeout (maximum 30m)")
	if err := flags.Parse(args); err != nil {
		if errors.Is(err, flag.ErrHelp) {
			return 0
		}
		return 2
	}
	if flags.NArg() != 0 || strings.TrimSpace(*problemPath) == "" || strings.TrimSpace(*catalogPath) == "" || strings.TrimSpace(*packetPath) == "" {
		fmt.Fprintln(stderr, "verify-imported-proof requires --problem, --catalog-snapshot, exactly one proof input, and --packet-output")
		return 2
	}
	if (strings.TrimSpace(*proofPath) == "") == (strings.TrimSpace(*proofResponsePath) == "") {
		fmt.Fprintln(stderr, "verify-imported-proof requires exactly one of --proof-term or --proof-response")
		return 2
	}
	if strings.TrimSpace(*proofPath) != "" && !*operatorAuthoredProof {
		fmt.Fprintln(stderr, "--proof-term requires --operator-authored-proof; proof-worker output must use the bound --proof-response JSON envelope")
		return 2
	}
	if strings.TrimSpace(*proofPath) == "" && *operatorAuthoredProof {
		fmt.Fprintln(stderr, "--operator-authored-proof applies only to --proof-term")
		return 2
	}
	if len(*sourceLabel) > 512 || !utf8.ValidString(*sourceLabel) || strings.ContainsRune(*sourceLabel, '\x00') {
		fmt.Fprintln(stderr, "source label must be valid UTF-8, no longer than 512 bytes, and contain no NUL")
		return 2
	}

	problemBytes, problem, err := loadImportedProofProblem(*problemPath)
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: load imported-proof problem: %v\n", err)
		return 2
	}
	var proofBytes, proofResponseBytes []byte
	if strings.TrimSpace(*proofPath) != "" {
		proofBytes, err = readRegularInput(*proofPath, "imported Lean proof term", maxImportedProofBytes)
		if err != nil {
			fmt.Fprintf(stderr, "mathcase: load imported Lean proof term: %v\n", err)
			return 2
		}
		if !utf8.Valid(proofBytes) || strings.ContainsRune(string(proofBytes), '\x00') {
			fmt.Fprintln(stderr, "imported Lean proof term must be valid UTF-8 and contain no NUL")
			return 2
		}
	} else {
		proofResponseBytes, err = readRegularInput(*proofResponsePath, "structured Lean proof response", maxImportedProofBytes)
		if err != nil {
			fmt.Fprintf(stderr, "mathcase: load structured Lean proof response: %v\n", err)
			return 2
		}
	}
	catalogSnapshot, err := loadCatalogSnapshot(*catalogPath)
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: load exact M0 catalog snapshot: %v\n", err)
		return 2
	}
	statementAuditEvidenceID, authorizationErr := validateImportedProofSourceUse(catalogSnapshot, problem)
	if authorizationErr != nil {
		packet := runImportedProofVerification(context.Background(), nil, problemBytes, problem, proofBytes,
			*sourceLabel, "", catalogSnapshot.ContentSHA256, statementAuditEvidenceID, authorizationErr)
		if len(proofResponseBytes) != 0 {
			packet.ProofResponseSHA256 = digestBytes(proofResponseBytes)
			packet.ProofResponseFormatStatus = "NOT_PARSED_SOURCE_USE_BLOCKED"
		}
		return writeImportedProofPacket(packet, *packetPath, stdout, stderr)
	}
	var proofResponse *leanProofCandidateResponse
	if len(proofResponseBytes) != 0 {
		parsed, parseErr := parseLeanProofCandidateResponse(proofResponseBytes, problem, catalogSnapshot.ContentSHA256)
		if parseErr != nil {
			packet := rejectedImportedProofResponsePacket(problemBytes, problem, catalogSnapshot.ContentSHA256, statementAuditEvidenceID, proofResponseBytes, parseErr)
			return writeImportedProofPacket(packet, *packetPath, stdout, stderr)
		}
		proofResponse = &parsed
		proofBytes = []byte(parsed.ProofTerm)
	}
	if strings.TrimSpace(*snapshotManifest) == "" || strings.TrimSpace(*leanImage) == "" || strings.TrimSpace(*receiptRoot) == "" {
		fmt.Fprintln(stderr, "a cleared M0 source-use decision also requires --lean-snapshot-manifest, --lean-image, and --receipt-root")
		return 2
	}
	if *timeout <= 0 || *timeout > 30*time.Minute {
		fmt.Fprintln(stderr, "verify-imported-proof timeout must be positive and no greater than 30m")
		return 2
	}
	if err := state.ValidateIdentifier("problem ID", problem.ID); err != nil {
		fmt.Fprintf(stderr, "mathcase: invalid imported-proof problem ID: %v\n", err)
		return 2
	}
	imports := parseImports(*importsValue)
	if len(imports) == 0 {
		fmt.Fprintln(stderr, "verify-imported-proof requires at least one --imports entry")
		return 2
	}
	dependencyFlagsSet := 0
	for _, value := range []string{*dependencyProblemPath, *dependencyReceiptPath, *dependencyPacketPath} {
		if strings.TrimSpace(value) != "" {
			dependencyFlagsSet++
		}
	}
	if dependencyFlagsSet != 0 && dependencyFlagsSet != 3 {
		fmt.Fprintln(stderr, "MathCase dependency import requires --dependency-problem, --dependency-receipt, and --dependency-packet together")
		return 2
	}
	if err := validateImportedProofCandidateBinding(*candidateBinding, problem, imports, dependencyFlagsSet); err != nil {
		fmt.Fprintf(stderr, "mathcase: %v\n", err)
		return 2
	}
	var importedArtifact *solver.LeanImportedArtifact
	if dependencyFlagsSet == 3 {
		importedArtifact, err = loadLeanImportedArtifact(*dependencyProblemPath, *dependencyReceiptPath, *dependencyPacketPath)
		if err != nil {
			fmt.Fprintf(stderr, "mathcase: load prior checked MathCase dependency: %v\n", err)
			return 2
		}
		if importedArtifact.SourceProblemID == problem.ID {
			fmt.Fprintln(stderr, "MathCase dependency import cannot use the consumer problem as its own source")
			return 2
		}
		if containsStringValue(imports, importedArtifact.ModuleName) {
			fmt.Fprintln(stderr, "MathCase dependency module must not already appear in --imports")
			return 2
		}
		imports = append(imports, importedArtifact.ModuleName)
	}
	project, toolchain, err := loadImportedProofProject(*projectRoot)
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: load optional Lean project: %v\n", err)
		return 2
	}
	verifier := solver.LeanVerifier{
		DockerExecutable:     *dockerExecutable,
		SandboxImage:         *leanImage,
		SnapshotManifestPath: *snapshotManifest,
		ProjectRoot:          project,
		WorkspaceRoot:        *workspaceRoot,
		ReceiptRoot:          *receiptRoot,
		ExpectedToolchain:    toolchain,
		Imports:              imports,
		ImportedArtifact:     importedArtifact,
		CandidateBinding:     *candidateBinding,
		Timeout:              *timeout,
	}
	packet := runImportedProofVerification(context.Background(), verifier, problemBytes, problem, proofBytes, *sourceLabel, *receiptRoot,
		catalogSnapshot.ContentSHA256, statementAuditEvidenceID, authorizationErr)
	if proofResponse != nil {
		packet.CandidateID = proofResponse.CandidateID
		packet.ProofResponseSHA256 = digestBytes(proofResponseBytes)
		packet.ProofResponseFormatStatus = "VALIDATED_STRUCTURED_PROOF_RESPONSE_V1"
		packet.SourceLabel = "structured Lean proof-worker response"
		packet.SourceLabelStatus = "MODEL_RESPONSE_CAPTURED_NOT_INDEPENDENTLY_VERIFIED"
	}
	if importedArtifact != nil && packet.LeanReceiptFile != "" {
		if receiptBytes, readErr := readRegularInput(filepath.Join(*receiptRoot, packet.LeanReceiptFile), "dependency-bound Lean receipt", maxImportedReceipt); readErr == nil {
			var receipt solver.LeanVerificationReceipt
			if decodeErr := decodeStrictJSON(receiptBytes, &receipt, "dependency-bound Lean receipt"); decodeErr == nil && len(receipt.ImportedArtifacts) == 1 {
				dependency := receipt.ImportedArtifacts[0]
				packet.ImportedDependency = &importedProofDependency{
					ModuleName: dependency.ModuleName, EvidenceID: dependency.EvidenceID, SourceProblemID: dependency.SourceProblemID,
					SourceProofSHA256: dependency.SourceProofSHA256, SourceReceiptSHA256: dependency.SourceReceiptSHA256,
					SourceProblemJSONSHA256: dependency.SourceProblemJSONSHA256, SourcePacketSHA256: dependency.SourcePacketSHA256,
					SourceM0CatalogSnapshotSHA256: dependency.SourceM0CatalogSnapshotSHA256,
					SourceM0StatementAuditID:      dependency.SourceM0StatementAuditID,
					ArtifactSHA256:                dependency.ArtifactSHA256, SnapshotID: dependency.SourceSnapshotID,
					SnapshotManifestSHA256: dependency.SourceSnapshotManifestSHA256, Image: dependency.SourceImage,
					Toolchain: dependency.SourceToolchain,
				}
			}
		}
	}
	return writeImportedProofPacket(packet, *packetPath, stdout, stderr)
}

func validateImportedProofCandidateBinding(binding string, problem domain.MathProblem, imports []string, dependencyFlagsSet int) error {
	if binding == "" {
		return nil
	}
	if dependencyFlagsSet != 0 {
		return errors.New("prime-sqrt2-parent-replay-r2 cannot be combined with an imported proof artifact")
	}
	return solver.ValidateLeanCandidateBinding(binding, problem, imports, false)
}

func loadLeanImportedArtifact(problemPath, receiptPath, packetPath string) (*solver.LeanImportedArtifact, error) {
	problemBytes, problem, err := loadImportedProofProblem(problemPath)
	if err != nil {
		return nil, fmt.Errorf("load dependency problem: %w", err)
	}
	receiptBytes, err := readRegularInput(receiptPath, "dependency Lean receipt", 8<<20)
	if err != nil {
		return nil, fmt.Errorf("load dependency receipt: %w", err)
	}
	var receipt solver.LeanVerificationReceipt
	if err := decodeStrictJSON(receiptBytes, &receipt, "dependency Lean receipt"); err != nil {
		return nil, err
	}
	packetBytes, err := readRegularInput(packetPath, "dependency M0 proof packet", 64<<10)
	if err != nil {
		return nil, fmt.Errorf("load dependency packet: %w", err)
	}
	var packet importedProofPacket
	if err := decodeStrictJSON(packetBytes, &packet, "dependency M0 proof packet"); err != nil {
		return nil, err
	}
	disposition, err := solver.ValidateExecutionBoundAttemptReceipt(receipt, problem)
	if err != nil {
		return nil, fmt.Errorf("dependency receipt failed execution-bound validation: %w", err)
	}
	if disposition != solver.LeanAttemptProofPassed || len(receipt.ImportedArtifacts) != 0 {
		return nil, errors.New("dependency must be one standalone, passed execution-bound MathCase proof")
	}
	problemDigest := sha256.Sum256(problemBytes)
	receiptDigest := sha256.Sum256(receiptBytes)
	packetDigest := sha256.Sum256(packetBytes)
	artifact := &solver.LeanImportedArtifact{
		ModuleName: importedProofCandidateModuleName(receipt), EvidenceID: receipt.EvidenceID, SourceProblemID: receipt.ProblemID,
		SourceProofSHA256: receipt.ProofSHA256, SourceReceiptSHA256: hex.EncodeToString(receiptDigest[:]),
		SourceReceiptJSON: receiptBytes, SourceProblemJSONSHA256: hex.EncodeToString(problemDigest[:]),
		SourceProblemJSON: problemBytes, SourcePacketSHA256: hex.EncodeToString(packetDigest[:]), SourcePacketJSON: packetBytes,
		SourceM0CatalogSnapshotSHA256: packet.M0CatalogSnapshotSHA256,
		SourceM0StatementAuditID:      packet.M0StatementAuditEvidenceID,
		SourceSnapshotID:              receipt.SnapshotID, SourceSnapshotManifestSHA256: receipt.SnapshotManifestSHA256,
		SourceImage: receipt.ExecutionImage, SourceToolchain: receipt.Toolchain,
		ArtifactSHA256: receipt.CompiledArtifactSHA256, ArtifactBytes: append([]byte(nil), receipt.CompiledArtifact...),
	}
	if err := artifact.Validate([]string{"Init", artifact.ModuleName}); err != nil {
		return nil, fmt.Errorf("dependency receipt and M0 packet failed lineage validation: %w", err)
	}
	return artifact, nil
}

func importedProofCandidateModuleName(receipt solver.LeanVerificationReceipt) string {
	if receipt.CandidateModuleName != "" {
		return receipt.CandidateModuleName
	}
	return "MathCaseCandidate"
}

func loadImportedProofProject(root string) (string, string, error) {
	if strings.TrimSpace(root) == "" {
		return "", "", nil
	}
	project, err := filepath.Abs(root)
	if err != nil {
		return "", "", fmt.Errorf("resolve selected Lean project: %w", err)
	}
	toolchainBytes, err := os.ReadFile(filepath.Join(project, "lean-toolchain"))
	if err != nil || strings.TrimSpace(string(toolchainBytes)) == "" {
		return "", "", errors.New("selected Lean project must contain a nonempty lean-toolchain pin")
	}
	return project, strings.TrimSpace(string(toolchainBytes)), nil
}

func writeImportedProofPacket(packet importedProofPacket, packetPath string, stdout, stderr io.Writer) int {
	packetBytes, err := json.MarshalIndent(packet, "", "  ")
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: encode imported-proof packet: %v\n", err)
		return 2
	}
	packetBytes = append(packetBytes, '\n')
	if err := writeNewRegularOutput(packetPath, packetBytes); err != nil {
		fmt.Fprintf(stderr, "mathcase: preserve imported-proof packet: %v\n", err)
		return 2
	}
	if _, err := stdout.Write(packetBytes); err != nil {
		fmt.Fprintf(stderr, "mathcase: write imported-proof packet summary: %v\n", err)
		return 2
	}
	if packet.Status != "VERIFIED_FOR_EXACT_FORMAL_STATEMENT" {
		return 1
	}
	return 0
}

func loadImportedProofProblem(path string) ([]byte, domain.MathProblem, error) {
	data, err := readRegularInput(path, "problem JSON", maxProblemFileBytes)
	if err != nil {
		return nil, domain.MathProblem{}, err
	}
	var problem domain.MathProblem
	if err := decodeStrictJSON(data, &problem, "problem"); err != nil {
		return nil, domain.MathProblem{}, err
	}
	if strings.TrimSpace(problem.ID) == "" || strings.TrimSpace(problem.Statement) == "" || strings.TrimSpace(problem.LeanStatement) == "" {
		return nil, domain.MathProblem{}, errors.New("problem ID, informal statement, and Lean statement are required")
	}
	if err := state.ValidateIdentifier("problem ID", problem.ID); err != nil {
		return nil, domain.MathProblem{}, err
	}
	return data, problem, nil
}

func parseLeanProofCandidateResponse(raw []byte, problem domain.MathProblem, catalogSnapshotSHA256 string) (leanProofCandidateResponse, error) {
	if len(raw) == 0 || len(raw) > maxImportedProofBytes || !utf8.Valid(raw) || strings.ContainsRune(string(raw), '\x00') {
		return leanProofCandidateResponse{}, errors.New("structured proof response must be non-empty bounded UTF-8 JSON without NUL")
	}
	var response leanProofCandidateResponse
	if err := decodeStrictJSON(raw, &response, "Lean proof response"); err != nil {
		return leanProofCandidateResponse{}, err
	}
	if response.SchemaVersion != leanProofResponseSchemaVersion {
		return leanProofCandidateResponse{}, errors.New("unsupported Lean proof response schema")
	}
	if err := state.ValidateIdentifier("proof candidate ID", response.CandidateID); err != nil {
		return leanProofCandidateResponse{}, err
	}
	if response.ProblemID != problem.ID {
		return leanProofCandidateResponse{}, errors.New("proof response problem ID does not match the exact pinned problem")
	}
	if !isCanonicalSHA256(response.CatalogSnapshotSHA256) || response.CatalogSnapshotSHA256 != catalogSnapshotSHA256 {
		return leanProofCandidateResponse{}, errors.New("proof response catalog digest does not match the exact validated M0 snapshot")
	}
	problemStatementSHA256, err := domain.ProblemStatementDigest(problem.ID, problem.Statement, problem.LeanStatement)
	if err != nil || !isCanonicalSHA256(response.ProblemStatementSHA256) || response.ProblemStatementSHA256 != problemStatementSHA256 {
		return leanProofCandidateResponse{}, errors.New("proof response statement digest does not match the exact informal and Lean statements")
	}
	leanStatementHash := sha256.Sum256([]byte(problem.LeanStatement))
	if !isCanonicalSHA256(response.LeanStatementSHA256) || response.LeanStatementSHA256 != hex.EncodeToString(leanStatementHash[:]) {
		return leanProofCandidateResponse{}, errors.New("proof response Lean-statement digest does not match the exact target bytes")
	}
	if err := solver.ValidateLeanProofTerm(response.ProofTerm); err != nil {
		return leanProofCandidateResponse{}, fmt.Errorf("proof response term format: %w", err)
	}
	return response, nil
}

func rejectedImportedProofResponsePacket(problemBytes []byte, problem domain.MathProblem, catalogSnapshotSHA256, statementAuditEvidenceID string, rawResponse []byte, rejection error) importedProofPacket {
	problemHash := sha256.Sum256(problemBytes)
	statementSHA256, _ := domain.ProblemStatementDigest(problem.ID, problem.Statement, problem.LeanStatement)
	return importedProofPacket{
		SchemaVersion: importedProofSchema, CreatedAtUTC: time.Now().UTC(), Status: "PROOF_RESPONSE_REJECTED",
		ProblemID: problem.ID, ProblemJSONSHA256: hex.EncodeToString(problemHash[:]),
		ProblemStatementSHA256: statementSHA256, M0CatalogSnapshotSHA256: catalogSnapshotSHA256,
		M0StatementAuditEvidenceID: statementAuditEvidenceID, ProblemM0StatusInput: problem.M0Status,
		M0AssessmentStatus: "NOT_ASSESSED_OR_CHANGED", ProofResponseSHA256: digestBytes(rawResponse),
		ProofResponseFormatStatus: "REJECTED", SourceLabel: "structured Lean proof-worker response",
		SourceLabelStatus: "MODEL_RESPONSE_CAPTURED_NOT_INDEPENDENTLY_VERIFIED",
		ExecutionScope:    domain.ImportedProofSingleCheckDisposition, RightsStatus: domain.ImportedProofRightsClearedByCatalog,
		SourceUseAuthorizationStatus: "CLEARED_BY_PINNED_M0_CATALOG", NoveltyStatus: "NOT_ASSESSED",
		MathCaseDiscoveryClaim: false, HumanReviewRequired: true,
		Summary:           "The structured proof response was rejected before Lean; no proof attempt was run.",
		VerificationError: rejection.Error(), DossierAttachmentStatus: "NOT_ATTACHED",
	}
}

func runImportedProofVerification(ctx context.Context, verifier importedProofVerifier, problemBytes []byte, problem domain.MathProblem, proofBytes []byte, sourceLabel, receiptRoot, catalogSnapshotSHA256, statementAuditEvidenceID string, authorizationErr error) importedProofPacket {
	problemHash := sha256.Sum256(problemBytes)
	proofHash := sha256.Sum256(proofBytes)
	statementDigest, digestErr := domain.ProblemStatementDigest(problem.ID, problem.Statement, problem.LeanStatement)
	packet := importedProofPacket{
		SchemaVersion: importedProofSchema, CreatedAtUTC: time.Now().UTC(), Status: "PREFLIGHT_OR_INFRASTRUCTURE_FAILURE",
		ProblemID: problem.ID, ProblemJSONSHA256: hex.EncodeToString(problemHash[:]),
		ProblemStatementSHA256: statementDigest, M0CatalogSnapshotSHA256: catalogSnapshotSHA256,
		M0StatementAuditEvidenceID: statementAuditEvidenceID, ProblemM0StatusInput: problem.M0Status,
		M0AssessmentStatus: "NOT_ASSESSED_OR_CHANGED",
		ProofSHA256:        hex.EncodeToString(proofHash[:]), SourceLabel: strings.TrimSpace(sourceLabel),
		SourceLabelStatus: "OPERATOR_ENTERED_NOT_VERIFIED",
		ExecutionScope:    domain.ImportedProofSingleCheckDisposition, RightsStatus: domain.ImportedProofRightsUnassessed,
		SourceUseAuthorizationStatus: "BLOCKED_NO_LEAN_RUN",
		NoveltyStatus:                "NOT_ASSESSED", MathCaseDiscoveryClaim: false, HumanReviewRequired: true,
		Summary:                 "No MathCase discovery, M0 status change, source-rights grant, or dossier gate change is implied.",
		DossierAttachmentStatus: "NOT_ATTACHED",
	}
	if digestErr != nil {
		packet.Summary = "Could not compute the exact problem statement digest: " + digestErr.Error()
		return packet
	}
	if authorizationErr != nil {
		packet.Status = "SOURCE_USE_BLOCKED"
		packet.Summary = "No Lean proof attempt was run because the exact M0 statement or source-use clearance did not pass: " + authorizationErr.Error()
		return packet
	}
	if verifier == nil {
		packet.Summary = "No local Lean verifier was configured."
		return packet
	}
	if !isCanonicalSHA256(catalogSnapshotSHA256) || statementAuditEvidenceID == "" {
		packet.Status = "SOURCE_USE_BLOCKED"
		packet.Summary = "No Lean proof attempt was run because the exact M0 authorization binding is incomplete."
		return packet
	}
	packet.RightsStatus = domain.ImportedProofRightsClearedByCatalog
	packet.SourceUseAuthorizationStatus = "CLEARED_BY_PINNED_M0_CATALOG"
	verificationResult, verifyErr := verifier.Verify(ctx, problem, string(proofBytes))
	packet.LeanEvidenceID = verificationResult.EvidenceID
	packet.KernelPassed = verificationResult.KernelPassed
	packet.AxiomsPassed = verificationResult.AxiomsPassed
	packet.Summary = verificationResult.Summary
	if verifyErr != nil {
		packet.VerificationError = verifyErr.Error()
	}
	if verificationResult.EvidenceID == "" {
		if verifyErr != nil {
			packet.Summary = "Lean preflight did not produce a proof-attempt receipt: " + verifyErr.Error()
		}
		return packet
	}
	packet.LeanReceiptFile = verificationResult.EvidenceID + ".json"
	receiptPath := filepath.Join(receiptRoot, packet.LeanReceiptFile)
	receiptBytes, err := readRegularInput(receiptPath, "imported-proof Lean receipt", maxImportedReceipt)
	if err != nil {
		packet.Status = "RECEIPT_MISSING_OR_UNSAFE"
		packet.Summary = "Lean returned an evidence ID, but its exact receipt could not be safely reopened: " + err.Error()
		return packet
	}
	receiptHash := sha256.Sum256(receiptBytes)
	packet.LeanReceiptSHA256 = hex.EncodeToString(receiptHash[:])
	var receipt solver.LeanVerificationReceipt
	if err := decodeStrictJSON(receiptBytes, &receipt, "imported-proof Lean receipt"); err != nil {
		packet.Status = "RECEIPT_UNQUALIFIED"
		packet.Summary = "The saved Lean receipt was not a typed execution-bound proof receipt: " + err.Error()
		return packet
	}
	packet.LeanStatus = receipt.Status
	disposition, receiptErr := solver.ValidateExecutionBoundAttemptReceipt(receipt, problem)
	if receiptErr != nil || receipt.EvidenceID != verificationResult.EvidenceID || receipt.ProofSHA256 != packet.ProofSHA256 {
		packet.Status = "RECEIPT_UNQUALIFIED"
		packet.Summary = "The exact Lean receipt did not reopen against this problem and proof input."
		if receiptErr != nil {
			packet.Summary += " " + receiptErr.Error()
		}
		return packet
	}
	switch disposition {
	case solver.LeanAttemptProofPassed:
		if !verificationResult.KernelPassed || !verificationResult.AxiomsPassed {
			packet.Status = "RECEIPT_UNQUALIFIED"
			packet.Summary = "Lean receipt says pass, but the verifier result did not report both kernel and axiom-policy success."
			return packet
		}
		packet.Status = "VERIFIED_FOR_EXACT_FORMAL_STATEMENT"
		packet.Summary = "Lean kernel and configured axiom policy accepted this operator-supplied proof term for the exact supplied formal statement; human statement review remains separate."
	case solver.LeanAttemptRejectedProof:
		packet.Status = "PROOF_REJECTED_BY_LEAN"
		packet.Summary = receipt.Summary
	case solver.LeanAttemptInfrastructureFailure:
		packet.Status = "VERIFICATION_INFRASTRUCTURE_FAILURE"
		packet.Summary = receipt.Summary
	default:
		packet.Status = "RECEIPT_UNQUALIFIED"
		packet.Summary = "The Lean receipt has no recognized proof-attempt disposition."
	}
	return packet
}

func validateImportedProofSourceUse(snapshot catalog.Snapshot, problem domain.MathProblem) (string, error) {
	var target *catalog.Problem
	for index := range snapshot.Problems {
		if snapshot.Problems[index].ID == problem.ID {
			target = &snapshot.Problems[index]
			break
		}
	}
	if target == nil {
		return "", errors.New("problem is absent from the pinned M0 catalog snapshot")
	}
	if target.Kind == catalog.ProblemKindLocalArithmeticTask || problem.Kind == string(catalog.ProblemKindLocalArithmeticTask) {
		return "", errors.New("local arithmetic tasks cannot enter the Lean proof-import path")
	}
	catalogProblem := domain.MathProblem{
		ID: target.ID, Title: target.Title, Statement: target.InformalStatement,
		LeanStatement: target.LeanStatement, M0Status: string(target.Status),
		SourceIDs: append([]string(nil), target.SourceIDs...),
	}
	if problem.Kind != string(target.Kind) || !queueSolveProblemMatchesDossier(problem, catalogProblem) {
		return "", errors.New("problem JSON does not exactly match the pinned M0 statement and source IDs")
	}
	if !target.StatementAudit.Passed {
		return "", errors.New("exact M0 human statement review is not passed")
	}
	if err := validateQueueFirstProofPermission(snapshot, problem.ID); err != nil {
		return "", err
	}
	return target.StatementAudit.EvidenceID, nil
}
