package researchctl

import (
	"encoding/json"
	"fmt"
	"sort"
)

const ControllerTransferExperimentSchemaVersion = "mathcase-controller-transfer-experiment-v1"

// ControllerTransferArm describes the only intended difference between the
// paired arms. It is a protocol draft, not a worker invocation.
type ControllerTransferArm struct {
	Name         string `json:"name"`
	GraphContext string `json:"graph_context"`
}

// ControllerTransferExperiment is a deterministic, graph-bound draft for a
// later held-out comparison. It never authorizes or starts proof work.
type ControllerTransferExperiment struct {
	SchemaVersion              string                              `json:"schema_version"`
	DesignID                   string                              `json:"design_id"`
	Status                     string                              `json:"status"`
	CaseID                     string                              `json:"case_id"`
	Binding                    CaseBinding                         `json:"binding"`
	M0ReviewEventSHA256        string                              `json:"m0_review_event_sha256,omitempty"`
	M0PacketSHA256             string                              `json:"m0_packet_sha256,omitempty"`
	GraphSearch                *ControllerGraphBinding             `json:"graph_search,omitempty"`
	RelatedSuggestions         *ControllerRelatedSuggestionBinding `json:"related_suggestions,omitempty"`
	ExactGraphMatchCount       int                                 `json:"exact_graph_match_count"`
	HeldOutTargetCandidate     bool                                `json:"held_out_target_candidate"`
	Arms                       []ControllerTransferArm             `json:"arms"`
	EqualWallTimeBudgetSeconds int                                 `json:"equal_wall_time_budget_seconds"`
	EqualCandidateCapPerArm    int                                 `json:"equal_candidate_cap_per_arm"`
	EqualLeanAttemptCapPerArm  int                                 `json:"equal_lean_attempt_cap_per_arm"`
	SameLeanSnapshotRequired   bool                                `json:"same_lean_snapshot_required"`
	LeanSnapshotSHA256         string                              `json:"lean_snapshot_sha256,omitempty"`
	PrimaryMetric              string                              `json:"primary_metric"`
	AggregateComparison        string                              `json:"aggregate_comparison"`
	ExecutionAuthorized        bool                                `json:"execution_authorized"`
	CanStartProofAttempt       bool                                `json:"can_start_proof_attempt"`
	Blockers                   []string                            `json:"blockers"`
}

