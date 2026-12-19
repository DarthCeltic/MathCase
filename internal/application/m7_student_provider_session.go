package application

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io/fs"
	"os"
	"strings"
	"sync"
	"time"

	"github.com/DarthCeltic/MathCase/internal/budget"
	"github.com/DarthCeltic/MathCase/internal/domain"
	"github.com/DarthCeltic/MathCase/internal/expositor"
	"github.com/DarthCeltic/MathCase/internal/provider"
	"github.com/DarthCeltic/MathCase/internal/state"
)

const (
	m7StudentTaskID           = "m7-student"
	maxM7StudentProviderCalls = 12
)

type M7StudentProviderSessionConfig struct {
	Client            *provider.ChatCompletionsClient
	CostJournalPath   string
	TaskSetPath       string
	EvidenceFS        fs.FS
	RunID             string
	ProviderID        string
	AccountProfile    string
	Endpoint          string
	ModelID           string
	ModelVersion      string
	BudgetLimits      budget.Limits
	MaxCallCostMicros int64
	Price             budget.Price
	Now               func() time.Time
}

type M7StudentProviderCall struct {
	CallID            string
	RunID             string
	BudgetRunID       string
	TrialID           string
	TaskID            string
	Arm               domain.M7StudentArm
	CostJournalPath   string
	ProviderID        string
	Endpoint          string
	ModelVersion      string
	ProviderCallID    string
	ProviderModel     string
	InputBytes        []byte
	ResponseBytes     []byte
	HTTPStatusCode    int
	ResponseTruncated bool
	Usage             *provider.Usage
	CostReceipt       budget.CostCallReceipt
}

type M7StudentProviderSession struct {
	mu      sync.Mutex
	client  *provider.ChatCompletionsClient
	costs   *budget.CostSession
	run     *budget.RunBudget
	config  M7StudentProviderSessionConfig
	taskSet domain.M7StudentTaskSetV1
	calls   int
	closed  bool
}

// OpenM7StudentProviderSession opens the existing durable budget journal for a
// strictly capped, no-retry calibration run.
func OpenM7StudentProviderSession(config M7StudentProviderSessionConfig) (*M7StudentProviderSession, error) {
	if config.Client == nil || config.CostJournalPath == "" || config.EvidenceFS == nil || !fs.ValidPath(config.TaskSetPath) ||
		strings.Contains(config.TaskSetPath, "\\") || config.MaxCallCostMicros <= 0 ||
		config.MaxCallCostMicros > 250_000/maxM7StudentProviderCalls ||
		config.ModelID == "" || config.ModelVersion == "" || config.AccountProfile == "" ||
		config.Endpoint == "" || config.Client.Endpoint() != config.Endpoint {
		return nil, errors.New("application: invalid or uncapped M7 learner provider session")
	}
	taskSetBytes, err := fs.ReadFile(config.EvidenceFS, config.TaskSetPath)
	if err != nil {
		return nil, fmt.Errorf("application: reopen frozen M7 task set before dispatch: %w", err)
	}
	var taskSet domain.M7StudentTaskSetV1
	if err := json.Unmarshal(taskSetBytes, &taskSet); err != nil {
		return nil, fmt.Errorf("application: decode frozen M7 task set before dispatch: %w", err)
	}
	if err := taskSet.Validate(); err != nil {
		return nil, err
	}
	if taskSet.ProviderID != config.ProviderID || taskSet.Endpoint != config.Endpoint ||
		taskSet.ModelID != config.ModelID || taskSet.ModelVersion != config.ModelVersion {
		return nil, errors.New("application: M7 session provider identity differs from the reopened frozen task set")
	}
	if err := expositor.ValidateM7StudentTaskSetSources(config.EvidenceFS, taskSet); err != nil {
		return nil, fmt.Errorf("application: frozen M7 task-set source/key audit before dispatch: %w", err)
	}
	for name, value := range map[string]string{"M7 student run": config.RunID, "M7 student provider": config.ProviderID, "M7 student account profile": config.AccountProfile} {
		if err := state.ValidateIdentifier(name, value); err != nil {
			return nil, err
		}
	}
	if config.Now == nil {
		config.Now = time.Now
	}
	costs, err := budget.OpenCostSession(config.CostJournalPath, config.BudgetLimits)
	if err != nil {
		return nil, fmt.Errorf("application: open M7 learner cost journal: %w", err)
	}
	run, err := costs.RunBudgetFor(config.RunID)
	if err != nil {
		return nil, errors.Join(err, costs.Close())
	}
	journalBytes, err := os.ReadFile(config.CostJournalPath)
	if err != nil {
		return nil, errors.Join(fmt.Errorf("application: reopen M7 student cost journal: %w", err), costs.Close())
	}
	records, err := budget.ReadJSONL(bytes.NewReader(journalBytes))
	if err != nil {
		return nil, errors.Join(fmt.Errorf("application: decode M7 student cost journal: %w", err), costs.Close())
	}
	calls, err := countResumedM7StudentCalls(records, config)
	if err != nil {
		return nil, errors.Join(err, costs.Close())
	}
	if calls > maxM7StudentProviderCalls {
		return nil, errors.Join(errors.New("application: M7 student journal already exceeds the 12-call calibration cap"), costs.Close())
	}
	return &M7StudentProviderSession{client: config.Client, costs: costs, run: run, config: config, taskSet: taskSet, calls: calls}, nil
}

