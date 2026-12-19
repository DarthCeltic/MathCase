package researchctl

import (
	"encoding/base64"
	"encoding/json"
	"errors"
	"fmt"
	"sort"
)

const ControllerPlanSchemaVersion = "mathcase-research-controller-plan-v2"
const ControllerPlanRelatedSuggestionsSchemaVersion = "mathcase-research-controller-plan-v3"

const (
	MaxControllerRoleCalls             = 64
	MaxControllerPlanSpendMicros int64 = 5_000_000
)

type ControllerRole string

const (
	RoleProposer            ControllerRole = "PROPOSER"
	RoleAdversarialChecker  ControllerRole = "ADVERSARIAL_CHECKER"
	RoleExperimentDesigner  ControllerRole = "EXPERIMENT_DESIGNER"
	RoleFormalizationWorker ControllerRole = "FORMALIZATION_WORKER"
	RoleEvidenceAuditor     ControllerRole = "EVIDENCE_AUDITOR"
)

type ControllerStageState string

const (
	ControllerStageReady   ControllerStageState = "READY"
	ControllerStageBlocked ControllerStageState = "BLOCKED"
	ControllerStagePassed  ControllerStageState = "PASSED"
)

// ControllerPolicy is a declarative, fail-closed execution envelope. A plan
// is read-only even when this policy permits a capability; actual workers are
// not invoked by BuildControllerPlan.
type ControllerPolicy struct {
	Mode                   string `json:"mode"`
	AllowLocalModelCalls   bool   `json:"allow_local_model_calls"`
	MaxLocalModelCalls     int    `json:"max_local_model_calls"`
	AllowProviderCalls     bool   `json:"allow_provider_calls"`
	MaxProviderCalls       int    `json:"max_provider_calls"`
	MaxProviderSpendMicros int64  `json:"max_provider_spend_micros"`
	AllowNetwork           bool   `json:"allow_network"`
	AllowLeanRuns          bool   `json:"allow_lean_runs"`
	MaxLeanAttempts        int    `json:"max_lean_attempts"`     // Per arm.
	MaxCandidates          int    `json:"max_candidates"`        // Per arm.
	MaxWallTimeSeconds     int    `json:"max_wall_time_seconds"` // Per arm.
}

// OfflineControllerPolicy describes the active local-only hold: no model,
// provider, network, or Lean execution is permitted and no attempt is budgeted.
func OfflineControllerPolicy() ControllerPolicy {
	return ControllerPolicy{Mode: "LOCAL_OFFLINE_PLAN_ONLY"}
}

func (p ControllerPolicy) validate() error {
	if p.Mode == "" {
		return errors.New("researchctl: controller policy mode is required")
	}
	if p.MaxLocalModelCalls < 0 || p.MaxLocalModelCalls > MaxControllerRoleCalls ||
		p.MaxProviderCalls < 0 || p.MaxProviderCalls > MaxControllerRoleCalls ||
		p.MaxProviderSpendMicros < 0 || p.MaxProviderSpendMicros > MaxControllerPlanSpendMicros ||
		p.MaxLeanAttempts < 0 || p.MaxLeanAttempts > 1 || p.MaxCandidates < 0 || p.MaxCandidates > 64 ||
		p.MaxWallTimeSeconds < 0 || p.MaxWallTimeSeconds > 3600 {
		return errors.New("researchctl: controller policy contains a negative or over-limit budget")
	}
	if !p.AllowLocalModelCalls && p.MaxLocalModelCalls != 0 {
		return errors.New("researchctl: local model-call budget requires local model permission")
	}
	if !p.AllowProviderCalls && (p.MaxProviderCalls != 0 || p.MaxProviderSpendMicros != 0) {
		return errors.New("researchctl: provider budget requires provider permission")
	}
	if p.AllowProviderCalls && !p.AllowNetwork {
		return errors.New("researchctl: provider permission requires network permission")
	}
	if !p.AllowLeanRuns && p.MaxLeanAttempts != 0 {
		return errors.New("researchctl: Lean attempt budget requires Lean permission")
	}
	return nil
}

