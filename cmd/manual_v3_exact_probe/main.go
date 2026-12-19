// Manual LOCAL probe run for the empty-carrier boundary of Bootstrap #0000.
// It does not prove the universal theorem or pass V3.
package main

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"time"

	"github.com/DarthCeltic/MathCase/internal/domain"
	"github.com/DarthCeltic/MathCase/internal/gateaudit"
	"github.com/DarthCeltic/MathCase/internal/solver"
)

const (
	dossierPath = "data/local/staging/bootstrap-dossier-0000/dossier-revision-v5.json"
	m4Path      = "data/local/staging/bootstrap-dossier-0000/receipts/lean-f3f27190f1ecf49e19e83419ad227c0b.json"
	probeRoot   = "data/local/staging/bootstrap-dossier-0000/v3-local-probes-r2"
)

type report struct {
	SchemaVersion          string                   `json:"schema_version"`
	CreatedAtUTC           time.Time                `json:"created_at_utc"`
	Classification         string                   `json:"classification"`
	ClaimBoundary          string                   `json:"claim_boundary"`
	DossierPath            string                   `json:"dossier_path"`
	DossierSHA256          string                   `json:"dossier_sha256"`
	M4ReceiptPath          string                   `json:"m4_receipt_path"`
	M4ReceiptSHA256        string                   `json:"m4_receipt_sha256"`
	ParentStatementSHA256  string                   `json:"parent_statement_sha256"`
	ProbeInputPath         string                   `json:"probe_input_path"`
	ProbeInputSHA256       string                   `json:"probe_input_sha256"`
	ProbeRun               gateaudit.V3ProbeReceipt `json:"probe_run"`
	LocalRunReceiptPath    string                   `json:"local_run_receipt_path"`
	LocalRunReceiptSHA256  string                   `json:"local_run_receipt_sha256"`
	SnapshotManifestPath   string                   `json:"snapshot_manifest_path"`
	SnapshotManifestSHA256 string                   `json:"snapshot_manifest_sha256"`
	ClassificationNote     string                   `json:"classification_note"`
}

func main() {
	if err := run(); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}

