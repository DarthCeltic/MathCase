package main

import (
	"encoding/json"
	"os"
	"path/filepath"
	"testing"

	"github.com/DarthCeltic/MathCase/internal/domain"
	"github.com/DarthCeltic/MathCase/internal/solver"
)

// savedRunEnv names a saved solve-local run folder (problem.json, stdout.json,
// receipts/). The check is skipped without it; nothing from the folder is kept.
const savedRunEnv = "MATHCASE_SAVED_RUN_DIR"

// TestGate2Acceptance1SavedReceiptReopensAndValidates reopens the saved run's
// Lean receipt with the product's own execution-bound validator. It does not run
// Lean or search: it re-validates recorded bytes.
func TestGate2Acceptance1SavedReceiptReopensAndValidates(t *testing.T) {
	folder := os.Getenv(savedRunEnv)
	if folder == "" {
		t.Skipf("%s names a saved solve-local run; skipped without it", savedRunEnv)
	}
	var problem domain.MathProblem
	problemBytes, err := os.ReadFile(filepath.Join(folder, "problem.json"))
	if err != nil {
		t.Fatal(err)
	}
	if err := json.Unmarshal(problemBytes, &problem); err != nil {
		t.Fatal(err)
	}
	var output struct {
		RunID    string `json:"run_id"`
		Attempts []struct {
			EvidenceIDs []string `json:"evidence_ids"`
		} `json:"attempts"`
	}
	outputBytes, err := os.ReadFile(filepath.Join(folder, "stdout.json"))
	if err != nil {
		t.Fatal(err)
	}
	if err := json.Unmarshal(outputBytes, &output); err != nil || len(output.Attempts) != 1 || len(output.Attempts[0].EvidenceIDs) != 1 {
		t.Fatalf("saved solver output is not the expected single attempt: %v", err)
	}
	evidenceID := output.Attempts[0].EvidenceIDs[0]
	receiptBytes, err := os.ReadFile(filepath.Join(folder, "receipts", evidenceID+".json"))
	if err != nil {
		t.Fatal(err)
	}
	var receipt solver.LeanVerificationReceipt
	if err := decodeStrictJSON(receiptBytes, &receipt, "saved Lean receipt"); err != nil {
		t.Fatal(err)
	}
	if err := solver.ValidateExecutionBoundReceipt(receipt, problem); err != nil {
		t.Fatalf("the saved receipt no longer validates against its problem: %v", err)
	}
	if receipt.EvidenceID != evidenceID || receipt.ProblemID != problem.ID {
		t.Fatalf("receipt identities differ from the saved run: %q %q", receipt.EvidenceID, receipt.ProblemID)
	}
	t.Logf("step 1: the saved receipt for run %s reopens and validates (status %s, kernel %v, axioms %v); no Lean or search ran here", output.RunID, receipt.Status, receipt.KernelPassed, receipt.AxiomsPassed)
}
