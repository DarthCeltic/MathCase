package domain

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"strings"
)

const (
	M7StudentTaskSetSchemaV1       = "mathcase-m7-student-task-set-v1"
	M7StudentAttemptOutputSchemaV2 = "mathcase-m7-student-attempt-v2"
	M7StudentGradingSchemaV1       = "mathcase-m7-student-grading-v1"
)

// M7StudentTaskSetV1 is frozen before learner calls. Each scored milestone
// names a Lean proposition so a checker can compile a returned proof term;
// no answer key or numeric score is supplied by the learner model.
type M7StudentTaskSetV1 struct {
	SchemaVersion        string                     `json:"schema_version"`
	Source               M7StudentSourceV1          `json:"source"`
	AnswerKeyPath        string                     `json:"answer_key_path"`
	AnswerKeySHA256      string                     `json:"answer_key_sha256"`
	AnswerKeyCheckPath   string                     `json:"answer_key_check_path"`
	AnswerKeyCheckSHA256 string                     `json:"answer_key_check_sha256"`
	ProviderID           string                     `json:"provider_id"`
	Endpoint             string                     `json:"endpoint"`
	ModelID              string                     `json:"model_id"`
	ModelVersion         string                     `json:"model_version"`
	ExpositionText       string                     `json:"exposition_text"`
	ExpositionSHA256     string                     `json:"exposition_sha256"`
	SystemPrompt         string                     `json:"system_prompt"`
	MaxTokens            int                        `json:"max_tokens"`
	Temperature          float64                    `json:"temperature"`
	AdditionalFields     map[string]json.RawMessage `json:"additional_fields,omitempty"`
	RandomizationSeed    string                     `json:"randomization_seed"`
	TrialPlan            []M7StudentTrialPlanV1     `json:"trial_plan"`
	Tasks                []M7StudentTaskV1          `json:"tasks"`
}

type M7StudentTrialPlanV1 struct {
	TrialID            string `json:"trial_id"`
	TaskID             string `json:"task_id"`
	BaselineSequence   int    `json:"baseline_sequence"`
	ExpositionSequence int    `json:"exposition_sequence"`
}

type M7StudentAnswerKeySetV1 struct {
	SchemaVersion string                 `json:"schema_version"`
	Keys          []M7StudentAnswerKeyV1 `json:"keys"`
}

type M7StudentAnswerKeyV1 struct {
	TaskID string `json:"task_id"`
	ItemID string `json:"item_id"`
	Proof  string `json:"proof"`
}

type M7StudentAnswerKeyCheckSetV1 struct {
	SchemaVersion string                      `json:"schema_version"`
	Status        string                      `json:"status"`
	Checks        []M7StudentAnswerKeyCheckV1 `json:"checks"`
}

type M7StudentAnswerKeyCheckV1 struct {
	TaskID        string `json:"task_id"`
	ItemID        string `json:"item_id"`
	EvidenceID    string `json:"evidence_id"`
	ReceiptPath   string `json:"receipt_path"`
	ReceiptSHA256 string `json:"receipt_sha256"`
	KernelPassed  bool   `json:"kernel_passed"`
	AxiomsPassed  bool   `json:"axioms_passed"`
}

// M7StudentSourceV1 pins the exposition's exact formal target to a source file
// retained beside the learner evidence. The task set still requires separate
// human validation before collection; this anchor prevents silent source swap.
type M7StudentSourceV1 struct {
	ProblemID       string `json:"problem_id"`
	Statement       string `json:"statement"`
	LeanStatement   string `json:"lean_statement"`
	SourcePath      string `json:"source_path"`
	SourceSHA256    string `json:"source_sha256"`
	Declaration     string `json:"declaration"`
	StatementSHA256 string `json:"statement_sha256"`
}

type M7StudentTaskV1 struct {
	ID                string                `json:"id"`
	TaskClass         M7StudentTaskClass    `json:"task_class"`
	SourceDeclaration string                `json:"source_declaration"`
	Prompt            string                `json:"prompt"`
	Items             []M7StudentTaskItemV1 `json:"items"`
}

// Digest returns the canonical hash for one frozen learner task.
func (t M7StudentTaskV1) Digest() string {
	return digestM7StudentTask(t)
}

