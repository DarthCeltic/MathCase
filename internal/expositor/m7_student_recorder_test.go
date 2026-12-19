package expositor

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"testing"
	"testing/fstest"

	"github.com/DarthCeltic/MathCase/internal/domain"
)

func TestM7StudentRunInputBindsExactTaskAndTreatmentPayload(t *testing.T) {
	statement := "Every natural n satisfies n = n."
	leanStatement := "∀ n : Nat, n = n"
	statementSHA, err := domain.ProblemStatementDigest("test-source", statement, leanStatement)
	if err != nil {
		t.Fatal(err)
	}
	source := []byte("theorem identity : ∀ n : Nat, n = n := by intro n; rfl\n")
	sourceSHA := m7TestSHA(source)
	keyBytes := []byte(`{"schema_version":"mathcase-m7-student-answer-keys-v1","keys":[{"task_id":"target-1","item_id":"step-1","proof":"by intro n; rfl"},{"task_id":"transfer-1","item_id":"step-1","proof":"by intro n; rfl"}]}`)
	targetReceipt := []byte(`{"evidence_id":"key-target","problem_id":"test-source","input_proof":"by intro n; rfl","kernel_passed":true,"axioms_passed":true}`)
	transferReceipt := []byte(`{"evidence_id":"key-transfer","problem_id":"test-source","input_proof":"by intro n; rfl","kernel_passed":true,"axioms_passed":true}`)
	keyCheckBytes, err := json.Marshal(domain.M7StudentAnswerKeyCheckSetV1{
		SchemaVersion: "mathcase-m7-calibration-answer-key-check-v1",
		Status:        "ALL_FROZEN_KEYS_PASSED_QUALIFIED_WARM_LEAN",
		Checks: []domain.M7StudentAnswerKeyCheckV1{
			{TaskID: "target-1", ItemID: "step-1", EvidenceID: "key-target", ReceiptPath: "checks/target.json", ReceiptSHA256: m7TestSHA(targetReceipt), KernelPassed: true, AxiomsPassed: true},
			{TaskID: "transfer-1", ItemID: "step-1", EvidenceID: "key-transfer", ReceiptPath: "checks/transfer.json", ReceiptSHA256: m7TestSHA(transferReceipt), KernelPassed: true, AxiomsPassed: true},
		},
	})
	if err != nil {
		t.Fatal(err)
	}
	set := domain.M7StudentTaskSetV1{
		SchemaVersion: domain.M7StudentTaskSetSchemaV1,
		Source: domain.M7StudentSourceV1{
			ProblemID: "test-source", Statement: statement, LeanStatement: leanStatement,
			SourcePath: "source/identity.lean", SourceSHA256: sourceSHA,
			Declaration: "theorem identity", StatementSHA256: statementSHA,
		},
		AnswerKeyPath: "frozen/answer-keys.json", AnswerKeySHA256: m7TestSHA(keyBytes),
		AnswerKeyCheckPath: "frozen/answer-key-checks.json", AnswerKeyCheckSHA256: m7TestSHA(keyCheckBytes),
		ProviderID: "test-provider", Endpoint: "https://provider.example/v1/chat/completions",
		ModelID: "fixed-model", ModelVersion: "2026-10-30-test", SystemPrompt: "Return the required JSON envelope.", MaxTokens: 512, Temperature: 0,
		RandomizationSeed: "seed-42",
		TrialPlan: []domain.M7StudentTrialPlanV1{
			{TrialID: "trial-1", TaskID: "target-1", BaselineSequence: 1, ExpositionSequence: 2},
			{TrialID: "trial-2", TaskID: "transfer-1", BaselineSequence: 3, ExpositionSequence: 4},
		},
		Tasks: []domain.M7StudentTaskV1{{
			ID: "target-1", TaskClass: domain.M7StudentTarget, SourceDeclaration: "theorem identity",
			Prompt: "Prove the following proposition.", Items: []domain.M7StudentTaskItemV1{{
				ID: "step-1", Prompt: "Give a Lean proof.", ProblemID: "test-source", Statement: statement,
				LeanStatement: leanStatement, SourcePath: "source/identity.lean", SourceSHA256: sourceSHA,
				SourceDecl: "theorem identity", StatementSHA256: statementSHA, Points: 1,
			}},
		}, {
			ID: "transfer-1", TaskClass: domain.M7StudentTransfer, SourceDeclaration: "theorem identity",
			Prompt: "Prove the same pattern for a held-out variant.", Items: []domain.M7StudentTaskItemV1{{
				ID: "step-1", Prompt: "Give a Lean proof.", ProblemID: "test-source", Statement: statement,
				LeanStatement: leanStatement, SourcePath: "source/identity.lean", SourceSHA256: sourceSHA,
				SourceDecl: "theorem identity", StatementSHA256: statementSHA, Points: 1,
			}},
		}},
	}
	context := domain.M7OutputContext{
		ProblemID: "prime-source", Tier: domain.TierBachelor,
		ProofSHA256: m7TestSHA([]byte("proof")), ExpositionSHA256: m7TestSHA([]byte("exposition")),
		CanonSnapshotSHA256: m7TestSHA([]byte("canon")), PolicySHA256: m7TestSHA([]byte("policy")),
		WordLimit: 800, WordLimitsSHA256: m7TestSHA([]byte("limits")),
	}
	set.ExpositionText = "Frozen explanation text."
	set.ExpositionSHA256 = m7TestSHA([]byte(set.ExpositionText))
	base, err := BuildM7StudentRunInputV1(context, "trial-1", "target-1", domain.M7ArmBaseline, set, "")
	if err != nil {
		t.Fatal(err)
	}
	expo, err := BuildM7StudentRunInputV1(context, "trial-1", "target-1", domain.M7ArmExposition, set, "Frozen explanation text.")
	if err != nil {
		t.Fatal(err)
	}
	if base.Model != expo.Model || base.MaxTokens != expo.MaxTokens || base.Temperature != expo.Temperature ||
		base.Messages[0] != expo.Messages[0] || base.Messages[1].Content == expo.Messages[1].Content {
		t.Fatal("matched arms must use the same model/config and differ only by the frozen exposition in the user message")
	}
	baseBytes, err := EncodeM7StudentProviderRequest(base)
	if err != nil {
		t.Fatal(err)
	}
	expoBytes, err := EncodeM7StudentProviderRequest(expo)
	if err != nil {
		t.Fatal(err)
	}
	if err := validateM7StudentRunInput(baseBytes, context, "trial-1", "target-1", domain.M7ArmBaseline, set, ""); err != nil {
		t.Fatalf("valid baseline wire body rejected: %v", err)
	}
	if err := validateM7StudentRunInput(expoBytes, context, "trial-1", "target-1", domain.M7ArmExposition, set, "Frozen explanation text."); err != nil {
		t.Fatalf("valid treatment wire body rejected: %v", err)
	}
	if err := validateM7StudentRunInput(baseBytes, context, "trial-1", "target-1", domain.M7ArmExposition, set, "Frozen explanation text."); err == nil {
		t.Fatal("baseline payload was relabeled as treatment")
	}
	if err := validateM7StudentRunInput(expoBytes, context, "trial-1", "target-1", domain.M7ArmExposition, set, "different explanation"); err == nil {
		t.Fatal("treatment payload with a changed exposition was accepted")
	}
	files := fstest.MapFS{
		"source/identity.lean":          &fstest.MapFile{Data: source},
		"frozen/answer-keys.json":       &fstest.MapFile{Data: keyBytes},
		"frozen/answer-key-checks.json": &fstest.MapFile{Data: keyCheckBytes},
		"checks/target.json":            &fstest.MapFile{Data: targetReceipt},
		"checks/transfer.json":          &fstest.MapFile{Data: transferReceipt},
	}
	if err := ValidateM7StudentTaskSetSources(files, set); err != nil {
		t.Fatalf("exact statement/source pins rejected: %v", err)
	}
	files["source/identity.lean"] = &fstest.MapFile{Data: []byte("theorem identity : True := by trivial\n")}
	if err := ValidateM7StudentTaskSetSources(files, set); err == nil {
		t.Fatal("task/source substitution was accepted")
	}
	badReceipt := []byte(`{"evidence_id":"key-target","problem_id":"test-source","input_proof":"by trivial","kernel_passed":true,"axioms_passed":true}`)
	badChecks := domain.M7StudentAnswerKeyCheckSetV1{
		SchemaVersion: "mathcase-m7-calibration-answer-key-check-v1",
		Status:        "ALL_FROZEN_KEYS_PASSED_QUALIFIED_WARM_LEAN",
		Checks: []domain.M7StudentAnswerKeyCheckV1{
			{TaskID: "target-1", ItemID: "step-1", EvidenceID: "key-target", ReceiptPath: "checks/target.json", ReceiptSHA256: m7TestSHA(badReceipt), KernelPassed: true, AxiomsPassed: true},
			{TaskID: "transfer-1", ItemID: "step-1", EvidenceID: "key-transfer", ReceiptPath: "checks/transfer.json", ReceiptSHA256: m7TestSHA(transferReceipt), KernelPassed: true, AxiomsPassed: true},
		},
	}
	badCheckBytes, err := json.Marshal(badChecks)
	if err != nil {
		t.Fatal(err)
	}
	badSet := set
	badSet.AnswerKeyCheckSHA256 = m7TestSHA(badCheckBytes)
	badFiles := fstest.MapFS{}
	for name, file := range files {
		badFiles[name] = &fstest.MapFile{Data: append([]byte(nil), file.Data...)}
	}
	badFiles["checks/target.json"] = &fstest.MapFile{Data: badReceipt}
	badFiles["frozen/answer-key-checks.json"] = &fstest.MapFile{Data: badCheckBytes}
	if err := ValidateM7StudentTaskSetSources(badFiles, badSet); err == nil {
		t.Fatal("self-consistent answer-key receipt with a different proof was accepted")
	}

	raw := []byte(`{"status":"COMPLETE","proofs":[]}`)
	record, err := CheckM7StudentResponse(t.Context(), set.Tasks[0], 1, domain.M7StudentResponseComplete, raw, "", LeanM7StudentProofChecker{})
	if err != nil {
		t.Fatalf("CheckM7StudentResponse() error = %v", err)
	}
	if string(record.RawResponse) != string(raw) {
		t.Fatal("exact provider response bytes changed during recording")
	}
	studentOutput, err := BuildM7StudentAttemptOutputV2(context, "trial-1", "target-1", domain.M7ArmBaseline, set, []domain.M7StudentResponseRecordV1{record}, 1)
	if err != nil {
		t.Fatal(err)
	}
	_, outcome, progress, err := RecomputeM7StudentAttempt(set, studentOutput)
	if err != nil || outcome != 0 || progress != 0 {
		t.Fatalf("empty valid response score = (%v, %v), %v; want zero outcome and zero progress", outcome, progress, err)
	}
	malformed, err := CheckM7StudentResponse(t.Context(), set.Tasks[0], 1, domain.M7StudentResponseMalformed, []byte("not-json"), "", LeanM7StudentProofChecker{})
	if err != nil {
		t.Fatal(err)
	}
	malformedOutput, err := BuildM7StudentAttemptOutputV2(context, "trial-1", "target-1", domain.M7ArmBaseline, set, []domain.M7StudentResponseRecordV1{malformed}, 1)
	if err != nil {
		t.Fatal(err)
	}
	_, outcome, progress, err = RecomputeM7StudentAttempt(set, malformedOutput)
	if err != nil || outcome != 0 || progress != 0 {
		t.Fatalf("malformed response score = (%v, %v), %v; want retained zero outcome/progress", outcome, progress, err)
	}
}

