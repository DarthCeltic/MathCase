// Manual local V3 boundary probes for Bootstrap #0000. This checks seven finite
// specializations in the pinned Mathlib image; it does not prove the universal
// theorem or replace an independent semantic review.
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
	"github.com/DarthCeltic/MathCase/internal/solver"
)

const (
	v3BootstrapDossier = "data/local/staging/bootstrap-dossier-0000/dossier-revision-v5.json"
	v3BootstrapM4      = "data/local/staging/bootstrap-dossier-0000/receipts/lean-f3f27190f1ecf49e19e83419ad227c0b.json"
	v3BootstrapReceipt = "data/local/staging/bootstrap-dossier-0000/receipts"
	v3BootstrapM0      = "data/local/staging/bootstrap-dossier-0000/catalog.snapshot.v2.json"
	v3ProbeRoot        = "data/local/staging/bootstrap-dossier-0000/v3-local-probes-r4"
)

type v3ProbeRun struct {
	EvidenceID            string                            `json:"evidence_id"`
	ReceiptPath           string                            `json:"receipt_path"`
	ReceiptSHA256         string                            `json:"receipt_sha256"`
	Status                string                            `json:"status"`
	TestsRun              int                               `json:"tests_run"`
	Cases                 []solver.LeanRandomizedCaseResult `json:"cases"`
	GeneratedSourceSHA256 string                            `json:"generated_source_sha256"`
	ProjectSnapshotSHA256 string                            `json:"project_snapshot_sha256"`
	SnapshotID            string                            `json:"snapshot_id"`
	ExecutionImage        string                            `json:"execution_image"`
	ElapsedMilliseconds   int64                             `json:"elapsed_milliseconds"`
}

type v3ProbeReport struct {
	SchemaVersion           string     `json:"schema_version"`
	CreatedAtUTC            time.Time  `json:"created_at_utc"`
	Classification          string     `json:"classification"`
	ClaimBoundary           string     `json:"claim_boundary"`
	DossierPath             string     `json:"dossier_path"`
	DossierSHA256           string     `json:"dossier_sha256"`
	M4ReceiptPath           string     `json:"m4_receipt_path"`
	M4ReceiptSHA256         string     `json:"m4_receipt_sha256"`
	ProblemID               string     `json:"problem_id"`
	ProblemStatementSHA256  string     `json:"problem_statement_sha256"`
	M0SnapshotPath          string     `json:"m0_snapshot_path"`
	M0SnapshotFileSHA256    string     `json:"m0_snapshot_file_sha256"`
	M0SnapshotContentSHA256 string     `json:"m0_snapshot_content_sha256"`
	FormalStatement         string     `json:"formal_statement"`
	SourceStatement         string     `json:"source_statement"`
	SnapshotManifestPath    string     `json:"snapshot_manifest_path"`
	SnapshotManifestSHA256  string     `json:"snapshot_manifest_sha256"`
	SnapshotID              string     `json:"snapshot_id"`
	Image                   string     `json:"image"`
	Imports                 []string   `json:"imports"`
	ExpectedSourceCases     []string   `json:"expected_source_cases"`
	ProbeRun                v3ProbeRun `json:"probe_run"`
	OverallOutcome          string     `json:"overall_outcome"`
	ReviewerDisposition     string     `json:"reviewer_disposition"`
}

func main() {
	if err := runV3BoundaryProbes(); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}