type ControllerGraphBinding struct {
	EventSHA256                         string                    `json:"event_sha256"`
	GraphScope                          string                    `json:"graph_scope"`
	GraphManifestSHA256                 string                    `json:"graph_manifest_sha256"`
	GraphIndexSHA256                    string                    `json:"graph_index_sha256"`
	ResultSetSHA256                     string                    `json:"result_set_sha256"`
	SearchReceiptSHA256                 string                    `json:"search_receipt_sha256"`
	MatchedCaseIDs                      []string                  `json:"matched_case_ids"`
	GraphContextSHA256                  string                    `json:"graph_context_sha256,omitempty"`
	GraphRecords                        []KnowledgeGraphRecord    `json:"graph_records,omitempty"`
	DependencyEdges                     []KnowledgeDependencyEdge `json:"dependency_edges,omitempty"`
	DependencyOverlayManifestSHA256     string                    `json:"dependency_overlay_manifest_sha256,omitempty"`
	LongFormResultOverlayManifestSHA256 string                    `json:"long_form_result_overlay_manifest_sha256,omitempty"`
	LongFormResultOverlayRecordsSHA256  string                    `json:"long_form_result_overlay_records_sha256,omitempty"`
	NormalizerScriptSHA256              string                    `json:"normalizer_script_sha256,omitempty"`
	NormalizerBindingStatus             string                    `json:"normalizer_binding_status,omitempty"`
}

// ControllerRelatedSuggestionBinding carries the exact owner-local suggestion
// receipt into a plan. Candidate references remain lexical context only; this
// binding never grants proof-use rights.
type ControllerRelatedSuggestionBinding struct {
	ReceiptSHA256       string          `json:"receipt_sha256"`
	Receipt             json.RawMessage `json:"receipt"`
	CandidateCaseIDs    []string        `json:"candidate_case_ids"`
	CandidateCount      int             `json:"candidate_count"`
	ProofUseDisposition string          `json:"proof_use_disposition"`
}

type ControllerStage struct {
	Role     ControllerRole       `json:"role"`
	State    ControllerStageState `json:"state"`
	Blockers []string             `json:"blockers,omitempty"`
	Evidence string               `json:"evidence,omitempty"`
}

// ControllerPlan is a read-only, graph-bound readiness view. It never starts
// proof work or changes an evidence record or dossier gate.
type ControllerPlan struct {
	SchemaVersion        string                              `json:"schema_version"`
	Mode                 string                              `json:"mode"`
	CaseID               string                              `json:"case_id"`
	Binding              CaseBinding                         `json:"binding"`
	CaseStatus           Status                              `json:"case_status"`
	KnowledgeSearch      *ControllerGraphBinding             `json:"knowledge_search,omitempty"`
	RelatedSuggestions   *ControllerRelatedSuggestionBinding `json:"related_suggestions,omitempty"`
	TransferExperiment   ControllerTransferExperiment        `json:"transfer_experiment"`
	Policy               ControllerPolicy                    `json:"policy"`
	Stages               []ControllerStage                   `json:"stages"`
	CanStartProofAttempt bool                                `json:"can_start_proof_attempt"`
	ExecutionStarted     bool                                `json:"execution_started"`
	StopConditions       []string                            `json:"stop_conditions"`
}

