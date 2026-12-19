package researchctl

import (
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"strings"
	"time"
)

const LocalControllerRunSchemaVersion = "mathcase-local-controller-run-v1"
const LocalControllerRunEnvelopeSchemaVersion = "mathcase-local-controller-run-envelope-v1"

type LocalControllerRoleState string

const (
	LocalRoleCompleted LocalControllerRoleState = "COMPLETED"
	LocalRoleBlocked   LocalControllerRoleState = "BLOCKED"
	LocalRoleFailed    LocalControllerRoleState = "FAILED_LOCAL"
)

// LocalControllerRoleResult records one deterministic local role result.
// A completed designer means it produced a protocol draft, not that a
// comparison ran or the protocol is executable.
type LocalControllerRoleResult struct {
	Role          ControllerRole           `json:"role"`
	State         LocalControllerRoleState `json:"state"`
	Summary       string                   `json:"summary,omitempty"`
	Blockers      []string                 `json:"blockers,omitempty"`
	Output        json.RawMessage          `json:"output,omitempty"`
	OutputSHA256  string                   `json:"output_sha256,omitempty"`
	Failure       string                   `json:"failure,omitempty"`
	FailureSHA256 string                   `json:"failure_sha256,omitempty"`
}

// LocalControllerEffects makes the no-attempt boundary explicit in every
// local role-run receipt.
type LocalControllerEffects struct {
	LocalWorkersInvoked int `json:"local_workers_invoked"`
	ModelCalls          int `json:"model_calls"`
	ProviderCalls       int `json:"provider_calls"`
	NetworkRequests     int `json:"network_requests"`
	LeanRuns            int `json:"lean_runs"`
	ProofAttempts       int `json:"proof_attempts"`
	EvidenceAppends     int `json:"evidence_appends"`
	M4Transitions       int `json:"m4_transitions"`
}

// LocalControllerRunReceipt binds deterministic local role work to one
// immutable case head and its read-only preflight plan.
type LocalControllerRunReceipt struct {
	SchemaVersion              string                      `json:"schema_version"`
	RunID                      string                      `json:"run_id"`
	CaseID                     string                      `json:"case_id"`
	Binding                    CaseBinding                 `json:"binding"`
	StartedAtUTC               time.Time                   `json:"started_at_utc"`
	InputEventCount            int                         `json:"input_event_count"`
	InputHeadEventSHA256       string                      `json:"input_head_event_sha256"`
	StatusBefore               Status                      `json:"status_before"`
	StatusAfter                Status                      `json:"status_after"`
	PreflightPlan              ControllerPlan              `json:"preflight_plan"`
	PreflightPlanSHA256        string                      `json:"preflight_plan_sha256"`
	RoleResults                []LocalControllerRoleResult `json:"role_results"`
	Effects                    LocalControllerEffects      `json:"effects"`
	ControllerExecutionStarted bool                        `json:"controller_execution_started"`
	ProofAttemptStarted        bool                        `json:"proof_attempt_started"`
}

type localExperimentDesignOutput struct {
	SchemaVersion string                       `json:"schema_version"`
	Design        ControllerTransferExperiment `json:"design"`
	Disposition   string                       `json:"disposition"`
	ExecutionNote string                       `json:"execution_note"`
}

type localEvidenceAuditOutput struct {
	SchemaVersion          string      `json:"schema_version"`
	CaseID                 string      `json:"case_id"`
	Binding                CaseBinding `json:"binding"`
	EventCount             int         `json:"event_count"`
	HeadEventSHA256        string      `json:"head_event_sha256"`
	M0Status               string      `json:"m0_status"`
	M4Status               string      `json:"m4_status"`
	AttemptsStarted        int         `json:"attempts_started"`
	FailuresRecorded       int         `json:"failures_recorded"`
	ExactGraphMatchCount   int         `json:"exact_graph_match_count"`
	GraphSearchEventSHA256 string      `json:"graph_search_event_sha256,omitempty"`
	PreflightPlanSHA256    string      `json:"preflight_plan_sha256"`
}