func runV3BoundaryProbes() error {
	dossierBytes, err := os.ReadFile(v3BootstrapDossier)
	if err != nil {
		return err
	}
	var dossier domain.Dossier
	if err := json.Unmarshal(dossierBytes, &dossier); err != nil {
		return fmt.Errorf("decode Bootstrap dossier: %w", err)
	}
	m4Bytes, err := os.ReadFile(v3BootstrapM4)
	if err != nil {
		return err
	}
	var m4 solver.LeanVerificationReceipt
	if err := json.Unmarshal(m4Bytes, &m4); err != nil {
		return fmt.Errorf("decode pinned M4 receipt: %w", err)
	}
	if dossier.Problem.ID != m4.ProblemID || dossier.Problem.ID != "mathlib_list_mem_pair_v4331" {
		return errors.New("Bootstrap problem ID does not match the pinned M4 receipt")
	}
	statementSHA, err := domain.ProblemStatementDigest(dossier.Problem.ID, dossier.Problem.Statement, dossier.Problem.LeanStatement)
	if err != nil {
		return err
	}
	if statementSHA != m4.ProblemStatementSHA256 || statementSHA != "8032f5b051948e2a71df53f5f73305e1ef6a652a333209cb3117133297a5938c" {
		return errors.New("Bootstrap statement digest does not match the pinned M4 receipt")
	}
	if err := solver.ValidateExecutionBoundReceipt(m4, dossier.Problem); err != nil {
		return fmt.Errorf("validate pinned M4 execution receipt: %w", err)
	}
	if err := os.MkdirAll(filepath.Join(v3ProbeRoot, "receipts"), 0o700); err != nil {
		return err
	}

	probes := []struct{ id, expression, description string }{
		{"first-member", "(1 : Nat) ∈ [1, 2] ↔ 1 = 1 ∨ 1 = 2", "left disjunct; first list member"},
		{"second-member", "(2 : Nat) ∈ [1, 2] ↔ 2 = 1 ∨ 2 = 2", "right disjunct; second list member"},
		{"absent-member", "(3 : Nat) ∈ [1, 2] ↔ 3 = 1 ∨ 3 = 2", "non-member; neither disjunct"},
		{"duplicate-members", "(1 : Nat) ∈ [1, 1] ↔ 1 = 1 ∨ 1 = 1", "duplicate list entries"},
		{"singleton-list", "(1 : Nat) ∈ [1] ↔ 1 = 1", "singleton list boundary (length one)"},
		{"empty-list", "(1 : Nat) ∈ ([] : List Nat) ↔ False", "empty list"},
		{"empty-type", "∀ a b c : Fin 0, a ∈ [b, c] ↔ a = b ∨ a = c", "empty carrier type"},
	}
	caseTerms := make([]string, len(probes))
	for i, probe := range probes {
		caseTerms[i] = fmt.Sprintf("(selector = %d ∧ (%s))", i, probe.expression)
	}
	claimBody := "False"
	for _, term := range caseTerms {
		claimBody = "(" + claimBody + " ∨ " + term + ")"
	}
	probeStatement := "∀ (selector : Nat), (" + claimBody + ")"
	problem := domain.MathProblem{
		ID:            "bootstrap-v3-local-boundary-probes",
		Title:         "Finite local probes for List.mem_pair statement review",
		Statement:     "Finite local instances derived from the Bootstrap List.mem_pair statement; not a proof of the universal statement.",
		LeanStatement: probeStatement,
	}
	cases := make([][]string, len(probes))
	for i := range probes {
		cases[i] = []string{fmt.Sprint(i)}
	}
	request := solver.LeanRandomizedCheckRequest{
		Problem: problem, Seed: "4d43563230323631",
		Binders:   []solver.LeanSampleBinder{{Name: "selector", LeanType: "Nat"}},
		ClaimBody: claimBody, HypothesesBody: "True", Cases: cases,
	}
	verifier := solver.LeanVerifier{
		DockerExecutable:     m4.LeanVersionCheck.Execution.DockerExecutable,
		SandboxImage:         m4.ProjectSnapshot.ImageDigest,
		SnapshotManifestPath: m4.SnapshotManifestPath,
		ReceiptRoot:          filepath.Join(v3ProbeRoot, "receipts"),
		ExpectedToolchain:    m4.Toolchain,
		Imports:              append([]string(nil), m4.Imports...),
		Timeout:              2 * time.Minute,
	}
	probeReceipt, runErr := verifier.CheckRandomizedCases(context.Background(), request)
	if runErr != nil {
		return fmt.Errorf("pinned local V3 probe execution: %w", runErr)
	}
	if probeReceipt.TestsRun != len(probes) || probeReceipt.Status != "SAMPLES_PASS" {
		return fmt.Errorf("local probe run incomplete: status=%s tests=%d", probeReceipt.Status, probeReceipt.TestsRun)
	}
	for i, result := range probeReceipt.Cases {
		if result.Index != i || result.ClaimHolds == nil || !*result.ClaimHolds {
			return fmt.Errorf("local probe %q failed or lacks a result", probes[i].id)
		}
	}
	receiptPath := filepath.Join(verifier.ReceiptRoot, probeReceipt.EvidenceID+".randomized.json")
	receiptBytes, err := os.ReadFile(receiptPath)
	if err != nil {
		return err
	}
	receiptHash := sha256.Sum256(receiptBytes)
	manifestBytes, err := os.ReadFile(m4.SnapshotManifestPath)
	if err != nil {
		return err
	}
	manifestHash := sha256.Sum256(manifestBytes)
	m0Bytes, err := os.ReadFile(v3BootstrapM0)
	if err != nil {
		return err
	}
	m0Hash := sha256.Sum256(m0Bytes)
	dossierHash := sha256.Sum256(dossierBytes)
	m4Hash := sha256.Sum256(m4Bytes)
	_, m0Content, err := loadM0ContentDigest(m0Bytes)
	if err != nil {
		return err
	}
	report := v3ProbeReport{
		SchemaVersion: "mathcase-bootstrap-v3-local-probe-report-v1", CreatedAtUTC: time.Now().UTC(),
		Classification: "LOCAL", ClaimBoundary: "Seven finite decidable specializations only; this does not prove the universal theorem, pass V3, authenticate a reviewer, or replace independent semantic review.",
		DossierPath: v3BootstrapDossier, DossierSHA256: hex.EncodeToString(dossierHash[:]),
		M4ReceiptPath: v3BootstrapM4, M4ReceiptSHA256: hex.EncodeToString(m4Hash[:]), ProblemID: dossier.Problem.ID,
		ProblemStatementSHA256: statementSHA, M0SnapshotPath: v3BootstrapM0, M0SnapshotFileSHA256: hex.EncodeToString(m0Hash[:]),
		M0SnapshotContentSHA256: m0Content, FormalStatement: dossier.Problem.LeanStatement, SourceStatement: dossier.Problem.Statement,
		SnapshotManifestPath: m4.SnapshotManifestPath, SnapshotManifestSHA256: hex.EncodeToString(manifestHash[:]),
		SnapshotID: m4.SnapshotID, Image: m4.ProjectSnapshot.ImageDigest, Imports: append([]string(nil), m4.Imports...),
		ExpectedSourceCases: make([]string, len(probes)), ProbeRun: v3ProbeRun{
			EvidenceID: probeReceipt.EvidenceID, ReceiptPath: filepath.ToSlash(receiptPath), ReceiptSHA256: hex.EncodeToString(receiptHash[:]),
			Status: probeReceipt.Status, TestsRun: probeReceipt.TestsRun, Cases: probeReceipt.Cases,
			GeneratedSourceSHA256: probeReceipt.GeneratedSourceSHA256, ProjectSnapshotSHA256: probeReceipt.ProjectSnapshotSHA256,
			SnapshotID: probeReceipt.SnapshotID, ExecutionImage: probeReceipt.ExecutionImage, ElapsedMilliseconds: probeReceipt.ElapsedMilliseconds,
		}, OverallOutcome: "ALL_LOCAL_PROBES_TRUE", ReviewerDisposition: "PENDING_INDEPENDENT_REVIEW",
	}
	for i, probe := range probes {
		report.ExpectedSourceCases[i] = probe.id + ": " + probe.description + " (expected true; local source-derived expectation, not independent review)"
	}
	encoded, err := json.MarshalIndent(report, "", "  ")
	if err != nil {
		return err
	}
	encoded = append(encoded, '\n')
	path := filepath.Join(v3ProbeRoot, "v3-local-probe-report-r1.json")
	if err := writeExclusive(path, encoded); err != nil {
		return err
	}
	fmt.Printf("report=%s\nreceipt=%s\nstatus=%s\nprobes=%d\n", path, receiptPath, probeReceipt.Status, probeReceipt.TestsRun)
	return nil
}

func loadM0ContentDigest(data []byte) (string, string, error) {
	var snapshot struct {
		ContentSHA256 string `json:"content_sha256"`
	}
	if err := json.Unmarshal(data, &snapshot); err != nil {
		return "", "", err
	}
	if len(snapshot.ContentSHA256) != 64 {
		return "", "", errors.New("M0 snapshot content digest is missing")
	}
	return "", snapshot.ContentSHA256, nil
}

func writeExclusive(path string, data []byte) error {
	f, err := os.OpenFile(path, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o600)
	if err != nil {
		return err
	}
	if _, err := f.Write(data); err != nil {
		_ = f.Close()
		return err
	}
	if err := f.Sync(); err != nil {
		_ = f.Close()
		return err
	}
	return f.Close()
}