// BuildControllerPlan validates one evidence record, binds its latest exact
// graph-search receipt, and reports which research roles remain unavailable.
// It has no filesystem, network, model, provider, or Lean side effects.
func BuildControllerPlan(record Record, policy ControllerPolicy) (ControllerPlan, error) {
	if err := record.Validate(); err != nil {
		return ControllerPlan{}, fmt.Errorf("researchctl: validate controller input: %w", err)
	}
	if err := policy.validate(); err != nil {
		return ControllerPlan{}, err
	}
	status, err := record.Status()
	if err != nil {
		return ControllerPlan{}, fmt.Errorf("researchctl: derive controller input status: %w", err)
	}
	graph, err := latestControllerGraphBinding(record)
	if err != nil {
		return ControllerPlan{}, err
	}
	transferExperiment, err := buildControllerTransferExperiment(record, status, graph, policy)
	if err != nil {
		return ControllerPlan{}, fmt.Errorf("researchctl: build graph-bound transfer design: %w", err)
	}

	preconditionBlockers := make([]string, 0, 4)
	if status.M0 != string(ReviewYes) {
		preconditionBlockers = append(preconditionBlockers, "M0_REVIEW_YES_REQUIRED")
	}
	if graph == nil {
		preconditionBlockers = append(preconditionBlockers, "EXACT_KNOWLEDGE_GRAPH_SEARCH_REQUIRED")
	}
	if status.Lifecycle == "PAUSED" {
		preconditionBlockers = append(preconditionBlockers, "CASE_PAUSED")
	}
	if status.AttemptsStarted > 0 {
		preconditionBlockers = append(preconditionBlockers, "CASE_ATTEMPT_BUDGET_ALREADY_CONSUMED_USE_NEW_CASE")
	}

	plan := ControllerPlan{
		SchemaVersion:        ControllerPlanSchemaVersion,
		Mode:                 "READ_ONLY_PLAN",
		CaseID:               record.CaseID,
		Binding:              record.Binding,
		CaseStatus:           status,
		KnowledgeSearch:      graph,
		TransferExperiment:   transferExperiment,
		Policy:               policy,
		Stages:               make([]ControllerStage, 0, 5),
		CanStartProofAttempt: false,
		ExecutionStarted:     false,
		StopConditions: []string{
			"PLAN_ONLY_NO_ROLE_WORKER_IS_INVOKED",
			"PROOF_ATTEMPT_REQUIRES_A_SEPARATE_EXACT_ATTEMPT_AUTHORIZATION_PACKET",
			"THIS_PLAN_CANNOT_CHANGE_M4_OR_ANY_DOSSIER_GATE",
		},
	}

	plan.Stages = append(plan.Stages,
		planModelStage(RoleProposer, policy, preconditionBlockers),
		planModelStage(RoleAdversarialChecker, policy, preconditionBlockers),
		planExperimentDesignerStage(transferExperiment, preconditionBlockers),
		planFormalizationStage(policy, status, preconditionBlockers),
		ControllerStage{Role: RoleEvidenceAuditor, State: ControllerStagePassed, Evidence: "PASS_RECORD_VALIDATION_AND_STATUS_REPLAY"},
	)
	return plan, nil
}

