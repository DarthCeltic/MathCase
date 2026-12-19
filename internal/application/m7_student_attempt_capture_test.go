package application

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"testing"
	"testing/fstest"
	"time"

	"github.com/DarthCeltic/MathCase/internal/budget"
	"github.com/DarthCeltic/MathCase/internal/domain"
	"github.com/DarthCeltic/MathCase/internal/expositor"
	"github.com/DarthCeltic/MathCase/internal/provider"
)

// This loopback fixture validates local capture plumbing only. It is not a
// learner run, M7 evidence, or an evaluation result.
func TestM7StudentCapturePersistsExactLocalLoopbackArtifacts(t *testing.T) {
	var capturedRequest []byte
	responseBytes := []byte(`{"id":"provider-call-capture-test","model":"test-model","choices":[{"message":{"role":"assistant","content":"{\"status\":\"COMPLETE\",\"proofs\":[]}"},"finish_reason":"stop"}],"usage":{"prompt_tokens":10,"completion_tokens":5,"total_tokens":15}}`)
	server := httptest.NewServer(http.HandlerFunc(func(writer http.ResponseWriter, request *http.Request) {
		defer request.Body.Close()
		capturedRequest, _ = io.ReadAll(request.Body)
		writer.Header().Set("Content-Type", "application/json")
		_, _ = writer.Write(responseBytes)
	}))
	defer server.Close()
	taskSet, evidenceFS := m7CaptureFixture(t, server.URL+"/chat/completions")
	client, err := provider.NewChatCompletionsClient(provider.ChatCompletionsClientConfig{APIKey: "test-key", BaseURL: server.URL, Timeout: 3 * time.Second})
	if err != nil {
		t.Fatal(err)
	}
	journalPath := filepath.Join(t.TempDir(), "student-costs.jsonl")
	session, err := OpenM7StudentProviderSession(M7StudentProviderSessionConfig{
		Client: client, CostJournalPath: journalPath, RunID: "m7-capture-local-run",
		TaskSetPath: "frozen/task-set.json", EvidenceFS: evidenceFS,
		ProviderID: "test-provider", AccountProfile: "local-test", Endpoint: server.URL + "/chat/completions",
		ModelID: "test-model", ModelVersion: "local-fixture-v1",
		BudgetLimits:      budget.Limits{MaxRunMicros: 20_000, MaxSessionMicros: 20_000, MaxCandidateMicros: 20_000},
		MaxCallCostMicros: 1_000, Price: budget.Price{Known: true, InputPerMillionMicros: 1_000_000, OutputPerMillionMicros: 1_000_000},
		Now: func() time.Time { return time.Date(2026, 10, 30, 12, 0, 0, 0, time.UTC) },
	})
	if err != nil {
		t.Fatal(err)
	}
	defer session.Close()
	contextValue := domain.M7OutputContext{
		ProblemID: "source-identity", Tier: domain.TierBachelor,
		ProofSHA256: captureSHA([]byte("proof")), ExpositionSHA256: captureSHA([]byte("exposition")),
		CanonSnapshotSHA256: captureSHA([]byte("canon")), PolicySHA256: captureSHA([]byte("policy")),
		WordLimit: 800, WordLimitsSHA256: captureSHA([]byte("limits")),
	}
	input, err := expositor.BuildM7StudentRunInputV1(contextValue, "target-trial", "target-task", domain.M7ArmBaseline, taskSet, "")
	if err != nil {
		t.Fatal(err)
	}
	call, err := session.Call(context.Background(), "target-trial", "target-task", domain.M7ArmBaseline, input)
	if err != nil {
		t.Fatalf("loopback provider session: %v", err)
	}
	relabeledCall := call
	relabeledCall.Arm = domain.M7ArmExposition
	if _, err := CaptureM7StudentAttemptV1(context.Background(), evidenceFS, "frozen/task-set.json", taskSet,
		contextValue, "target-trial", "target-task", domain.M7ArmBaseline, 1, relabeledCall, nil, expositor.LeanM7StudentProofChecker{}); err == nil {
		t.Fatal("capture accepted provider call metadata relabeled to another arm")
	}
	if err := session.Close(); err != nil {
		t.Fatal(err)
	}
	capture, err := CaptureM7StudentAttemptV1(context.Background(), evidenceFS, "frozen/task-set.json", taskSet,
		contextValue, "target-trial", "target-task", domain.M7ArmBaseline, 1, call, nil, expositor.LeanM7StudentProofChecker{})
	if err != nil {
		t.Fatalf("CaptureM7StudentAttemptV1() error = %v", err)
	}
	if capture.Attempt.GradingReceipt.Attempts[0].Score != 0 || capture.RunReceipt.ProviderCallID != "provider-call-capture-test" ||
		string(call.InputBytes) != string(capturedRequest) || string(capture.Files[capture.RunReceipt.ProviderResponsePath]) != string(responseBytes) {
		t.Fatal("local capture did not preserve the exact request/envelope or zero-score output")
	}
	root := t.TempDir()
	if err := PersistM7StudentAttemptCapture(root, capture); err != nil {
		t.Fatalf("PersistM7StudentAttemptCapture() error = %v", err)
	}
	for _, path := range capture.FileOrder {
		got, err := os.ReadFile(filepath.Join(root, filepath.FromSlash(path)))
		if err != nil {
			t.Fatal(err)
		}
		if string(got) != string(capture.Files[path]) {
			t.Fatalf("persisted bytes for %q changed", path)
		}
	}
	if err := PersistM7StudentAttemptCapture(root, capture); err == nil {
		t.Fatal("append-only evidence writer overwrote an existing call")
	}
}