// RunLocalController invokes only deterministic local experiment-design and
// evidence-audit workers. Model roles and Lean formalization stay blocked.
// It never appends to the case event chain or starts a proof attempt.
func RunLocalController(record Record, at time.Time) (LocalControllerRunReceipt, error) {
	if err := record.Validate(); err != nil {
		return LocalControllerRunReceipt{}, fmt.Errorf("researchctl: validate local controller input: %w", err)
	}
	if at.IsZero() {
		return LocalControllerRunReceipt{}, errors.New("researchctl: local controller run time is required")
	}
	status, err := record.Status()
	if err != nil {
		return LocalControllerRunReceipt{}, fmt.Errorf("researchctl: derive local controller input status: %w", err)
	}
	if status.Lifecycle == "PAUSED" {
		return LocalControllerRunReceipt{}, errors.New("researchctl: local controller refuses to run a paused case")
	}

	plan, err := BuildControllerPlan(record, OfflineControllerPolicy())
	if err != nil {
		return LocalControllerRunReceipt{}, fmt.Errorf("researchctl: build local controller preflight: %w", err)
	}
	planBytes, err := json.Marshal(plan)
	if err != nil {
		return LocalControllerRunReceipt{}, fmt.Errorf("researchctl: encode local controller preflight: %w", err)
	}

	receipt := LocalControllerRunReceipt{
		SchemaVersion:        LocalControllerRunSchemaVersion,
		CaseID:               record.CaseID,
		Binding:              record.Binding,
		StartedAtUTC:         at.UTC(),
		InputEventCount:      len(record.Events),
		InputHeadEventSHA256: record.Events[len(record.Events)-1].EventHash,
		StatusBefore:         status,
		StatusAfter:          status,
		PreflightPlan:        plan,
		PreflightPlanSHA256:  sha256Hex(planBytes),
		RoleResults:          make([]LocalControllerRoleResult, 0, 5),
	}
	receipt.RoleResults = append(receipt.RoleResults,
		blockLocalControllerRole(RoleProposer, plan.Stages[0].Blockers, "Model access is disabled by the local-only policy."),
		blockLocalControllerRole(RoleAdversarialChecker, plan.Stages[1].Blockers, "Model access is disabled by the local-only policy."),
	)

	designPrerequisites := localDesignPrerequisiteBlockers(plan)
	if len(designPrerequisites) > 0 {
		receipt.RoleResults = append(receipt.RoleResults,
			blockLocalControllerRole(RoleExperimentDesigner, designPrerequisites, "Protocol generation waits for reviewed and searched input."),
		)
	} else {
		design := localExperimentDesignOutput{
			SchemaVersion: "mathcase-local-transfer-design-output-v1",
			Design:        plan.TransferExperiment,
			Disposition:   "PROTOCOL_DRAFTED",
			ExecutionNote: "No learner, model, provider, network, or Lean run was started.",
		}
		receipt.RoleResults = append(receipt.RoleResults, completeLocalControllerRole(
			RoleExperimentDesigner,
			"Prepared a graph-bound transfer protocol draft; the comparison was not run.",
			design,
		))
	}

	receipt.RoleResults = append(receipt.RoleResults,
		blockLocalControllerRole(RoleFormalizationWorker,
			[]string{"LEAN_RUNS_DISABLED", "SEPARATE_ATTEMPT_AUTHORIZATION_REQUIRED"},
			"Formalization remains blocked; this run does not invoke Lean."),
	)
	audit, auditErr := auditLocalControllerEvidence(record, plan, receipt.PreflightPlanSHA256)
	if auditErr != nil {
		receipt.RoleResults = append(receipt.RoleResults, failedLocalControllerRole(RoleEvidenceAuditor, auditErr))
	} else {
		receipt.RoleResults = append(receipt.RoleResults, completeLocalControllerRole(
			RoleEvidenceAuditor,
			"Revalidated the immutable case chain, derived status, graph binding, and preflight plan.",
			audit,
		))
	}

	for _, result := range receipt.RoleResults {
		if result.Role == RoleExperimentDesigner || result.Role == RoleEvidenceAuditor {
			if result.State == LocalRoleCompleted || result.State == LocalRoleFailed {
				receipt.Effects.LocalWorkersInvoked++
			}
		}
	}
	receipt.ControllerExecutionStarted = receipt.Effects.LocalWorkersInvoked > 0
	runID, err := localControllerRunID(receipt)
	if err != nil {
		return LocalControllerRunReceipt{}, err
	}
	receipt.RunID = runID
	if err := ValidateLocalControllerRunReceipt(receipt); err != nil {
		return LocalControllerRunReceipt{}, fmt.Errorf("researchctl: validate generated local controller receipt: %w", err)
	}
	return receipt, nil
}

