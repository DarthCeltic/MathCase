package main

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"flag"
	"fmt"
	"os"
	"path/filepath"
	"time"

	"github.com/DarthCeltic/MathCase/internal/domain"
	"github.com/DarthCeltic/MathCase/internal/solver"
)

type keySet struct {
	Keys []struct {
		TaskID string `json:"task_id"`
		ItemID string `json:"item_id"`
		Proof  string `json:"proof"`
	} `json:"keys"`
}
type taskSet struct {
	Tasks []struct {
		ID    string `json:"id"`
		Items []struct {
			ID            string `json:"id"`
			ProblemID     string `json:"problem_id"`
			Statement     string `json:"statement"`
			LeanStatement string `json:"lean_statement"`
		} `json:"items"`
	} `json:"tasks"`
}
type result struct {
	TaskID        string `json:"task_id"`
	ItemID        string `json:"item_id"`
	EvidenceID    string `json:"evidence_id"`
	ReceiptPath   string `json:"receipt_path"`
	ReceiptSHA256 string `json:"receipt_sha256"`
	KernelPassed  bool   `json:"kernel_passed"`
	AxiomsPassed  bool   `json:"axioms_passed"`
}

func main() {
	// This command checks only frozen answer keys locally. It never invokes a
	// learner model, and its output is not learner-study evidence.
	root := flag.String("root", "", "directory holding answer-keys.json and task-set.json (required)")
	docker := flag.String("docker-executable", "docker", "local Docker executable")
	image := flag.String("sandbox-image", "", "immutable sha256 Lean sandbox image ID (required)")
	snapshotManifest := flag.String("lean-snapshot-manifest", "", "qualified Lean snapshot manifest (required)")
	importPreparation := flag.String("import-preparation-receipt", "", "import preparation receipt for the snapshot (required)")
	flag.Parse()
	if *root == "" || *image == "" || *snapshotManifest == "" || *importPreparation == "" {
		fmt.Fprintln(os.Stderr, "m7keycheck requires -root, -sandbox-image, -lean-snapshot-manifest and -import-preparation-receipt")
		os.Exit(2)
	}
	var ks keySet
	raw, e := os.ReadFile(filepath.Join(*root, "answer-keys.json"))
	must(e)
	must(json.Unmarshal(raw, &ks))
	var ts taskSet
	raw, e = os.ReadFile(filepath.Join(*root, "task-set.json"))
	must(e)
	must(json.Unmarshal(raw, &ts))
	receipts := filepath.Join(*root, "lean-receipts")
	workspace := filepath.Join(*root, "workspaces")
	must(os.MkdirAll(receipts, 0700))
	must(os.MkdirAll(workspace, 0700))
	v := solver.LeanVerifier{DockerExecutable: *docker, SandboxImage: *image, SnapshotManifestPath: *snapshotManifest, ImportPreparationReceiptPath: *importPreparation, ProjectRoot: "", WorkspaceRoot: abs(workspace), ReceiptRoot: abs(receipts), ExpectedToolchain: "leanprover/lean4:v4.33.1", Imports: []string{"Mathlib.Data.Nat.Prime.Basic"}, AllowedAxioms: []string{"propext", "Classical.choice", "Quot.sound"}, Timeout: 30 * time.Second}
	var checks []result
	for _, task := range ts.Tasks {
		for _, item := range task.Items {
			proof := ""
			for _, k := range ks.Keys {
				if k.TaskID == task.ID && k.ItemID == item.ID {
					proof = k.Proof
				}
			}
			if proof == "" {
				panic("missing key")
			}
			ctx, cancel := context.WithTimeout(context.Background(), 45*time.Second)
			p := domain.MathProblem{ID: item.ProblemID, Statement: item.Statement, LeanStatement: item.LeanStatement}
			x, err := v.Verify(ctx, p, proof)
			cancel()
			if err != nil || !x.KernelPassed || !x.AxiomsPassed {
				fmt.Printf("FAIL %s: %v; kernel=%t axioms=%t\n", task.ID, err, x.KernelPassed, x.AxiomsPassed)
				os.Exit(1)
			}
			b, err := os.ReadFile(filepath.Join(receipts, x.EvidenceID+".json"))
			must(err)
			h := sha256.Sum256(b)
			checks = append(checks, result{task.ID, item.ID, x.EvidenceID, filepath.ToSlash(filepath.Join("lean-receipts", x.EvidenceID+".json")), hex.EncodeToString(h[:]), x.KernelPassed, x.AxiomsPassed})
			fmt.Printf("PASS %s evidence=%s sha256=%s\n", task.ID, x.EvidenceID, hex.EncodeToString(h[:]))
		}
	}
	out, _ := json.MarshalIndent(struct {
		SchemaVersion string   `json:"schema_version"`
		Status        string   `json:"status"`
		Checks        []result `json:"checks"`
	}{"mathcase-m7-calibration-answer-key-check-v1", "ALL_FROZEN_KEYS_PASSED_QUALIFIED_WARM_LEAN", checks}, "", "  ")
	output, err := os.OpenFile(filepath.Join(*root, "answer-key-checks.json"), os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
	must(err)
	_, writeErr := output.Write(append(out, '\n'))
	syncErr := output.Sync()
	closeErr := output.Close()
	must(writeErr)
	must(syncErr)
	must(closeErr)
	fmt.Printf("WARM_KEY_CHECKS_PASS=%d\n", len(checks))
}
func must(e error) {
	if e != nil {
		panic(e)
	}
}
func abs(p string) string { x, e := filepath.Abs(p); must(e); return x }