func TestM7StudentAssemblerReopensCompleteLocalFixture(t *testing.T) {
	// All provider traffic is loopback fixture traffic. This exercises assembly
	// plumbing only; it is not learner evidence or an M7 evaluation.
	callNumber := 0
	server := httptest.NewServer(http.HandlerFunc(func(writer http.ResponseWriter, request *http.Request) {
		defer request.Body.Close()
		callNumber++
		writer.Header().Set("Content-Type", "application/json")
		_, _ = fmt.Fprintf(writer, `{"id":"fixture-call-%d","model":"test-model","choices":[{"message":{"role":"assistant","content":"{\"status\":\"COMPLETE\",\"proofs\":[]}"},"finish_reason":"stop"}],"usage":{"prompt_tokens":10,"completion_tokens":5,"total_tokens":15}}`, callNumber)
	}))
	defer server.Close()
	taskSet, baseFS := m7CaptureFixture(t, server.URL+"/chat/completions")
	files := fstest.MapFS{}
	for name, file := range baseFS {
		files[name] = &fstest.MapFile{Data: append([]byte(nil), file.Data...)}
	}
	client, err := provider.NewChatCompletionsClient(provider.ChatCompletionsClientConfig{APIKey: "test-key", BaseURL: server.URL, Timeout: 3 * time.Second})
	if err != nil {
		t.Fatal(err)
	}
	contextValue := domain.M7OutputContext{
		ProblemID: "source-identity", Tier: domain.TierBachelor,
		ProofSHA256: captureSHA([]byte("proof")), ExpositionSHA256: captureSHA([]byte("exposition")),
		CanonSnapshotSHA256: captureSHA([]byte("canon")), PolicySHA256: captureSHA([]byte("policy")),
		WordLimit: 800, WordLimitsSHA256: captureSHA([]byte("limits")),
	}
	session, err := OpenM7StudentProviderSession(M7StudentProviderSessionConfig{
		Client: client, CostJournalPath: filepath.Join(t.TempDir(), "assembly-costs.jsonl"), RunID: "m7-assembly-local-run",
		TaskSetPath: "frozen/task-set.json", EvidenceFS: files,
		ProviderID: "test-provider", AccountProfile: "local-test", Endpoint: server.URL + "/chat/completions",
		ModelID: "test-model", ModelVersion: "local-fixture-v1",
		BudgetLimits:      budget.Limits{MaxRunMicros: 20_000, MaxSessionMicros: 20_000, MaxCandidateMicros: 20_000},
		MaxCallCostMicros: 1_000, Price: budget.Price{Known: true, InputPerMillionMicros: 1_000_000, OutputPerMillionMicros: 1_000_000},
	})
	if err != nil {
		t.Fatal(err)
	}
	defer session.Close()
	var captures []M7StudentAttemptCaptureV1
	for _, plan := range taskSet.TrialPlan {
		for _, arm := range []domain.M7StudentArm{domain.M7ArmBaseline, domain.M7ArmExposition} {
			sequence := plan.BaselineSequence
			exposition := ""
			if arm == domain.M7ArmExposition {
				sequence = plan.ExpositionSequence
				exposition = taskSet.ExpositionText
			}
			input, err := expositor.BuildM7StudentRunInputV1(contextValue, plan.TrialID, plan.TaskID, arm, taskSet, exposition)
			if err != nil {
				t.Fatal(err)
			}
			call, err := session.Call(context.Background(), plan.TrialID, plan.TaskID, arm, input)
			if err != nil {
				t.Fatal(err)
			}
			capture, err := CaptureM7StudentAttemptV1(context.Background(), files, "frozen/task-set.json", taskSet,
				contextValue, plan.TrialID, plan.TaskID, arm, sequence, call, nil, expositor.LeanM7StudentProofChecker{})
			if err != nil {
				t.Fatal(err)
			}
			captures = append(captures, capture)
		}
	}
	if err := session.Close(); err != nil {
		t.Fatal(err)
	}
	for _, capture := range captures {
		for name, data := range capture.Files {
			files[name] = &fstest.MapFile{Data: append([]byte(nil), data...)}
		}
	}
	loaded, err := LoadM7StudentAttemptCapturesV1(files, taskSet, contextValue)
	if err != nil {
		t.Fatalf("LoadM7StudentAttemptCapturesV1() error = %v", err)
	}
	if len(loaded) != len(captures) {
		t.Fatalf("reopened %d captures, want %d", len(loaded), len(captures))
	}
	tampered := fstest.MapFS{}
	for name, file := range files {
		tampered[name] = &fstest.MapFile{Data: append([]byte(nil), file.Data...)}
	}
	firstResponsePath := loaded[0].RunReceipt.ProviderResponsePath
	tampered[firstResponsePath] = &fstest.MapFile{Data: []byte(`{"tampered":true}`)}
	if _, err := LoadM7StudentAttemptCapturesV1(tampered, taskSet, contextValue); err == nil {
		t.Fatal("capture loader accepted a provider response changed after persistence")
	}

	makeRole := func(id string, role domain.M7RunRole) domain.M7ArtifactBinding {
		receiptPath, outputPath := "roles/"+id+"-receipt.json", "roles/"+id+"-output.json"
		receiptBytes, outputBytes := []byte(`{"fixture":"receipt"}`), []byte(`{"fixture":"output"}`)
		files[receiptPath] = &fstest.MapFile{Data: receiptBytes}
		files[outputPath] = &fstest.MapFile{Data: outputBytes}
		return domain.M7ArtifactBinding{ID: id, Role: role, RunReceiptPath: receiptPath, RunReceiptSHA256: captureSHA(receiptBytes),
			OutputPath: outputPath, OutputSHA256: captureSHA(outputBytes)}
	}
	roles := []domain.M7ArtifactBinding{
		makeRole("author", domain.M7RunAuthor), makeRole("roundtrip", domain.M7RunRoundTrip),
		makeRole("canon", domain.M7RunCanon), makeRole("leakage", domain.M7RunLeakage),
	}
	assembled, err := AssembleM7StudentEvidenceV2(files, "frozen/task-set.json", taskSet, contextValue,
		"m7/manifest.json", roles[0], roles[1], roles[2], roles[3], loaded)
	if err != nil {
		t.Fatalf("AssembleM7StudentEvidenceV2() error = %v", err)
	}
	if assembled.Manifest.SchemaVersion != domain.M7EvidenceManifestSchemaV2 || len(assembled.Manifest.StudentTrials) != 4 ||
		assembled.StudentEvidenceID == "" || string(assembled.Files["m7/manifest.json"]) != string(assembled.ManifestBytes) {
		t.Fatalf("assembled local fixture manifest is incomplete: %#v", assembled.Manifest)
	}
	assemblyRoot := t.TempDir()
	if err := PersistM7StudentEvidenceAssemblyV2(assemblyRoot, assembled); err != nil {
		t.Fatalf("PersistM7StudentEvidenceAssemblyV2() error = %v", err)
	}
	manifestOnDisk, err := os.ReadFile(filepath.Join(assemblyRoot, filepath.FromSlash(assembled.ManifestPath)))
	if err != nil || string(manifestOnDisk) != string(assembled.ManifestBytes) {
		t.Fatalf("persisted manifest bytes = %q, %v", manifestOnDisk, err)
	}
	if err := PersistM7StudentEvidenceAssemblyV2(assemblyRoot, assembled); err != nil {
		t.Fatalf("idempotent exact-byte assembly resume: %v", err)
	}
	tamperedAssembly := assembled
	tamperedAssembly.Files = make(map[string][]byte, len(assembled.Files))
	for name, data := range assembled.Files {
		tamperedAssembly.Files[name] = append([]byte(nil), data...)
	}
	tamperedAssembly.Files[roles[0].OutputPath] = []byte("changed role output")
	if err := PersistM7StudentEvidenceAssemblyV2(assemblyRoot, tamperedAssembly); err == nil {
		t.Fatal("assembly persistence replaced an existing role artifact with different bytes")
	}
	if _, err := AssembleM7StudentEvidenceV2(files, "frozen/task-set.json", taskSet, contextValue,
		"m7/incomplete.json", roles[0], roles[1], roles[2], roles[3], loaded[:3]); err == nil {
		t.Fatal("assembler accepted a missing matched trial arm")
	}
	wrongArmCaptures := append([]M7StudentAttemptCaptureV1(nil), loaded...)
	wrongArmCapture := wrongArmCaptures[0]
	wrongArmCapture.Files = make(map[string][]byte, len(loaded[0].Files))
	for name, data := range loaded[0].Files {
		wrongArmCapture.Files[name] = append([]byte(nil), data...)
	}
	wrongArm := domain.M7ArmExposition
	wrongExposition := taskSet.ExpositionText
	if wrongArmCapture.Attempt.Arm == domain.M7ArmExposition {
		wrongArm, wrongExposition = domain.M7ArmBaseline, ""
	}
	wrongInput, err := expositor.BuildM7StudentRunInputV1(contextValue, wrongArmCapture.Attempt.TrialID,
		wrongArmCapture.Attempt.TaskID, wrongArm, taskSet, wrongExposition)
	if err != nil {
		t.Fatal(err)
	}
	wrongInputBytes, err := expositor.EncodeM7StudentProviderRequest(wrongInput)
	if err != nil {
		t.Fatal(err)
	}
	wrongReceipt := wrongArmCapture.RunReceipt
	wrongReceipt.InputSHA256 = captureSHA(wrongInputBytes)
	wrongReceiptBytes, err := json.Marshal(wrongReceipt)
	if err != nil {
		t.Fatal(err)
	}
	wrongArmCapture.Files[wrongReceipt.InputPath] = wrongInputBytes
	wrongArmCapture.RunReceipt = wrongReceipt
	wrongArmCapture.Binding.RunReceiptSHA256 = captureSHA(wrongReceiptBytes)
	wrongArmCapture.Files[wrongArmCapture.Binding.RunReceiptPath] = wrongReceiptBytes
	wrongArmCaptures[0] = wrongArmCapture
	if _, err := AssembleM7StudentEvidenceV2(files, "frozen/task-set.json", taskSet, contextValue,
		"m7/wrong-arm.json", roles[0], roles[1], roles[2], roles[3], wrongArmCaptures); err == nil {
		t.Fatal("assembler accepted a self-consistent provider request for the wrong treatment arm")
	}
}