func countResumedM7StudentCalls(records []budget.CostRecord, config M7StudentProviderSessionConfig) (int, error) {
	calls := 0
	for _, record := range records {
		if record.RunID != config.RunID || record.TaskID != m7StudentTaskID || record.CallState != budget.CallStarted {
			continue
		}
		if record.ProviderID != config.ProviderID || record.AccountProfile != config.AccountProfile ||
			record.Model != config.ModelID || record.ModelVersion != config.ModelVersion ||
			record.CostCeilingMicros != config.MaxCallCostMicros {
			return 0, errors.New("application: resumed M7 student run differs from its original provider or per-call budget configuration")
		}
		calls++
	}
	return calls, nil
}

// Call submits exactly the encoded input body returned with the result. It
// never retries; ambiguous outcomes consume the reserved call ceiling.
func (s *M7StudentProviderSession) Call(ctx context.Context, trialID, taskID string, arm domain.M7StudentArm, input domain.M7StudentRunInputV1) (M7StudentProviderCall, error) {
	var result M7StudentProviderCall
	if s == nil || ctx == nil {
		return result, errors.New("application: M7 learner session and context are required")
	}
	if err := state.ValidateIdentifier("M7 learner task ID", taskID); err != nil {
		return result, err
	}
	if input.Model != s.config.ModelID {
		return result, errors.New("application: M7 learner input model differs from the frozen session model")
	}
	inputBytes, err := expositor.EncodeM7StudentProviderRequest(input)
	if err != nil {
		return result, err
	}
	exposition := ""
	if arm == domain.M7ArmExposition {
		exposition = s.taskSet.ExpositionText
	}
	if err := expositor.ValidateM7StudentRunInput(inputBytes, domain.M7OutputContext{}, trialID, taskID, arm, s.taskSet, exposition); err != nil {
		return result, fmt.Errorf("application: refuse M7 provider dispatch with unbound learner request: %w", err)
	}
	s.mu.Lock()
	if s.closed {
		s.mu.Unlock()
		return result, errors.New("application: M7 learner provider session is closed")
	}
	if s.calls >= maxM7StudentProviderCalls {
		s.mu.Unlock()
		return result, errors.New("application: M7 learner calibration is capped at 12 provider calls")
	}
	reservation, err := s.run.Reserve(s.config.MaxCallCostMicros)
	if err != nil {
		s.mu.Unlock()
		return result, err
	}
	s.calls++
	s.mu.Unlock()

	started := s.config.Now().UTC()
	callID, err := newM7StudentProviderCallID()
	if err != nil || started.IsZero() {
		_ = reservation.Release()
		return result, errors.New("application: could not create an M7 learner call identity")
	}
	providerRunID, err := newM7StudentProviderCallID()
	if err != nil {
		_ = reservation.Release()
		return result, errors.New("application: could not create an M7 learner run identity")
	}
	start := budget.CostRecord{
		ID: callID, CallState: budget.CallStarted, RunID: s.config.RunID,
		ProviderID: s.config.ProviderID, AccountProfile: s.config.AccountProfile,
		Model: s.config.ModelID, ModelVersion: s.config.ModelVersion,
		TaskID: m7StudentTaskID, CandidateID: taskID, StartedAt: started,
		CostCeilingMicros: s.config.MaxCallCostMicros, EstimatedCostMicros: s.config.MaxCallCostMicros,
	}
	if err := s.costs.Journal().BeginCall(start); err != nil {
		_ = reservation.Release()
		return result, fmt.Errorf("application: record M7 learner call ceiling: %w", err)
	}

	response, callErr := s.client.DoEncoded(ctx, inputBytes)
	finished := s.config.Now().UTC()
	if finished.Before(started) || finished.IsZero() {
		finished = started
	}
	result = M7StudentProviderCall{CallID: callID, RunID: providerRunID, BudgetRunID: s.config.RunID,
		TrialID: trialID, TaskID: taskID, Arm: arm, CostJournalPath: s.config.CostJournalPath,
		ProviderID: s.config.ProviderID, Endpoint: s.config.Endpoint, ModelVersion: s.config.ModelVersion,
		InputBytes:    append([]byte(nil), response.RequestBody...),
		ResponseBytes: append([]byte(nil), response.ResponseBody...), HTTPStatusCode: response.StatusCode,
		ResponseTruncated: response.ResponseTruncated}
	if len(result.InputBytes) == 0 {
		result.InputBytes = append([]byte(nil), inputBytes...)
	}
	finish := start
	finish.CallState = budget.CallFinished
	finish.FinishedAt = finished
	finish.Latency = finished.Sub(started)
	finish.HTTPStatusCode = response.StatusCode
	finish.TransportOutcome = "returned"
	finish.ProviderOutcome = "error"
	finish.GenerationOutcome = "failed"
	finish.DecoderOutcome = "rejected"
	if callErr == nil {
		if decoded, decodeErr := provider.DecodeChatCompletionsResponse(response.ResponseBody); decodeErr == nil {
			result.ProviderModel = decoded.Model
			if decoded.ID == "" {
				finish.ProviderOutcome = "error"
				finish.GenerationOutcome = "failed"
				finish.DecoderOutcome = "rejected"
				callErr = errors.New("application: M7 learner provider response omitted its provider call ID")
			} else if decoded.Model != s.config.ModelID {
				finish.ProviderOutcome = "error"
				finish.GenerationOutcome = "failed"
				finish.DecoderOutcome = "rejected"
				finish.ProviderCallID = decoded.ID
				callErr = errors.New("application: M7 learner provider response model differs from the frozen model ID")
			} else {
				finish.ProviderOutcome = "returned"
				finish.GenerationOutcome = "complete"
				finish.DecoderOutcome = "accepted"
				finish.ProviderCallID = decoded.ID
			}
			if decoded.Usage != nil {
				usage := provider.Usage{PromptTokens: decoded.Usage.PromptTokens, CompletionTokens: decoded.Usage.CompletionTokens, TotalTokens: decoded.Usage.TotalTokens}
				result.Usage = &usage
				finish.InputTokens, finish.OutputTokens = usage.PromptTokens, usage.CompletionTokens
				finish.UsageReported, finish.UsageValid = true, true
				if s.config.Price.Known {
					if estimate, estimateErr := s.config.Price.Estimate(usage); estimateErr == nil {
						finish.CostKnown = true
						finish.EstimatedCostMicros = estimate
					}
				}
			}
		} else {
			finish.ProviderOutcome = "error"
			callErr = fmt.Errorf("application: decode M7 learner provider response: %w", decodeErr)
		}
	} else if response.StatusCode == 0 {
		finish.TransportOutcome = "error"
	}
	result.ProviderCallID = finish.ProviderCallID
	if !finish.CostKnown {
		finish.EstimatedCostMicros = s.config.MaxCallCostMicros
	}
	journalErr := s.costs.Journal().FinishCall(finish)
	commitErr := reservation.Commit(finish.EstimatedCostMicros)
	if journalErr != nil || commitErr != nil {
		return result, errors.Join(callErr, journalErr, commitErr)
	}
	result.CostReceipt, err = s.costs.CallReceipt(callID)
	if err != nil {
		return result, errors.Join(callErr, fmt.Errorf("application: reopen M7 learner cost receipt: %w", err))
	}
	return result, callErr
}

func (s *M7StudentProviderSession) Close() error {
	if s == nil {
		return nil
	}
	s.mu.Lock()
	if s.closed {
		s.mu.Unlock()
		return nil
	}
	s.closed = true
	s.mu.Unlock()
	return s.costs.Close()
}

func newM7StudentProviderCallID() (string, error) {
	return newExpositionCallID()
}
