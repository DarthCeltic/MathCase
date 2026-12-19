package application

import (
	"context"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"path/filepath"
	"testing"
	"time"

	"github.com/DarthCeltic/MathCase/internal/budget"
	"github.com/DarthCeltic/MathCase/internal/domain"
	"github.com/DarthCeltic/MathCase/internal/expositor"
	"github.com/DarthCeltic/MathCase/internal/provider"
)

func TestM7StudentProviderSessionCapturesExactBoundedWireCall(t *testing.T) {
	var capturedRequest []byte
	callNumber := 0
	var responseBytes []byte
	server := httptest.NewServer(http.HandlerFunc(func(writer http.ResponseWriter, request *http.Request) {
		defer request.Body.Close()
		callNumber++
		capturedRequest, _ = io.ReadAll(request.Body)
		responseBytes = []byte(fmt.Sprintf(`{"id":"provider-call-%d","model":"test-model","choices":[{"message":{"role":"assistant","content":"{\"status\":\"COMPLETE\",\"proofs\":[]}"},"finish_reason":"stop"}],"usage":{"prompt_tokens":10,"completion_tokens":5,"total_tokens":15}}`, callNumber))
		writer.Header().Set("Content-Type", "application/json")
		_, _ = writer.Write(responseBytes)
	}))
	defer server.Close()
	client, err := provider.NewChatCompletionsClient(provider.ChatCompletionsClientConfig{
		APIKey: "test-key", BaseURL: server.URL, Timeout: 3 * time.Second,
	})
	if err != nil {
		t.Fatal(err)
	}
	taskSet, evidenceFS := m7CaptureFixture(t, server.URL+"/chat/completions")
	journalPath := filepath.Join(t.TempDir(), "student-budget.jsonl")
	config := M7StudentProviderSessionConfig{
		Client: client, CostJournalPath: journalPath, RunID: "m7-student-test-run",
		TaskSetPath: "frozen/task-set.json", EvidenceFS: evidenceFS,
		ProviderID: "test-provider", AccountProfile: "test-account", ModelID: "test-model", ModelVersion: "local-fixture-v1",
		Endpoint:          server.URL + "/chat/completions",
		BudgetLimits:      budget.Limits{MaxRunMicros: 20_000, MaxSessionMicros: 20_000, MaxCandidateMicros: 20_000},
		MaxCallCostMicros: 1_000, Price: budget.Price{Known: true, InputPerMillionMicros: 1_000_000, OutputPerMillionMicros: 1_000_000},
		Now: func() time.Time { return time.Date(2026, 10, 30, 12, 0, 0, 0, time.UTC) },
	}
	session, err := OpenM7StudentProviderSession(config)
	if err != nil {
		t.Fatal(err)
	}
	input, err := expositor.BuildM7StudentRunInputV1(domain.M7OutputContext{}, "target-trial", "target-task", domain.M7ArmBaseline, taskSet, "")
	if err != nil {
		t.Fatal(err)
	}
	if _, err := session.Call(context.Background(), "target-trial", "target-task", domain.M7ArmExposition, input); err == nil {
		t.Fatal("provider session dispatched a baseline request relabeled as the exposition arm")
	}
	if _, err := session.Call(context.Background(), "transfer-trial", "target-task", domain.M7ArmBaseline, input); err == nil {
		t.Fatal("provider session dispatched a request relabeled to a different frozen trial")
	}
	if callNumber != 0 {
		t.Fatal("provider session dispatched an invalid task/trial/arm binding")
	}
	call, err := session.Call(context.Background(), "target-trial", "target-task", domain.M7ArmBaseline, input)
	if err != nil {
		t.Fatalf("Call() error = %v", err)
	}
	if err := session.Close(); err != nil {
		t.Fatal(err)
	}
	if string(call.InputBytes) != string(capturedRequest) || call.ProviderCallID != "provider-call-1" ||
		string(call.ResponseBytes) != string(responseBytes) || call.CostReceipt.Finish.EstimatedCostMicros != 15 {
		t.Fatalf("captured call = %#v; wire input/response/cost did not reconcile", call)
	}

	// The 12-call hard cap is reconstructed from the durable ledger across
	// process/session restarts, so a resumed run cannot silently get 12 more.
	session, err = OpenM7StudentProviderSession(config)
	if err != nil {
		t.Fatalf("resume M7 student session: %v", err)
	}
	for index := 2; index <= 12; index++ {
		if _, err := session.Call(context.Background(), "target-trial", "target-task", domain.M7ArmBaseline, input); err != nil {
			t.Fatalf("resumed call %d: %v", index, err)
		}
	}
	if err := session.Close(); err != nil {
		t.Fatal(err)
	}
	session, err = OpenM7StudentProviderSession(config)
	if err != nil {
		t.Fatalf("reopen capped M7 student session: %v", err)
	}
	if _, err := session.Call(context.Background(), "target-trial", "target-task", domain.M7ArmBaseline, input); err == nil {
		t.Fatal("resumed M7 student session exceeded its durable 12-call cap")
	}
	if err := session.Close(); err != nil {
		t.Fatal(err)
	}
	if callNumber != 12 {
		t.Fatalf("provider loopback saw %d requests, want exactly 12", callNumber)
	}
}