// M7StudentRunInputV1 binds the exact learner request to the task-set snapshot,
// matched trial, and randomized arm named by its output.
type M7StudentRunInputV1 struct {
	Model            string                     `json:"model"`
	Messages         []M7StudentChatMessageV1   `json:"messages"`
	MaxTokens        int                        `json:"max_tokens"`
	Temperature      float64                    `json:"temperature"`
	AdditionalFields map[string]json.RawMessage `json:"-"`
}

func (input *M7StudentRunInputV1) UnmarshalJSON(data []byte) error {
	type core M7StudentRunInputV1
	var decoded core
	if err := json.Unmarshal(data, &decoded); err != nil {
		return err
	}
	var fields map[string]json.RawMessage
	if err := json.Unmarshal(data, &fields); err != nil {
		return err
	}
	for _, name := range []string{"model", "messages", "max_tokens", "temperature"} {
		delete(fields, name)
	}
	*input = M7StudentRunInputV1(decoded)
	input.AdditionalFields = fields
	return nil
}

type M7StudentChatMessageV1 struct {
	Role    string `json:"role"`
	Content string `json:"content"`
}

type M7StudentTaskItemV1 struct {
	ID              string `json:"id"`
	Prompt          string `json:"prompt"`
	ProblemID       string `json:"problem_id"`
	Statement       string `json:"statement"`
	LeanStatement   string `json:"lean_statement"`
	SourcePath      string `json:"source_path"`
	SourceSHA256    string `json:"source_sha256"`
	SourceDecl      string `json:"source_declaration"`
	StatementSHA256 string `json:"statement_sha256"`
	Points          int    `json:"points"`
}

type M7StudentProofV1 struct {
	ItemID string `json:"item_id"`
	Proof  string `json:"proof"`
}

type M7StudentResponseEnvelopeV1 struct {
	Status  string             `json:"status"`
	Proofs  []M7StudentProofV1 `json:"proofs,omitempty"`
	Refusal string             `json:"refusal,omitempty"`
}

type M7StudentResponseStatus string

const (
	M7StudentResponseComplete  M7StudentResponseStatus = "COMPLETE"
	M7StudentResponseMalformed M7StudentResponseStatus = "MALFORMED"
	M7StudentResponseRefused   M7StudentResponseStatus = "REFUSED"
	M7StudentResponseTimeout   M7StudentResponseStatus = "TIMED_OUT"
	M7StudentResponseError     M7StudentResponseStatus = "PROVIDER_ERROR"
)

// M7StudentAttemptOutputV2 retains the exact provider response bytes. The
// parsed envelope and Lean receipts are separately bound and rechecked by the
// audit; serializing a parsed struct is never mislabeled as the raw response.
type M7StudentAttemptOutputV2 struct {
	SchemaVersion  string                      `json:"schema_version"`
	Context        M7OutputContext             `json:"context"`
	TrialID        string                      `json:"trial_id"`
	TaskID         string                      `json:"task_id"`
	TaskClass      M7StudentTaskClass          `json:"task_class"`
	Arm            M7StudentArm                `json:"arm"`
	Sequence       int                         `json:"sequence"`
	Attempts       []M7StudentResponseRecordV1 `json:"attempts"`
	GradingReceipt M7StudentGradingReceiptV1   `json:"grading_receipt"`
}

type M7StudentResponseRecordV1 struct {
	AttemptIndex  int                     `json:"attempt_index"`
	Status        M7StudentResponseStatus `json:"status"`
	RawResponse   []byte                  `json:"raw_response,omitempty"`
	ProviderError string                  `json:"provider_error,omitempty"`
	CheckReceipts []M7StudentLeanCheckV1  `json:"check_receipts"`
}

type M7StudentLeanCheckV1 struct {
	ItemID       string `json:"item_id"`
	CheckStatus  string `json:"check_status"`
	ReceiptBytes []byte `json:"receipt_bytes,omitempty"`
	FailureNote  string `json:"failure_note,omitempty"`
}

type M7StudentGradingReceiptV1 struct {
	SchemaVersion  string                    `json:"schema_version"`
	CheckerID      string                    `json:"checker_id"`
	CheckerVersion string                    `json:"checker_version"`
	TaskSetSHA256  string                    `json:"task_set_sha256"`
	TaskSHA256     string                    `json:"task_sha256"`
	Attempts       []M7StudentAttemptGradeV1 `json:"attempts"`
}