func buildControllerTransferExperiment(
	record Record,
	status Status,
	graph *ControllerGraphBinding,
	policy ControllerPolicy,
) (ControllerTransferExperiment, error) {
	m0EventSHA256, m0PacketSHA256, err := latestM0ReviewBinding(record)
	if err != nil {
		return ControllerTransferExperiment{}, err
	}

	matchCount := 0
	if graph != nil {
		matchCount = len(graph.MatchedCaseIDs)
	}
	ownerGraphHoldoutBindingOK := graph == nil || graph.GraphScope != GraphScopeOwnerLocal ||
		(graph.NormalizerBindingStatus == "SCRIPT_HASH_PINNED" && validSHA256(graph.NormalizerScriptSHA256))
	heldOutCandidate := status.M0 == string(ReviewYes) && graph != nil && matchCount == 0 &&
		ownerGraphHoldoutBindingOK && status.Lifecycle != "PAUSED" && status.AttemptsStarted == 0

	blockers := make([]string, 0, 8)
	if status.M0 != string(ReviewYes) {
		blockers = append(blockers, "M0_REVIEW_YES_REQUIRED")
	}
	if graph == nil {
		blockers = append(blockers, "EXACT_KNOWLEDGE_GRAPH_SEARCH_REQUIRED")
	} else {
		blockers = append(blockers, "RELATED_LEMMA_RETRIEVAL_NOT_WIRED_EXACT_LOOKUP_ONLY")
		if graph.GraphScope == GraphScopeOwnerLocal && !ownerGraphHoldoutBindingOK {
			blockers = append(blockers, "OWNER_GRAPH_NORMALIZER_BINDING_REQUIRED_FOR_HOLDOUT")
		}
		if matchCount > 0 {
			blockers = append(blockers, "EXACT_GRAPH_MATCH_TARGET_NOT_HELD_OUT")
		}
	}
	if status.Lifecycle == "PAUSED" {
		blockers = append(blockers, "CASE_PAUSED")
	}
	if status.AttemptsStarted > 0 {
		blockers = append(blockers, "TARGET_ALREADY_ATTEMPTED")
	}
	if !policy.AllowLocalModelCalls {
		blockers = append(blockers, "LOCAL_MODEL_CALLS_DISABLED")
	} else {
		blockers = append(blockers, "PROPOSER_AND_CHECKER_WORKERS_NOT_WIRED")
	}
	if !policy.AllowLeanRuns {
		blockers = append(blockers, "LEAN_RUNS_DISABLED")
	} else if policy.MaxLeanAttempts == 0 {
		blockers = append(blockers, "LEAN_ATTEMPT_BUDGET_ZERO")
	}
	if policy.MaxWallTimeSeconds < 600 {
		blockers = append(blockers, "POLICY_WALL_TIME_BELOW_TRANSFER_REQUIREMENT")
	}
	if policy.MaxCandidates < 64 {
		blockers = append(blockers, "POLICY_CANDIDATE_CAP_BELOW_TRANSFER_REQUIREMENT")
	}
	if policy.MaxLeanAttempts < 1 {
		blockers = append(blockers, "POLICY_LEAN_ATTEMPT_CAP_BELOW_TRANSFER_REQUIREMENT")
	}
	blockers = append(blockers, "LEAN_SNAPSHOT_SHA256_REQUIRED")
	blockers = append(blockers, "SEPARATE_ONE_ATTEMPT_AUTHORIZATION_REQUIRED_PER_ARM")
	sort.Strings(blockers)

	statusLabel := "BLOCKED_TARGET_PREREQUISITES"
	if heldOutCandidate {
		statusLabel = "BLOCKED_RETRIEVAL_OR_WORKERS"
	}
	design := ControllerTransferExperiment{
		SchemaVersion:          ControllerTransferExperimentSchemaVersion,
		Status:                 statusLabel,
		CaseID:                 record.CaseID,
		Binding:                record.Binding,
		M0ReviewEventSHA256:    m0EventSHA256,
		M0PacketSHA256:         m0PacketSHA256,
		GraphSearch:            graph,
		ExactGraphMatchCount:   matchCount,
		HeldOutTargetCandidate: heldOutCandidate,
		Arms: []ControllerTransferArm{
			{Name: "BASELINE", GraphContext: "None; same exact statement, candidate budget, wall-time budget, and pinned Lean snapshot."},
			{Name: "LIBRARY", GraphContext: "MathCase knowledge context; current graph adapter supports exact Lean-statement lookup only."},
		},
		EqualWallTimeBudgetSeconds: 600,
		EqualCandidateCapPerArm:    64,
		EqualLeanAttemptCapPerArm:  1,
		SameLeanSnapshotRequired:   true,
		PrimaryMetric:              "Per target and arm: binary Lean-kernel acceptance within 600 seconds and at most 64 candidates; timeouts and failures score zero.",
		AggregateComparison:        "Report library-minus-baseline pass-rate difference plus paired wins, ties, and losses; do not claim benefit from one target.",
		ExecutionAuthorized:        false,
		CanStartProofAttempt:       false,
		Blockers:                   blockers,
	}
	preimage, err := json.Marshal(design)
	if err != nil {
		return ControllerTransferExperiment{}, fmt.Errorf("researchctl: encode transfer design preimage: %w", err)
	}
	design.DesignID = "tx-" + sha256Hex(preimage)
	return design, nil
}

func latestM0ReviewBinding(record Record) (eventSHA256, packetSHA256 string, err error) {
	for index := len(record.Events) - 1; index >= 0; index-- {
		event := record.Events[index]
		if event.Kind != EventM0Reviewed {
			continue
		}
		var payload m0Payload
		if err := json.Unmarshal(event.Payload, &payload); err != nil {
			return "", "", fmt.Errorf("researchctl: decode M0 review event %d for transfer design: %w", event.Sequence, err)
		}
		return event.EventHash, payload.ReviewPacketSHA256, nil
	}
	return "", "", nil
}