// BuildControllerPlanWithRelatedSuggestions binds one separately saved,
// owner-local lexical suggestion receipt to the exact graph search already in
// the case record. It remains read-only and keeps proof-use authorization
// separate from retrieval.
func BuildControllerPlanWithRelatedSuggestions(
	record Record,
	policy ControllerPolicy,
	suggestions *RelatedKnowledgeSuggestionResult,
) (ControllerPlan, error) {
	if suggestions == nil {
		return BuildControllerPlan(record, policy)
	}
	plan, err := BuildControllerPlan(record, policy)
	if err != nil {
		return ControllerPlan{}, err
	}
	if plan.KnowledgeSearch == nil || plan.KnowledgeSearch.GraphScope != GraphScopeOwnerLocal {
		return ControllerPlan{}, errors.New("researchctl: related suggestions require the case's owner-local exact graph search")
	}
	if plan.CaseStatus.M0 != string(ReviewYes) || plan.CaseStatus.Lifecycle != "ACTIVE" || plan.CaseStatus.AttemptsStarted != 0 {
		return ControllerPlan{}, errors.New("researchctl: related suggestions require an active, reviewed case before any proof attempt")
	}
	if err := validateRelatedKnowledgeSuggestionResult(record.Binding, *suggestions); err != nil {
		return ControllerPlan{}, fmt.Errorf("researchctl: validate related-suggestion input: %w", err)
	}
	var receipt RelatedKnowledgeSuggestionReceipt
	if err := decodeStrict(suggestions.Receipt, &receipt); err != nil {
		return ControllerPlan{}, fmt.Errorf("researchctl: decode related-suggestion input: %w", err)
	}
	graph := plan.KnowledgeSearch
	if receipt.Method != relatedSuggestionMethod || receipt.GraphScope != graph.GraphScope ||
		receipt.GraphManifestSHA256 != graph.GraphManifestSHA256 || receipt.GraphIndexSHA256 != graph.GraphIndexSHA256 ||
		receipt.NormalizerBindingStatus != "SCRIPT_HASH_PINNED" || graph.NormalizerBindingStatus != "SCRIPT_HASH_PINNED" ||
		receipt.NormalizerScriptSHA256 != graph.NormalizerScriptSHA256 {
		return ControllerPlan{}, errors.New("researchctl: related-suggestion input does not bind the current normalized owner graph and retrieval method")
	}
	binding := &ControllerRelatedSuggestionBinding{
		ReceiptSHA256:       suggestions.ReceiptSHA256,
		Receipt:             append(json.RawMessage(nil), suggestions.Receipt...),
		CandidateCaseIDs:    append([]string(nil), suggestions.CandidateCaseIDs...),
		CandidateCount:      suggestions.MatchCount,
		ProofUseDisposition: receipt.ProofUseDisposition,
	}
	plan.SchemaVersion = ControllerPlanRelatedSuggestionsSchemaVersion
	plan.RelatedSuggestions = binding
	plan.TransferExperiment.RelatedSuggestions = binding
	plan.TransferExperiment.Status = "BLOCKED_WORKERS_OR_PROOF_USE_RIGHTS"
	plan.TransferExperiment.Arms[1].GraphContext = "Exact search plus hash-bound owner-local lexical candidate references; no theorem text or proof-use rights are supplied by retrieval."
	plan.TransferExperiment.Blockers = removePlanBlocker(plan.TransferExperiment.Blockers, "RELATED_LEMMA_RETRIEVAL_NOT_WIRED_EXACT_LOOKUP_ONLY")
	plan.TransferExperiment.Blockers = append(plan.TransferExperiment.Blockers, "RELATED_SUGGESTIONS_ARE_LEXICAL_REFERENCES_WITHOUT_PROOF_USE_RIGHTS")
	plan.TransferExperiment.Blockers = sortedUniqueStrings(plan.TransferExperiment.Blockers)
	plan.Stages[2] = planExperimentDesignerStage(plan.TransferExperiment, nil)
	plan.Stages[2].Evidence = "OWNER_LOCAL_EXACT_SEARCH_AND_RELATED_SUGGESTION_RECEIPTS_BOUND; EXECUTION_NOT_STARTED"
	plan.TransferExperiment.DesignID = ""
	preimage, err := json.Marshal(plan.TransferExperiment)
	if err != nil {
		return ControllerPlan{}, fmt.Errorf("researchctl: encode related-suggestion transfer design: %w", err)
	}
	plan.TransferExperiment.DesignID = "tx-" + sha256Hex(preimage)
	return plan, nil
}

func removePlanBlocker(blockers []string, remove string) []string {
	filtered := make([]string, 0, len(blockers))
	for _, blocker := range blockers {
		if blocker != remove {
			filtered = append(filtered, blocker)
		}
	}
	return filtered
}