type M7StudentAttemptGradeV1 struct {
	AttemptIndex   int                     `json:"attempt_index"`
	ResponseSHA256 string                  `json:"response_sha256,omitempty"`
	Status         M7StudentResponseStatus `json:"status"`
	Items          []M7StudentItemGradeV1  `json:"items"`
	Score          float64                 `json:"score"`
}

type M7StudentItemGradeV1 struct {
	ItemID                string `json:"item_id"`
	CheckStatus           string `json:"check_status"`
	ProofSHA256           string `json:"proof_sha256,omitempty"`
	LeanReceiptEvidenceID string `json:"lean_receipt_evidence_id,omitempty"`
	LeanReceiptSHA256     string `json:"lean_receipt_sha256,omitempty"`
	AwardedPoints         int    `json:"awarded_points"`
	MaxPoints             int    `json:"max_points"`
}

func (s M7StudentTaskSetV1) Digest() (string, error) {
	if err := s.Validate(); err != nil {
		return "", err
	}
	data, err := json.Marshal(s)
	if err != nil {
		return "", err
	}
	digest := sha256.Sum256(data)
	return hex.EncodeToString(digest[:]), nil
}

func (s M7StudentTaskSetV1) Validate() error {
	if s.SchemaVersion != M7StudentTaskSetSchemaV1 || len(s.Tasks) == 0 {
		return errors.New("m7 student evidence: unsupported or empty frozen task set")
	}
	if strings.TrimSpace(s.ProviderID) == "" || strings.TrimSpace(s.Endpoint) == "" ||
		strings.TrimSpace(s.ModelID) == "" || strings.TrimSpace(s.ModelVersion) == "" || strings.TrimSpace(s.ExpositionText) == "" ||
		!validSHA256(s.ExpositionSHA256) || sha256HexM7([]byte(s.ExpositionText)) != s.ExpositionSHA256 || strings.TrimSpace(s.SystemPrompt) == "" ||
		strings.TrimSpace(s.AnswerKeyPath) == "" || strings.Contains(s.AnswerKeyPath, "\\") || !validSHA256(s.AnswerKeySHA256) ||
		strings.TrimSpace(s.AnswerKeyCheckPath) == "" || strings.Contains(s.AnswerKeyCheckPath, "\\") || !validSHA256(s.AnswerKeyCheckSHA256) ||
		s.MaxTokens <= 0 || s.Temperature < 0 || s.Temperature > 2 ||
		strings.TrimSpace(s.RandomizationSeed) == "" || len(s.TrialPlan) != len(s.Tasks) {
		return errors.New("m7 student evidence: frozen learner model and decoding configuration are required")
	}
	for name, value := range s.AdditionalFields {
		if name == "" || value == nil || !json.Valid(value) {
			return errors.New("m7 student evidence: frozen provider option is invalid")
		}
	}
	statementSHA, err := ProblemStatementDigest(s.Source.ProblemID, s.Source.Statement, s.Source.LeanStatement)
	if err != nil || strings.TrimSpace(s.Source.Declaration) == "" || strings.TrimSpace(s.Source.SourcePath) == "" ||
		strings.Contains(s.Source.SourcePath, "\\") || !validSHA256(s.Source.SourceSHA256) ||
		!validSHA256(s.Source.StatementSHA256) || statementSHA != s.Source.StatementSHA256 {
		return errors.New("m7 student evidence: exact source problem, statement, path, declaration, and digests are required")
	}
	seen := make(map[string]struct{}, len(s.Tasks))
	taskIDs := make(map[string]struct{}, len(s.Tasks))
	classes := map[M7StudentTaskClass]bool{}
	for _, task := range s.Tasks {
		if err := validateM7StudentTask(task); err != nil {
			return err
		}
		if _, duplicate := seen[task.ID]; duplicate {
			return fmt.Errorf("m7 student evidence: duplicate task ID %q", task.ID)
		}
		seen[task.ID] = struct{}{}
		taskIDs[task.ID] = struct{}{}
		classes[task.TaskClass] = true
	}
	if !classes[M7StudentTarget] || !classes[M7StudentTransfer] {
		return errors.New("m7 student evidence: frozen task set requires both target and held-out transfer tasks")
	}
	trialIDs, plannedTasks, sequences := map[string]struct{}{}, map[string]struct{}{}, map[int]struct{}{}
	for _, plan := range s.TrialPlan {
		if strings.TrimSpace(plan.TrialID) == "" || strings.TrimSpace(plan.TaskID) == "" ||
			plan.BaselineSequence <= 0 || plan.ExpositionSequence <= 0 || plan.BaselineSequence == plan.ExpositionSequence {
			return errors.New("m7 student evidence: frozen trial plan has invalid trial, task, or sequence values")
		}
		if _, ok := taskIDs[plan.TaskID]; !ok {
			return fmt.Errorf("m7 student evidence: trial plan references unknown task %q", plan.TaskID)
		}
		if _, duplicate := plannedTasks[plan.TaskID]; duplicate {
			return fmt.Errorf("m7 student evidence: task %q occurs more than once in the trial plan", plan.TaskID)
		}
		plannedTasks[plan.TaskID] = struct{}{}
		if _, duplicate := trialIDs[plan.TrialID]; duplicate {
			return fmt.Errorf("m7 student evidence: duplicate trial ID %q", plan.TrialID)
		}
		trialIDs[plan.TrialID] = struct{}{}
		for _, sequence := range []int{plan.BaselineSequence, plan.ExpositionSequence} {
			if _, duplicate := sequences[sequence]; duplicate {
				return fmt.Errorf("m7 student evidence: duplicate frozen call sequence %d", sequence)
			}
			sequences[sequence] = struct{}{}
		}
	}
	if len(plannedTasks) != len(taskIDs) {
		return errors.New("m7 student evidence: every frozen task must have exactly one matched trial")
	}
	for sequence := 1; sequence <= 2*len(s.Tasks); sequence++ {
		if _, ok := sequences[sequence]; !ok {
			return errors.New("m7 student evidence: frozen call sequence must be contiguous")
		}
	}
	return nil
}