func run() error {
	dossierBytes, err := os.ReadFile(dossierPath)
	if err != nil {
		return err
	}
	var dossier domain.Dossier
	if err := json.Unmarshal(dossierBytes, &dossier); err != nil {
		return fmt.Errorf("decode canonical Bootstrap dossier: %w", err)
	}
	m4Bytes, err := os.ReadFile(m4Path)
	if err != nil {
		return err
	}
	var m4 solver.LeanVerificationReceipt
	if err := json.Unmarshal(m4Bytes, &m4); err != nil {
		return fmt.Errorf("decode pinned M4 receipt: %w", err)
	}
	parentSHA, err := domain.ProblemStatementDigest(dossier.Problem.ID, dossier.Problem.Statement, dossier.Problem.LeanStatement)
	if err != nil {
		return err
	}
	if dossier.Problem.ID != m4.ProblemID || parentSHA != m4.ProblemStatementSHA256 {
		return errors.New("canonical Bootstrap identity does not match the pinned M4 receipt")
	}
	evidenceRoot := filepath.Join(probeRoot, "evidence")
	inputRoot := filepath.Join(evidenceRoot, "inputs")
	receiptRoot := filepath.Join(evidenceRoot, "raw")
	for _, path := range []string{inputRoot, receiptRoot} {
		if err := os.MkdirAll(path, 0o700); err != nil {
			return err
		}
	}
	probe := domain.V3BoundaryProbe{
		Kind: domain.V3BoundaryEmptyObject, ParameterID: "carrier", Value: "empty",
		SourceInstance: "Interpret α as the empty type Fin 0.",
		LeanInstance:   "∀ a b c : Fin 0, a ∈ [b, c] ↔ a = b ∨ a = c",
		Outcome:        domain.V3BoundaryConsistent,
		Rationale:      "Every quantified instance has no carrier values, so the finite specialization is vacuously true.",
		EvidenceID:     "v3-empty-type-r2",
	}
	problem := domain.MathProblem{ID: dossier.Problem.ID, Title: dossier.Problem.Title, Statement: dossier.Problem.Statement, LeanStatement: probe.LeanInstance}
	request := solver.LeanRandomizedCheckRequest{
		Problem: problem, Seed: "4d43563230323632", Binders: []solver.LeanSampleBinder{},
		ClaimBody: probe.LeanInstance, HypothesesBody: "True", Cases: [][]string{{}},
	}
	input := gateaudit.V3ProbeRunInput{
		SchemaVersion: "mathcase-v3-probe-run-input-v1", Probe: probe, ProblemID: problem.ID,
		ParentStatement: dossier.Problem.Statement, InstanceLeanStatement: probe.LeanInstance,
		Seed: request.Seed, Imports: append([]string(nil), m4.Imports...), Binders: request.Binders,
		ClaimBody: request.ClaimBody, HypothesesBody: request.HypothesesBody, Cases: request.Cases,
	}
	inputBytes, err := json.Marshal(input)
	if err != nil {
		return err
	}
	inputPath := filepath.Join(inputRoot, probe.EvidenceID+".json")
	if err := writeExclusive(inputPath, inputBytes); err != nil {
		return err
	}
	inputSHA := digest(inputBytes)
	verifier := solver.LeanVerifier{
		DockerExecutable:     m4.LeanVersionCheck.Execution.DockerExecutable,
		SandboxImage:         m4.ProjectSnapshot.ImageDigest,
		SnapshotManifestPath: m4.SnapshotManifestPath,
		ReceiptRoot:          receiptRoot,
		ExpectedToolchain:    m4.Toolchain,
		Imports:              append([]string(nil), m4.Imports...),
		Timeout:              2 * time.Minute,
	}
	localReceipt, err := verifier.CheckRandomizedCases(context.Background(), request)
	if err != nil {
		return fmt.Errorf("run exact empty-carrier boundary probe in pinned Lean sandbox: %w", err)
	}
	if localReceipt.Status != "SAMPLES_PASS" || localReceipt.TestsRun != 1 || len(localReceipt.Cases) != 1 || localReceipt.Cases[0].ClaimHolds == nil || !*localReceipt.Cases[0].ClaimHolds {
		return fmt.Errorf("empty-carrier probe did not pass: status=%s cases=%d", localReceipt.Status, len(localReceipt.Cases))
	}
	runFilename := localReceipt.EvidenceID + ".randomized.json"
	runPath := filepath.Join(receiptRoot, runFilename)
	runBytes, err := os.ReadFile(runPath)
	if err != nil {
		return err
	}
	processExit := -1
	if localReceipt.SandboxExecution.ExitCode != nil {
		processExit = *localReceipt.SandboxExecution.ExitCode
	}
	if processExit != 0 {
		return fmt.Errorf("Lean child process exit code = %d, want 0", processExit)
	}
	probeReceipt := gateaudit.V3ProbeReceipt{
		Probe: probe, SampleIndex: 0,
		Execution: gateaudit.ProcessReceipt{
			EvidenceID: probe.EvidenceID, Kind: "V3_BOUNDARY_PROBE", ProblemID: dossier.Problem.ID,
			ProblemStatementSHA256: localReceipt.ProblemStatementSHA256, RunID: localReceipt.SandboxExecution.ContainerName,
			StartedAt: localReceipt.SandboxExecution.StartedAtUTC, FinishedAt: localReceipt.SandboxExecution.FinishedAtUTC,
			ExitCode: processExit, InputSHA256: inputSHA, InputPath: filepath.ToSlash(filepath.Join("inputs", probe.EvidenceID+".json")),
			OutputPath: filepath.ToSlash(filepath.Join("raw", runFilename)), OutputSHA256: digest(runBytes), Outcome: string(probe.Outcome),
		},
	}
	dossierHash, m4Hash := digest(dossierBytes), digest(m4Bytes)
	manifestBytes, err := os.ReadFile(m4.SnapshotManifestPath)
	if err != nil {
		return fmt.Errorf("reopen pinned snapshot manifest: %w", err)
	}
	result := report{
		SchemaVersion: "mathcase-bootstrap-v3-exact-local-probe-v1", CreatedAtUTC: time.Now().UTC(), Classification: "LOCAL",
		ClaimBoundary: "One finite empty-carrier specialization only; not the universal theorem, not a V3 pass, and not an independent semantic review.",
		DossierPath:   filepath.ToSlash(dossierPath), DossierSHA256: dossierHash, M4ReceiptPath: filepath.ToSlash(m4Path), M4ReceiptSHA256: m4Hash,
		ParentStatementSHA256: parentSHA, ProbeInputPath: filepath.ToSlash(inputPath), ProbeInputSHA256: inputSHA, ProbeRun: probeReceipt,
		LocalRunReceiptPath: filepath.ToSlash(runPath), LocalRunReceiptSHA256: digest(runBytes),
		SnapshotManifestPath: filepath.ToSlash(m4.SnapshotManifestPath), SnapshotManifestSHA256: digest(manifestBytes),
		ClassificationNote: "No provider call or reviewer clearance was used. V3 remains pending independent review and authenticated reviewer identity.",
	}
	encoded, err := json.MarshalIndent(result, "", "  ")
	if err != nil {
		return err
	}
	encoded = append(encoded, '\n')
	reportPath := filepath.Join(probeRoot, "v3-exact-probe-report-r1.json")
	if err := writeExclusive(reportPath, encoded); err != nil {
		return err
	}
	fmt.Printf("report=%s\nreceipt=%s\nstatus=%s\n", reportPath, runPath, localReceipt.Status)
	return nil
}

func writeExclusive(path string, content []byte) error {
	file, err := os.OpenFile(path, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o600)
	if err != nil {
		return err
	}
	if _, err := file.Write(content); err != nil {
		_ = file.Close()
		return err
	}
	if err := file.Sync(); err != nil {
		_ = file.Close()
		return err
	}
	return file.Close()
}

func digest(content []byte) string {
	sum := sha256.Sum256(content)
	return hex.EncodeToString(sum[:])
}