func planExperimentDesignerStage(design ControllerTransferExperiment, preconditions []string) ControllerStage {
	blockers := append([]string{}, preconditions...)
	blockers = append(blockers, design.Blockers...)
	sort.Strings(blockers)
	unique := blockers[:0]
	for _, blocker := range blockers {
		if len(unique) == 0 || unique[len(unique)-1] != blocker {
			unique = append(unique, blocker)
		}
	}
	return ControllerStage{
		Role:     RoleExperimentDesigner,
		State:    ControllerStageBlocked,
		Blockers: unique,
		Evidence: "LOCAL_GRAPH_BOUND_TRANSFER_PROTOCOL_DRAFT_GENERATED; EXECUTION_NOT_STARTED",
	}
}

func planModelStage(role ControllerRole, policy ControllerPolicy, preconditions []string) ControllerStage {
	if len(preconditions) != 0 {
		return ControllerStage{Role: role, State: ControllerStageBlocked, Blockers: append([]string{}, preconditions...)}
	}
	if !policy.AllowLocalModelCalls {
		return ControllerStage{Role: role, State: ControllerStageBlocked, Blockers: []string{"LOCAL_MODEL_CALLS_DISABLED"}}
	}
	if policy.MaxLocalModelCalls == 0 {
		return ControllerStage{Role: role, State: ControllerStageBlocked, Blockers: []string{"LOCAL_MODEL_CALL_BUDGET_ZERO"}}
	}
	return ControllerStage{Role: role, State: ControllerStageBlocked, Blockers: []string{"MODEL_ROLE_WORKER_NOT_WIRED"}}
}

func planUnavailableStage(role ControllerRole, blocker string, preconditions []string) ControllerStage {
	if len(preconditions) != 0 {
		return ControllerStage{Role: role, State: ControllerStageBlocked, Blockers: append([]string{}, preconditions...)}
	}
	return ControllerStage{Role: role, State: ControllerStageBlocked, Blockers: []string{blocker}}
}

func planFormalizationStage(policy ControllerPolicy, status Status, preconditions []string) ControllerStage {
	if len(preconditions) != 0 {
		return ControllerStage{Role: RoleFormalizationWorker, State: ControllerStageBlocked, Blockers: append([]string{}, preconditions...)}
	}
	if !policy.AllowLeanRuns {
		return ControllerStage{Role: RoleFormalizationWorker, State: ControllerStageBlocked, Blockers: []string{"LEAN_RUNS_DISABLED"}}
	}
	if policy.MaxLeanAttempts == 0 {
		return ControllerStage{Role: RoleFormalizationWorker, State: ControllerStageBlocked, Blockers: []string{"LEAN_ATTEMPT_BUDGET_ZERO"}}
	}
	if status.AttemptAuth != "AUTHORIZED" {
		return ControllerStage{Role: RoleFormalizationWorker, State: ControllerStageBlocked, Blockers: []string{"SEPARATE_ATTEMPT_AUTHORIZATION_REQUIRED"}}
	}
	return ControllerStage{Role: RoleFormalizationWorker, State: ControllerStageBlocked, Blockers: []string{"FORMALIZATION_WORKER_NOT_WIRED"}}
}