func sha256HexM7(value []byte) string {
	digest := sha256.Sum256(value)
	return hex.EncodeToString(digest[:])
}

func validateM7StudentTask(task M7StudentTaskV1) error {
	if strings.TrimSpace(task.ID) == "" || strings.ContainsAny(task.ID, "\x00\r\n") ||
		(task.TaskClass != M7StudentTarget && task.TaskClass != M7StudentTransfer) ||
		strings.TrimSpace(task.SourceDeclaration) == "" || strings.TrimSpace(task.Prompt) == "" || len(task.Items) == 0 {
		return errors.New("m7 student evidence: task requires an ID, class, prompt, and formal proof milestones")
	}
	seen := make(map[string]struct{}, len(task.Items))
	for _, item := range task.Items {
		if strings.TrimSpace(item.ID) == "" || strings.ContainsAny(item.ID, "\x00\r\n") ||
			strings.TrimSpace(item.Prompt) == "" || strings.TrimSpace(item.ProblemID) == "" ||
			strings.TrimSpace(item.Statement) == "" || strings.TrimSpace(item.LeanStatement) == "" || item.Points <= 0 ||
			strings.TrimSpace(item.SourcePath) == "" || strings.Contains(item.SourcePath, "\\") ||
			!validSHA256(item.SourceSHA256) || strings.TrimSpace(item.SourceDecl) == "" || !validSHA256(item.StatementSHA256) {
			return fmt.Errorf("m7 student evidence: task %q contains an incomplete Lean milestone", task.ID)
		}
		statementSHA, err := ProblemStatementDigest(item.ProblemID, item.Statement, item.LeanStatement)
		if err != nil || statementSHA != item.StatementSHA256 {
			return fmt.Errorf("m7 student evidence: task %q milestone %q statement digest mismatch", task.ID, item.ID)
		}
		if _, duplicate := seen[item.ID]; duplicate {
			return fmt.Errorf("m7 student evidence: task %q duplicates milestone %q", task.ID, item.ID)
		}
		seen[item.ID] = struct{}{}
	}
	return nil
}

func digestM7StudentTask(task M7StudentTaskV1) string {
	data, _ := json.Marshal(task)
	digest := sha256.Sum256(data)
	return hex.EncodeToString(digest[:])
}