// ValidateLocalControllerRun checks the receipt against the exact immutable
// case record and deterministically reconstructs its role outputs.
func ValidateLocalControllerRun(record Record, receipt LocalControllerRunReceipt) error {
	if err := ValidateLocalControllerRunReceipt(receipt); err != nil {
		return err
	}
	expected, err := RunLocalController(record, receipt.StartedAtUTC)
	if err != nil {
		return fmt.Errorf("researchctl: reconstruct local controller run: %w", err)
	}
	expectedBytes, err := json.Marshal(expected)
	if err != nil {
		return fmt.Errorf("researchctl: encode reconstructed local controller run: %w", err)
	}
	actualBytes, err := json.Marshal(receipt)
	if err != nil {
		return fmt.Errorf("researchctl: encode local controller receipt: %w", err)
	}
	if !bytes.Equal(expectedBytes, actualBytes) {
		return errors.New("researchctl: local controller receipt does not match the exact case and deterministic role outputs")
	}
	return nil
}

// ValidateLocalControllerRunReceipt verifies the self-contained hash bindings
// and local-only effect boundary before a receipt is stored.
func ValidateLocalControllerRunReceipt(receipt LocalControllerRunReceipt) error {
	if receipt.SchemaVersion != LocalControllerRunSchemaVersion ||
		!strings.HasPrefix(receipt.CaseID, "mc-") ||
		!validSHA256(strings.TrimPrefix(receipt.CaseID, "mc-")) ||
		!validSHA256(receipt.InputHeadEventSHA256) ||
		!validSHA256(receipt.PreflightPlanSHA256) ||
		receipt.StartedAtUTC.IsZero() || receipt.InputEventCount < 1 {
		return errors.New("researchctl: local controller receipt identity or binding is invalid")
	}
	if err := receipt.Binding.Validate(); err != nil {
		return err
	}
	expectedCaseID, err := receipt.Binding.CaseID()
	if err != nil || receipt.CaseID != expectedCaseID {
		return errors.New("researchctl: local controller receipt case binding does not match")
	}
	beforeBytes, err := json.Marshal(receipt.StatusBefore)
	if err != nil {
		return err
	}
	afterBytes, err := json.Marshal(receipt.StatusAfter)
	if err != nil {
		return err
	}
	if !bytes.Equal(beforeBytes, afterBytes) {
		return errors.New("researchctl: local controller run changed case status")
	}
	plan := receipt.PreflightPlan
	if plan.SchemaVersion != ControllerPlanSchemaVersion || plan.Mode != "READ_ONLY_PLAN" ||
		plan.CaseID != receipt.CaseID || plan.Binding != receipt.Binding ||
		plan.Policy != OfflineControllerPolicy() || plan.CanStartProofAttempt || plan.ExecutionStarted {
		return errors.New("researchctl: local controller preflight is not bound to the offline case")
	}
	planBytes, err := json.Marshal(plan)
	if err != nil {
		return err
	}
	if sha256Hex(planBytes) != receipt.PreflightPlanSHA256 {
		return errors.New("researchctl: local controller preflight hash mismatch")
	}
	if len(plan.Stages) != 5 || len(receipt.RoleResults) != 5 {
		return errors.New("researchctl: local controller receipt must include all five role stages")
	}
	wantedRoles := []ControllerRole{
		RoleProposer, RoleAdversarialChecker, RoleExperimentDesigner,
		RoleFormalizationWorker, RoleEvidenceAuditor,
	}
	localWorkersInvoked := 0
	for index, result := range receipt.RoleResults {
		if result.Role != wantedRoles[index] || plan.Stages[index].Role != wantedRoles[index] {
			return errors.New("researchctl: local controller receipt role order is invalid")
		}
		if result.State != LocalRoleCompleted && result.State != LocalRoleBlocked && result.State != LocalRoleFailed {
			return fmt.Errorf("researchctl: local controller role %s has an unknown state", result.Role)
		}
		switch result.State {
		case LocalRoleBlocked:
			if len(result.Blockers) == 0 || len(result.Output) != 0 || result.OutputSHA256 != "" ||
				result.Failure != "" || result.FailureSHA256 != "" {
				return fmt.Errorf("researchctl: blocked local role %s has inconsistent evidence", result.Role)
			}
		case LocalRoleCompleted:
			var compactOutput bytes.Buffer
			if len(result.Output) == 0 || !validSHA256(result.OutputSHA256) ||
				json.Compact(&compactOutput, result.Output) != nil ||
				sha256Hex(compactOutput.Bytes()) != result.OutputSHA256 ||
				result.Failure != "" || result.FailureSHA256 != "" {
				return fmt.Errorf("researchctl: completed local role %s has inconsistent output binding", result.Role)
			}
			if result.Role == RoleExperimentDesigner || result.Role == RoleEvidenceAuditor {
				localWorkersInvoked++
			}
		case LocalRoleFailed:
			if result.Failure == "" || !validSHA256(result.FailureSHA256) ||
				sha256Hex([]byte(result.Failure)) != result.FailureSHA256 || len(result.Output) != 0 {
				return fmt.Errorf("researchctl: failed local role %s has inconsistent failure binding", result.Role)
			}
			if result.Role == RoleExperimentDesigner || result.Role == RoleEvidenceAuditor {
				localWorkersInvoked++
			}
		}
	}
	if receipt.RoleResults[0].State != LocalRoleBlocked ||
		receipt.RoleResults[1].State != LocalRoleBlocked ||
		receipt.RoleResults[3].State != LocalRoleBlocked {
		return errors.New("researchctl: offline model and Lean roles must remain blocked")
	}
	if receipt.StatusBefore.Lifecycle == "PAUSED" ||
		receipt.StatusBefore.AttemptsStarted != receipt.StatusAfter.AttemptsStarted ||
		receipt.StatusBefore.FailuresRecorded != receipt.StatusAfter.FailuresRecorded ||
		receipt.StatusBefore.M4 != receipt.StatusAfter.M4 ||
		plan.CaseStatus != receipt.StatusBefore {
		return errors.New("researchctl: local controller receipt crossed a pause, attempt, or gate boundary")
	}
	effects := receipt.Effects
	if effects.LocalWorkersInvoked != localWorkersInvoked ||
		effects.ModelCalls != 0 || effects.ProviderCalls != 0 || effects.NetworkRequests != 0 ||
		effects.LeanRuns != 0 || effects.ProofAttempts != 0 || effects.EvidenceAppends != 0 ||
		effects.M4Transitions != 0 || !receipt.ControllerExecutionStarted ||
		receipt.ProofAttemptStarted {
		return errors.New("researchctl: local controller receipt violates the no-side-effect boundary")
	}
	runID, err := localControllerRunID(receipt)
	if err != nil {
		return err
	}
	if receipt.RunID != runID {
		return errors.New("researchctl: local controller run ID does not bind its complete preimage")
	}
	return nil
}