func latestControllerGraphBinding(record Record) (*ControllerGraphBinding, error) {
	for index := len(record.Events) - 1; index >= 0; index-- {
		event := record.Events[index]
		if event.Kind != EventKnowledgeSearched {
			continue
		}
		var payload searchPayload
		if err := json.Unmarshal(event.Payload, &payload); err != nil {
			return nil, fmt.Errorf("researchctl: decode graph-search event %d for controller plan: %w", event.Sequence, err)
		}
		receiptBytes, err := base64.StdEncoding.Strict().DecodeString(payload.SearchReceiptBase64)
		if err != nil || sha256Hex(receiptBytes) != payload.SearchReceiptSHA256 {
			return nil, fmt.Errorf("researchctl: graph-search receipt in event %d is not hash-bound", event.Sequence)
		}
		var receipt KnowledgeSearchReceipt
		if err := json.Unmarshal(receiptBytes, &receipt); err != nil {
			return nil, fmt.Errorf("researchctl: decode graph-search receipt in event %d: %w", event.Sequence, err)
		}
		var graphContext *KnowledgeGraphContextReceipt
		if payload.GraphContextBase64 != "" || payload.GraphContextSHA256 != "" {
			contextBytes, err := base64.StdEncoding.Strict().DecodeString(payload.GraphContextBase64)
			if err != nil || !validSHA256(payload.GraphContextSHA256) || sha256Hex(contextBytes) != payload.GraphContextSHA256 {
				return nil, fmt.Errorf("researchctl: graph context in event %d is not hash-bound", event.Sequence)
			}
			var contextReceipt KnowledgeGraphContextReceipt
			if err := decodeKnowledgeGraphContextReceipt(contextBytes, &contextReceipt); err != nil {
				return nil, fmt.Errorf("researchctl: decode graph context in event %d: %w", event.Sequence, err)
			}
			graphContext = &contextReceipt
		}
		if receipt.SchemaVersion != KnowledgeSearchReceiptSchemaVersion ||
			receipt.ProblemID != record.Binding.ProblemID ||
			receipt.StatementSHA256 != record.Binding.StatementSHA256 ||
			receipt.LeanStatementSHA256 != record.Binding.LeanStatementSHA256 ||
			receipt.CatalogSnapshotSHA256 != record.Binding.CatalogSnapshotSHA256 ||
			receipt.GraphScope != payload.GraphScope ||
			receipt.GraphIndexSHA256 != payload.GraphIndexSHA256 ||
			receipt.ResultSetSHA256 != payload.ResultSetSHA256 ||
			receipt.MatchCount != payload.MatchCount ||
			receipt.StatementHashCorrectionCount != payload.StatementHashCorrectionCount {
			return nil, fmt.Errorf("researchctl: graph-search receipt in event %d does not match the case and event bindings", event.Sequence)
		}
		binding := &ControllerGraphBinding{
			EventSHA256: event.EventHash, GraphScope: receipt.GraphScope,
			GraphManifestSHA256: receipt.GraphManifestSHA256, GraphIndexSHA256: receipt.GraphIndexSHA256,
			ResultSetSHA256: receipt.ResultSetSHA256, SearchReceiptSHA256: payload.SearchReceiptSHA256,
			MatchedCaseIDs: append([]string{}, receipt.MatchedCaseIDs...),
		}
		if graphContext != nil {
			if graphContext.SearchReceiptSHA256 != payload.SearchReceiptSHA256 ||
				graphContext.GraphScope != receipt.GraphScope ||
				graphContext.GraphManifestSHA256 != receipt.GraphManifestSHA256 ||
				graphContext.GraphIndexSHA256 != receipt.GraphIndexSHA256 ||
				!equalStringSlices(graphContext.MatchedCaseIDs, receipt.MatchedCaseIDs) {
				return nil, fmt.Errorf("researchctl: graph context in event %d does not bind the exact graph-search receipt", event.Sequence)
			}
			binding.GraphContextSHA256 = payload.GraphContextSHA256
			binding.GraphRecords = append([]KnowledgeGraphRecord{}, graphContext.Records...)
			binding.DependencyEdges = append([]KnowledgeDependencyEdge{}, graphContext.DependencyEdges...)
			binding.DependencyOverlayManifestSHA256 = graphContext.DependencyOverlayManifestSHA256
			binding.LongFormResultOverlayManifestSHA256 = graphContext.LongFormResultOverlayManifestSHA256
			binding.LongFormResultOverlayRecordsSHA256 = graphContext.LongFormResultOverlayRecordsSHA256
			binding.NormalizerScriptSHA256 = graphContext.NormalizerScriptSHA256
			binding.NormalizerBindingStatus = graphContext.NormalizerBindingStatus
		}
		return binding, nil
	}
	return nil, nil
}