func TestM7StudentProviderEnvelopeBindsRawEnvelopeToDerivedAnswer(t *testing.T) {
	content := []byte(`{"status":"COMPLETE","proofs":[]}`)
	envelope, err := json.Marshal(map[string]any{
		"id": "provider-call-1", "model": "fixed-model",
		"choices": []any{map[string]any{
			"message":       map[string]any{"role": "assistant", "content": string(content)},
			"finish_reason": "stop",
		}},
	})
	if err != nil {
		t.Fatal(err)
	}
	receipt := domain.M7RunReceiptV2{
		ProviderCallID: "provider-call-1", ProviderHTTPStatusCode: 200, ProviderTransportOutcome: "returned",
		Model: domain.M7ModelIdentity{ModelID: "fixed-model"},
	}
	if err := validateM7StudentProviderEnvelope(receipt, envelope, content, domain.M7StudentResponseComplete); err != nil {
		t.Fatalf("valid envelope/content binding rejected: %v", err)
	}
	if err := validateM7StudentProviderEnvelope(receipt, envelope, []byte(`{"status":"COMPLETE","proofs":[] }`), domain.M7StudentResponseComplete); err == nil {
		t.Fatal("assistant content differing from the raw provider envelope was accepted")
	}
	badCall := receipt
	badCall.ProviderCallID = "provider-call-2"
	if err := validateM7StudentProviderEnvelope(badCall, envelope, content, domain.M7StudentResponseComplete); err == nil {
		t.Fatal("provider envelope with a relabeled call ID was accepted")
	}
	truncated := receipt
	truncated.ProviderResponseTruncated = true
	if err := validateM7StudentProviderEnvelope(truncated, envelope, nil, domain.M7StudentResponseError); err != nil {
		t.Fatalf("truncated response retained as a technical zero outcome rejected: %v", err)
	}
	if err := validateM7StudentProviderEnvelope(truncated, envelope, content, domain.M7StudentResponseComplete); err == nil {
		t.Fatal("truncated provider response was accepted as a scored completion")
	}
	providerFailure := receipt
	providerFailure.ProviderHTTPStatusCode = 503
	providerFailure.ProviderCallID = ""
	if err := validateM7StudentProviderEnvelope(providerFailure, []byte(`{"error":{"message":"unavailable"}}`), nil, domain.M7StudentResponseError); err != nil {
		t.Fatalf("non-2xx provider failure was not retained as a technical zero outcome: %v", err)
	}
	context := domain.M7OutputContext{
		ProblemID: "test-problem", Tier: domain.TierBachelor,
		ProofSHA256: m7TestSHA([]byte("proof")), ExpositionSHA256: m7TestSHA([]byte("exposition")),
		CanonSnapshotSHA256: m7TestSHA([]byte("canon")), PolicySHA256: m7TestSHA([]byte("policy")),
		WordLimit: 800, WordLimitsSHA256: m7TestSHA([]byte("limits")),
	}
	receipt, err = BuildM7StudentRunReceiptV2(
		"call-1", "run-1", "provider-call-1", context,
		"inputs/request.json", []byte(`{"model":"fixed-model"}`),
		"responses/http.json", envelope, "responses/content.txt", content,
		"accounting/cost.json", []byte(`{"schema_version":"fixture"}`), "budget-run-1",
		"accounting/cost-prefix.jsonl", []byte("{}\n"), 200, "returned", false,
		"outputs/attempt.json", []byte(`{"schema_version":"mathcase-m7-student-attempt-v2"}`),
		domain.M7ModelIdentity{Provider: "test", Surface: "local-fixture", ModelID: "fixed-model", ModelVersion: "fixture-v1"},
	)
	if err != nil {
		t.Fatalf("BuildM7StudentRunReceiptV2() error = %v", err)
	}
	if receipt.ProviderResponseSHA256 != m7TestSHA(envelope) || receipt.ProviderContentSHA256 != m7TestSHA(content) ||
		receipt.InputSHA256 != m7TestSHA([]byte(`{"model":"fixed-model"}`)) {
		t.Fatal("student run receipt did not hash the exact request, provider envelope, and derived content")
	}
}

func m7TestSHA(data []byte) string {
	digest := sha256.Sum256(data)
	return hex.EncodeToString(digest[:])
}