func localControllerRunID(receipt LocalControllerRunReceipt) (string, error) {
	receipt.RunID = ""
	preimage, err := json.Marshal(receipt)
	if err != nil {
		return "", fmt.Errorf("researchctl: encode local controller run ID preimage: %w", err)
	}
	return "lcr-" + sha256Hex(preimage), nil
}

func blockLocalControllerRole(role ControllerRole, blockers []string, summary string) LocalControllerRoleResult {
	unique := make([]string, 0, len(blockers)+1)
	seen := make(map[string]struct{}, len(blockers)+1)
	for _, blocker := range blockers {
		if blocker == "" {
			continue
		}
		if _, ok := seen[blocker]; ok {
			continue
		}
		seen[blocker] = struct{}{}
		unique = append(unique, blocker)
	}
	if len(unique) == 0 {
		unique = append(unique, "ROLE_WORKER_UNAVAILABLE")
	}
	return LocalControllerRoleResult{Role: role, State: LocalRoleBlocked, Summary: summary, Blockers: unique}
}

func completeLocalControllerRole(role ControllerRole, summary string, output any) LocalControllerRoleResult {
	encoded, err := json.Marshal(output)
	if err != nil {
		return failedLocalControllerRole(role, err)
	}
	return LocalControllerRoleResult{
		Role: role, State: LocalRoleCompleted, Summary: summary,
		Output: encoded, OutputSHA256: sha256Hex(encoded),
	}
}