func m7CaptureFixture(t *testing.T, endpoint string) (domain.M7StudentTaskSetV1, fstest.MapFS) {
	t.Helper()
	statement := "Every natural number equals itself."
	leanStatement := "∀ n : Nat, n = n"
	statementSHA, err := domain.ProblemStatementDigest("source-identity", statement, leanStatement)
	if err != nil {
		t.Fatal(err)
	}
	source := []byte("theorem identity : ∀ n : Nat, n = n := by intro n; rfl\n")
	proof := "by intro n; rfl"
	keys, err := json.Marshal(domain.M7StudentAnswerKeySetV1{
		SchemaVersion: "mathcase-m7-student-answer-keys-v1",
		Keys: []domain.M7StudentAnswerKeyV1{
			{TaskID: "target-task", ItemID: "proof", Proof: proof},
			{TaskID: "transfer-task", ItemID: "proof", Proof: proof},
		},
	})
	if err != nil {
		t.Fatal(err)
	}
	checks := domain.M7StudentAnswerKeyCheckSetV1{
		SchemaVersion: "mathcase-m7-calibration-answer-key-check-v1",
		Status:        "ALL_FROZEN_KEYS_PASSED_QUALIFIED_WARM_LEAN",
	}
	checks.Checks = []domain.M7StudentAnswerKeyCheckV1{}
	files := fstest.MapFS{"source/identity.lean": &fstest.MapFile{Data: source}, "frozen/answer-keys.json": &fstest.MapFile{Data: keys}}
	for _, taskID := range []string{"target-task", "transfer-task"} {
		evidenceID := "key-" + taskID
		receipt, err := json.Marshal(map[string]any{
			"evidence_id": evidenceID, "problem_id": "source-identity", "input_proof": proof,
			"kernel_passed": true, "axioms_passed": true,
		})
		if err != nil {
			t.Fatal(err)
		}
		path := "checks/" + taskID + ".json"
		files[path] = &fstest.MapFile{Data: receipt}
		checks.Checks = append(checks.Checks, domain.M7StudentAnswerKeyCheckV1{
			TaskID: taskID, ItemID: "proof", EvidenceID: evidenceID, ReceiptPath: path,
			ReceiptSHA256: captureSHA(receipt), KernelPassed: true, AxiomsPassed: true,
		})
	}
	checkBytes, err := json.Marshal(checks)
	if err != nil {
		t.Fatal(err)
	}
	files["frozen/answer-key-checks.json"] = &fstest.MapFile{Data: checkBytes}
	item := func(prompt string) domain.M7StudentTaskItemV1 {
		return domain.M7StudentTaskItemV1{
			ID: "proof", Prompt: prompt, ProblemID: "source-identity", Statement: statement, LeanStatement: leanStatement,
			SourcePath: "source/identity.lean", SourceSHA256: captureSHA(source), SourceDecl: "theorem identity",
			StatementSHA256: statementSHA, Points: 1,
		}
	}
	taskSet := domain.M7StudentTaskSetV1{
		SchemaVersion: domain.M7StudentTaskSetSchemaV1,
		Source: domain.M7StudentSourceV1{ProblemID: "source-identity", Statement: statement, LeanStatement: leanStatement,
			SourcePath: "source/identity.lean", SourceSHA256: captureSHA(source), Declaration: "theorem identity", StatementSHA256: statementSHA},
		AnswerKeyPath: "frozen/answer-keys.json", AnswerKeySHA256: captureSHA(keys),
		AnswerKeyCheckPath: "frozen/answer-key-checks.json", AnswerKeyCheckSHA256: captureSHA(checkBytes),
		ProviderID: "test-provider", Endpoint: endpoint, ModelID: "test-model", ModelVersion: "local-fixture-v1",
		ExpositionText: "Frozen test explanation.", ExpositionSHA256: captureSHA([]byte("Frozen test explanation.")),
		SystemPrompt: "Return the required response envelope.", MaxTokens: 32, Temperature: 0, RandomizationSeed: "seed-local",
		TrialPlan: []domain.M7StudentTrialPlanV1{
			{TrialID: "target-trial", TaskID: "target-task", BaselineSequence: 1, ExpositionSequence: 2},
			{TrialID: "transfer-trial", TaskID: "transfer-task", BaselineSequence: 3, ExpositionSequence: 4},
		},
		Tasks: []domain.M7StudentTaskV1{
			{ID: "target-task", TaskClass: domain.M7StudentTarget, SourceDeclaration: "theorem identity", Prompt: "Target prompt", Items: []domain.M7StudentTaskItemV1{item("Prove identity.")}},
			{ID: "transfer-task", TaskClass: domain.M7StudentTransfer, SourceDeclaration: "theorem identity", Prompt: "Transfer prompt", Items: []domain.M7StudentTaskItemV1{item("Prove the transfer.")}},
		},
	}
	taskBytes, err := json.MarshalIndent(taskSet, "", "  ")
	if err != nil {
		t.Fatal(err)
	}
	files["frozen/task-set.json"] = &fstest.MapFile{Data: taskBytes}
	return taskSet, files
}

func captureSHA(data []byte) string {
	digest := sha256.Sum256(data)
	return hex.EncodeToString(digest[:])
}