func failedLocalControllerRole(role ControllerRole, failure error) LocalControllerRoleResult {
	message := failure.Error()
	return LocalControllerRoleResult{
		Role: role, State: LocalRoleFailed,
		Summary: "Local role failed; the failure is preserved in this run receipt.",
		Failure: message, FailureSHA256: sha256Hex([]byte(message)),
	}
}

func localDesignPrerequisiteBlockers(plan ControllerPlan) []string {
	blockers := make([]string, 0, 3)
	if plan.CaseStatus.M0 != string(ReviewYes) {
		blockers = append(blockers, "M0_REVIEW_YES_REQUIRED")
	}
	if plan.KnowledgeSearch == nil {
		blockers = append(blockers, "EXACT_KNOWLEDGE_GRAPH_SEARCH_REQUIRED")
	}
	if plan.CaseStatus.AttemptsStarted > 0 {
		blockers = append(blockers, "CASE_ATTEMPT_BUDGET_ALREADY_CONSUMED_USE_NEW_CASE")
	}
	return blockers
}

func auditLocalControllerEvidence(
	record Record,
	plan ControllerPlan,
	planSHA256 string,
) (localEvidenceAuditOutput, error) {
	if err := record.Validate(); err != nil {
		return localEvidenceAuditOutput{}, fmt.Errorf("case chain validation failed: %w", err)
	}
	status, err := record.Status()
	if err != nil {
		return localEvidenceAuditOutput{}, fmt.Errorf("case status replay failed: %w", err)
	}
	replayedPlan, err := BuildControllerPlan(record, OfflineControllerPolicy())
	if err != nil {
		return localEvidenceAuditOutput{}, fmt.Errorf("preflight replay failed: %w", err)
	}
	expectedPlan, err := json.Marshal(replayedPlan)
	if err != nil {
		return localEvidenceAuditOutput{}, fmt.Errorf("encode replayed preflight failed: %w", err)
	}
	if sha256Hex(expectedPlan) != planSHA256 {
		return localEvidenceAuditOutput{}, errors.New("preflight replay hash changed during local role run")
	}
	if plan.CaseID != record.CaseID || plan.Binding != record.Binding ||
		plan.CaseStatus != status || plan.ExecutionStarted || plan.CanStartProofAttempt {
		return localEvidenceAuditOutput{}, errors.New("preflight identity or execution boundary does not match the case")
	}
	output := localEvidenceAuditOutput{
		SchemaVersion:       "mathcase-local-evidence-audit-output-v1",
		CaseID:              record.CaseID,
		Binding:             record.Binding,
		EventCount:          len(record.Events),
		HeadEventSHA256:     record.Events[len(record.Events)-1].EventHash,
		M0Status:            status.M0,
		M4Status:            status.M4,
		AttemptsStarted:     status.AttemptsStarted,
		FailuresRecorded:    status.FailuresRecorded,
		PreflightPlanSHA256: planSHA256,
	}
	if plan.KnowledgeSearch != nil {
		output.ExactGraphMatchCount = len(plan.KnowledgeSearch.MatchedCaseIDs)
		output.GraphSearchEventSHA256 = plan.KnowledgeSearch.EventSHA256
	}
	return output, nil
}
