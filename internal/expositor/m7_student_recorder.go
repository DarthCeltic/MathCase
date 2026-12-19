package expositor

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"strings"

	"github.com/DarthCeltic/MathCase/internal/domain"
	"github.com/DarthCeltic/MathCase/internal/provider"
	"github.com/DarthCeltic/MathCase/internal/solver"
)

const (
	m7StudentCheckerID      = "lean-kernel-milestone-checker"
	m7StudentCheckerVersion = "1"
	M7StudentLeanPass       = "LEAN_KERNEL_AND_AXIOMS_PASSED"
	M7StudentLeanRejected   = "LEAN_REJECTED_PROOF"
	M7StudentLeanTechnical  = "LEAN_TECHNICAL_FAILURE"
	M7StudentMissingProof   = "MISSING_PROOF_ZERO"
	M7StudentMalformedZero  = "MALFORMED_RESPONSE_ZERO"
)

// LeanM7StudentProofChecker runs each returned milestone in the configured
// immutable Lean sandbox and reopens the exact checker receipt. The verifier
// is paid-free local infrastructure; only learner/provider calls count against
// the pilot's provider budget.
type LeanM7StudentProofChecker struct {
	Verifier solver.LeanVerifier
}

// CheckM7StudentResponse preserves the provider's exact response bytes and
// adds one Lean receipt for every recognized proof item. Malformed or refused
// answers are retained as zero-score observations rather than discarded.
func CheckM7StudentResponse(
	ctx context.Context,
	task domain.M7StudentTaskV1,
	attemptIndex int,
	providerStatus domain.M7StudentResponseStatus,
	rawResponse []byte,
	providerError string,
	checker LeanM7StudentProofChecker,
) (domain.M7StudentResponseRecordV1, error) {
	record := domain.M7StudentResponseRecordV1{
		AttemptIndex:  attemptIndex,
		Status:        providerStatus,
		RawResponse:   append([]byte(nil), rawResponse...),
		ProviderError: providerError,
		CheckReceipts: []domain.M7StudentLeanCheckV1{},
	}
	if ctx == nil || attemptIndex < 1 {
		return record, errors.New("expositor: M7 learner response requires a context and positive attempt index")
	}
	switch providerStatus {
	case domain.M7StudentResponseTimeout, domain.M7StudentResponseError:
		if len(rawResponse) == 0 && strings.TrimSpace(providerError) == "" {
			return record, errors.New("expositor: M7 provider failure must retain raw output or a failure note")
		}
		return record, nil
	case domain.M7StudentResponseMalformed:
		if len(rawResponse) == 0 {
			return record, errors.New("expositor: malformed M7 response must retain the original response bytes")
		}
		return record, nil
	case domain.M7StudentResponseRefused:
		if len(rawResponse) == 0 {
			return record, errors.New("expositor: refused M7 response must retain the original response bytes")
		}
		_, envelope, providerRefusal, err := decodeM7StudentProviderResponse(rawResponse)
		if err != nil || (!providerRefusal && envelope.Status != "REFUSED") {
			return record, errors.New("expositor: refused M7 response must use the frozen refusal envelope")
		}
		return record, nil
	case domain.M7StudentResponseComplete:
	default:
		return record, fmt.Errorf("expositor: unsupported M7 provider response status %q", providerStatus)
	}
	_, envelope, providerRefusal, parseErr := decodeM7StudentProviderResponse(rawResponse)
	if parseErr != nil {
		record.Status = domain.M7StudentResponseMalformed
		return record, nil
	}
	if envelope.Status == "REFUSED" || providerRefusal {
		record.Status = domain.M7StudentResponseRefused
		return record, nil
	}
	proofs := make(map[string]string, len(envelope.Proofs))
	knownItems := make(map[string]struct{}, len(task.Items))
	for _, item := range task.Items {
		knownItems[item.ID] = struct{}{}
	}
	for _, proof := range envelope.Proofs {
		if _, known := knownItems[proof.ItemID]; !known || strings.TrimSpace(proof.Proof) == "" {
			record.Status = domain.M7StudentResponseMalformed
			return record, nil
		}
		if _, duplicate := proofs[proof.ItemID]; duplicate {
			record.Status = domain.M7StudentResponseMalformed
			return record, nil
		}
		proofs[proof.ItemID] = proof.Proof
	}
	for _, item := range task.Items {
		proof, found := proofs[item.ID]
		if !found {
			continue
		}
		check, err := checker.check(ctx, item, proof)
		if err != nil {
			return record, fmt.Errorf("expositor: authenticate Lean checker receipt for %s/%s: %w", task.ID, item.ID, err)
		}
		record.CheckReceipts = append(record.CheckReceipts, check)
	}
	return record, nil
}

// BuildM7StudentAttemptOutputV2 computes a receipt from the frozen task set,
// preserved response envelopes, and Lean receipts. Callers must bind the
// returned bytes to an M7RunReceiptV2 with the exact request and provider output.
func BuildM7StudentAttemptOutputV2(
	context domain.M7OutputContext,
	trialID string,
	taskID string,
	arm domain.M7StudentArm,
	taskSet domain.M7StudentTaskSetV1,
	attempts []domain.M7StudentResponseRecordV1,
	sequence ...int,
) (domain.M7StudentAttemptOutputV2, error) {
	task, found := m7StudentTask(taskSet, taskID)
	if !found {
		return domain.M7StudentAttemptOutputV2{}, fmt.Errorf("expositor: M7 student task %q is not frozen in the supplied task set", taskID)
	}
	if strings.TrimSpace(trialID) == "" || (arm != domain.M7ArmBaseline && arm != domain.M7ArmExposition) {
		return domain.M7StudentAttemptOutputV2{}, errors.New("expositor: M7 student trial and arm are required")
	}
	if len(sequence) != 1 || sequence[0] <= 0 {
		return domain.M7StudentAttemptOutputV2{}, errors.New("expositor: M7 student run requires its frozen call sequence")
	}
	plannedSequence := 0
	for _, plan := range taskSet.TrialPlan {
		if plan.TrialID != trialID || plan.TaskID != taskID {
			continue
		}
		if arm == domain.M7ArmBaseline {
			plannedSequence = plan.BaselineSequence
		} else {
			plannedSequence = plan.ExpositionSequence
		}
	}
	if plannedSequence == 0 || sequence[0] != plannedSequence {
		return domain.M7StudentAttemptOutputV2{}, errors.New("expositor: M7 student run does not match the frozen trial sequence")
	}
	output := domain.M7StudentAttemptOutputV2{
		SchemaVersion: domain.M7StudentAttemptOutputSchemaV2,
		Context:       context,
		TrialID:       trialID,
		TaskID:        taskID,
		TaskClass:     task.TaskClass,
		Arm:           arm,
		Sequence:      sequence[0],
		Attempts:      cloneM7StudentResponses(attempts),
	}
	grading, _, _, err := RecomputeM7StudentAttempt(taskSet, output)
	if err != nil {
		return domain.M7StudentAttemptOutputV2{}, err
	}
	output.GradingReceipt = grading
	return output, nil
}

// BuildM7StudentRunReceiptV2 binds exact provider wire artifacts and the
// deterministic attempt output to one student run. The caller persists each
// byte slice at its supplied immutable relative path before publishing the
// returned receipt in an M7 manifest.
func BuildM7StudentRunReceiptV2(
	callID string,
	runID string,
	providerCallID string,
	context domain.M7OutputContext,
	inputPath string,
	inputBytes []byte,
	providerResponsePath string,
	providerResponseBytes []byte,
	providerContentPath string,
	providerContentBytes []byte,
	providerCostReceiptPath string,
	providerCostReceiptBytes []byte,
	providerCostRunID string,
	providerCostLedgerPath string,
	providerCostLedgerBytes []byte,
	providerHTTPStatusCode int,
	providerTransportOutcome string,
	providerResponseTruncated bool,
	outputPath string,
	outputBytes []byte,
	model domain.M7ModelIdentity,
) (domain.M7RunReceiptV2, error) {
	for label, name := range map[string]string{
		"input": inputPath, "provider response": providerResponsePath,
		"provider content": providerContentPath, "provider cost receipt": providerCostReceiptPath,
		"provider cost ledger": providerCostLedgerPath, "output": outputPath,
	} {
		if err := validateEvidencePath(name); err != nil {
			return domain.M7RunReceiptV2{}, fmt.Errorf("expositor: M7 student %s path: %w", label, err)
		}
	}
	if len(inputBytes) == 0 || len(outputBytes) == 0 || len(providerCostReceiptBytes) == 0 || len(providerCostLedgerBytes) == 0 {
		return domain.M7RunReceiptV2{}, errors.New("expositor: M7 student receipt requires exact request, cost receipt/ledger, and attempt output bytes")
	}
	receipt := domain.M7RunReceiptV2{
		SchemaVersion: domain.M7RunReceiptSchemaV2, CallID: callID, RunID: runID,
		ProviderCallID: providerCallID, Role: domain.M7RunStudentAttempt, Context: context,
		InputPath: inputPath, InputSHA256: sha256Hex(inputBytes),
		ProviderResponsePath: providerResponsePath, ProviderResponseSHA256: sha256Hex(providerResponseBytes),
		ProviderContentPath: providerContentPath, ProviderContentSHA256: sha256Hex(providerContentBytes),
		ProviderCostReceiptPath: providerCostReceiptPath, ProviderCostReceiptSHA256: sha256Hex(providerCostReceiptBytes),
		ProviderCostRunID:      providerCostRunID,
		ProviderCostLedgerPath: providerCostLedgerPath, ProviderCostLedgerSHA256: sha256Hex(providerCostLedgerBytes),
		ProviderHTTPStatusCode: providerHTTPStatusCode, ProviderTransportOutcome: providerTransportOutcome,
		ProviderResponseTruncated: providerResponseTruncated,
		OutputSHA256:              sha256Hex(outputBytes), Model: model,
	}
	if err := receipt.Validate(); err != nil {
		return domain.M7RunReceiptV2{}, fmt.Errorf("expositor: validate M7 student run receipt: %w", err)
	}
	return receipt, nil
}

// BuildM7StudentRunInputV1 creates the exact task request that the provider
// adapter must submit and preserve as its authenticated run input. Exposition
// text is required only for the treatment arm.
func BuildM7StudentRunInputV1(
	context domain.M7OutputContext,
	trialID string,
	taskID string,
	arm domain.M7StudentArm,
	taskSet domain.M7StudentTaskSetV1,
	exposition string,
) (domain.M7StudentRunInputV1, error) {
	task, found := m7StudentTask(taskSet, taskID)
	if err := taskSet.Validate(); err != nil || !found {
		return domain.M7StudentRunInputV1{}, errors.New("expositor: M7 learner request requires a frozen task")
	}
	if strings.TrimSpace(trialID) == "" || (arm != domain.M7ArmBaseline && arm != domain.M7ArmExposition) {
		return domain.M7StudentRunInputV1{}, errors.New("expositor: M7 learner request requires a trial and valid arm")
	}
	planned := false
	for _, plan := range taskSet.TrialPlan {
		if plan.TrialID == trialID && plan.TaskID == taskID {
			planned = true
			break
		}
	}
	if !planned {
		return domain.M7StudentRunInputV1{}, errors.New("expositor: M7 learner request is absent from the frozen trial plan")
	}
	if (arm == domain.M7ArmBaseline && exposition != "") || (arm == domain.M7ArmExposition && strings.TrimSpace(exposition) == "") {
		return domain.M7StudentRunInputV1{}, errors.New("expositor: learner request exposition does not match its randomized arm")
	}
	if arm == domain.M7ArmExposition && exposition != taskSet.ExpositionText {
		return domain.M7StudentRunInputV1{}, errors.New("expositor: treatment text differs from the prospectively frozen exposition")
	}
	parts := []string{task.Prompt}
	for _, item := range task.Items {
		parts = append(parts, item.Prompt)
	}
	if arm == domain.M7ArmExposition {
		parts = append(parts, "Frozen exposition:", exposition)
	}
	prompt := strings.Join(parts, "\n\n")
	return domain.M7StudentRunInputV1{
		Model: taskSet.ModelID,
		Messages: []domain.M7StudentChatMessageV1{
			{Role: "system", Content: taskSet.SystemPrompt},
			{Role: "user", Content: prompt},
		},
		MaxTokens: taskSet.MaxTokens, Temperature: taskSet.Temperature,
		AdditionalFields: cloneM7StudentRawFields(taskSet.AdditionalFields),
	}, nil
}

// EncodeM7StudentProviderRequest returns the exact wire body to send through
// the configured chat-completions client and retain as the run input bytes.
func EncodeM7StudentProviderRequest(input domain.M7StudentRunInputV1) ([]byte, error) {
	messages := make([]provider.ChatMessage, 0, len(input.Messages))
	for _, message := range input.Messages {
		messages = append(messages, provider.ChatMessage{Role: message.Role, Content: message.Content})
	}
	return provider.EncodeChatCompletionsRequest(provider.ChatCompletionsRequest{
		Model: input.Model, Messages: messages, MaxTokens: input.MaxTokens, Temperature: input.Temperature,
		AdditionalFields: cloneM7StudentRawFields(input.AdditionalFields),
	})
}

func cloneM7StudentRawFields(input map[string]json.RawMessage) map[string]json.RawMessage {
	if input == nil {
		return nil
	}
	clone := make(map[string]json.RawMessage, len(input))
	for key, value := range input {
		clone[key] = append(json.RawMessage(nil), value...)
	}
	return clone
}

// RecomputeM7StudentAttempt parses the exact raw provider bytes, verifies all
// embedded Lean receipts against the matching proof and theorem, then derives
// final outcome and within-response progress scores. Learner mistakes and
// malformed/refused answers score zero; integrity mismatches are errors.
func RecomputeM7StudentAttempt(
	taskSet domain.M7StudentTaskSetV1,
	output domain.M7StudentAttemptOutputV2,
) (domain.M7StudentGradingReceiptV1, float64, float64, error) {
	if err := taskSet.Validate(); err != nil {
		return domain.M7StudentGradingReceiptV1{}, 0, 0, err
	}
	task, found := m7StudentTask(taskSet, output.TaskID)
	if !found || task.TaskClass != output.TaskClass {
		return domain.M7StudentGradingReceiptV1{}, 0, 0, errors.New("expositor: M7 attempt task identity does not match the frozen task set")
	}
	taskSetSHA256, err := taskSet.Digest()
	if err != nil {
		return domain.M7StudentGradingReceiptV1{}, 0, 0, err
	}
	receipt := domain.M7StudentGradingReceiptV1{
		SchemaVersion: domain.M7StudentGradingSchemaV1,
		CheckerID:     m7StudentCheckerID, CheckerVersion: m7StudentCheckerVersion,
		TaskSetSHA256: taskSetSHA256, TaskSHA256: task.Digest(),
		Attempts: make([]domain.M7StudentAttemptGradeV1, 0, len(output.Attempts)),
	}
	if len(output.Attempts) == 0 {
		return domain.M7StudentGradingReceiptV1{}, 0, 0, errors.New("expositor: M7 student attempt has no captured response or provider outcome")
	}
	var totalPoints int
	for _, item := range task.Items {
		totalPoints += item.Points
	}
	for index, record := range output.Attempts {
		if record.AttemptIndex != index+1 {
			return domain.M7StudentGradingReceiptV1{}, 0, 0, errors.New("expositor: M7 learner attempts must have contiguous original indices")
		}
		grade, err := recomputeM7StudentResponse(task, record, totalPoints)
		if err != nil {
			return domain.M7StudentGradingReceiptV1{}, 0, 0, fmt.Errorf("attempt %d: %w", record.AttemptIndex, err)
		}
		receipt.Attempts = append(receipt.Attempts, grade)
	}
	first := receipt.Attempts[0].Score
	last := receipt.Attempts[len(receipt.Attempts)-1].Score
	return receipt, last, last - first, nil
}

func recomputeM7StudentResponse(
	task domain.M7StudentTaskV1,
	record domain.M7StudentResponseRecordV1,
	totalPoints int,
) (domain.M7StudentAttemptGradeV1, error) {
	grade := domain.M7StudentAttemptGradeV1{
		AttemptIndex: record.AttemptIndex, Status: record.Status,
		Items: make([]domain.M7StudentItemGradeV1, 0, len(task.Items)),
	}
	if len(record.RawResponse) > 0 {
		digest := sha256.Sum256(record.RawResponse)
		grade.ResponseSHA256 = hex.EncodeToString(digest[:])
	}
	if record.Status != domain.M7StudentResponseComplete {
		if len(record.CheckReceipts) != 0 {
			return grade, errors.New("non-complete provider outcome unexpectedly carries Lean receipts")
		}
		if record.Status != domain.M7StudentResponseMalformed && record.Status != domain.M7StudentResponseRefused &&
			record.Status != domain.M7StudentResponseTimeout && record.Status != domain.M7StudentResponseError {
			return grade, fmt.Errorf("unsupported provider outcome %q", record.Status)
		}
		if (record.Status == domain.M7StudentResponseMalformed || record.Status == domain.M7StudentResponseRefused) && len(record.RawResponse) == 0 {
			return grade, errors.New("malformed or refused provider outcome has no preserved response bytes")
		}
		if (record.Status == domain.M7StudentResponseTimeout || record.Status == domain.M7StudentResponseError) &&
			len(record.RawResponse) == 0 && strings.TrimSpace(record.ProviderError) == "" {
			return grade, errors.New("timeout or provider error has neither raw response bytes nor a failure note")
		}
		if record.Status == domain.M7StudentResponseRefused {
			_, envelope, providerRefusal, parseErr := decodeM7StudentProviderResponse(record.RawResponse)
			if parseErr != nil || (!providerRefusal && envelope.Status != "REFUSED") {
				return grade, errors.New("refused outcome does not match the exact preserved response envelope")
			}
		}
		for _, item := range task.Items {
			grade.Items = append(grade.Items, domain.M7StudentItemGradeV1{
				ItemID: item.ID, CheckStatus: string(record.Status), MaxPoints: item.Points,
			})
		}
		return grade, nil
	}
	_, envelope, providerRefusal, err := decodeM7StudentProviderResponse(record.RawResponse)
	if err != nil {
		return grade, errors.New("response marked complete is not a valid strict proof envelope")
	}
	if envelope.Status == "REFUSED" || providerRefusal {
		return grade, errors.New("response marked complete contains a refusal")
	}
	proofs := make(map[string]string, len(envelope.Proofs))
	known := make(map[string]struct{}, len(task.Items))
	for _, item := range task.Items {
		known[item.ID] = struct{}{}
	}
	for _, proof := range envelope.Proofs {
		if _, ok := known[proof.ItemID]; !ok || strings.TrimSpace(proof.Proof) == "" {
			return grade, errors.New("response contains an unknown milestone or empty proof")
		}
		if _, duplicate := proofs[proof.ItemID]; duplicate {
			return grade, errors.New("response repeats a milestone ID")
		}
		proofs[proof.ItemID] = proof.Proof
	}
	checks := make(map[string]domain.M7StudentLeanCheckV1, len(record.CheckReceipts))
	for _, check := range record.CheckReceipts {
		if _, ok := known[check.ItemID]; !ok {
			return grade, fmt.Errorf("checker receipt has unknown milestone %q", check.ItemID)
		}
		if _, duplicate := checks[check.ItemID]; duplicate {
			return grade, fmt.Errorf("checker receipts repeat milestone %q", check.ItemID)
		}
		checks[check.ItemID] = check
	}
	var awarded int
	for _, item := range task.Items {
		proof, answered := proofs[item.ID]
		check, hasCheck := checks[item.ID]
		itemGrade := domain.M7StudentItemGradeV1{ItemID: item.ID, MaxPoints: item.Points}
		if !answered {
			if hasCheck {
				return grade, fmt.Errorf("unanswered milestone %q unexpectedly has a checker receipt", item.ID)
			}
			itemGrade.CheckStatus = M7StudentMissingProof
			grade.Items = append(grade.Items, itemGrade)
			continue
		}
		if !hasCheck {
			return grade, fmt.Errorf("answered milestone %q is missing its checker receipt", item.ID)
		}
		proofDigest := sha256.Sum256([]byte(proof))
		itemGrade.ProofSHA256 = hex.EncodeToString(proofDigest[:])
		if check.CheckStatus == M7StudentLeanTechnical {
			if len(check.ReceiptBytes) != 0 {
				status, evidenceID, receiptSHA, verifyErr := verifyM7StudentLeanReceipt(item, proof, check.ReceiptBytes)
				if verifyErr != nil || status != solver.LeanAttemptInfrastructureFailure {
					return grade, errors.New("technical-failure receipt is invalid or contradicts its status")
				}
				itemGrade.LeanReceiptEvidenceID, itemGrade.LeanReceiptSHA256 = evidenceID, receiptSHA
			} else if strings.TrimSpace(check.FailureNote) == "" {
				return grade, fmt.Errorf("milestone %q technical failure lacks a receipt or failure record", item.ID)
			}
			itemGrade.CheckStatus = M7StudentLeanTechnical
		} else {
			status, evidenceID, receiptSHA, verifyErr := verifyM7StudentLeanReceipt(item, proof, check.ReceiptBytes)
			if verifyErr != nil {
				return grade, fmt.Errorf("milestone %q Lean receipt failed verification: %w", item.ID, verifyErr)
			}
			itemGrade.LeanReceiptEvidenceID, itemGrade.LeanReceiptSHA256 = evidenceID, receiptSHA
			switch check.CheckStatus {
			case M7StudentLeanPass:
				if status != solver.LeanAttemptProofPassed {
					return grade, fmt.Errorf("milestone %q claims a Lean pass but receipt is %s", item.ID, status)
				}
				itemGrade.AwardedPoints = item.Points
				awarded += item.Points
			case M7StudentLeanRejected:
				if status != solver.LeanAttemptRejectedProof {
					return grade, fmt.Errorf("milestone %q claims proof rejection but receipt is %s", item.ID, status)
				}
			case M7StudentLeanTechnical:
				if status != solver.LeanAttemptInfrastructureFailure {
					return grade, fmt.Errorf("milestone %q claims technical failure but receipt is %s", item.ID, status)
				}
			default:
				return grade, fmt.Errorf("milestone %q has unsupported checker status %q", item.ID, check.CheckStatus)
			}
			itemGrade.CheckStatus = check.CheckStatus
		}
		grade.Items = append(grade.Items, itemGrade)
	}
	for itemID := range checks {
		if _, answered := proofs[itemID]; !answered {
			return grade, fmt.Errorf("checker receipt for unanswered milestone %q", itemID)
		}
	}
	grade.Score = float64(awarded) / float64(totalPoints)
	return grade, nil
}

func cloneM7StudentResponses(attempts []domain.M7StudentResponseRecordV1) []domain.M7StudentResponseRecordV1 {
	cloned := make([]domain.M7StudentResponseRecordV1, len(attempts))
	for index, attempt := range attempts {
		cloned[index] = attempt
		cloned[index].RawResponse = append([]byte(nil), attempt.RawResponse...)
		cloned[index].CheckReceipts = append([]domain.M7StudentLeanCheckV1(nil), attempt.CheckReceipts...)
		for checkIndex := range cloned[index].CheckReceipts {
			cloned[index].CheckReceipts[checkIndex].ReceiptBytes = append([]byte(nil), attempt.CheckReceipts[checkIndex].ReceiptBytes...)
		}
	}
	return cloned
}

func parseM7StudentResponse(raw []byte) (domain.M7StudentResponseEnvelopeV1, error) {
	var envelope domain.M7StudentResponseEnvelopeV1
	if len(raw) == 0 {
		return envelope, errors.New("empty provider response")
	}
	if err := rejectDuplicateJSONKeys(raw); err != nil {
		return envelope, err
	}
	decoder := json.NewDecoder(bytes.NewReader(raw))
	decoder.DisallowUnknownFields()
	if err := decoder.Decode(&envelope); err != nil {
		return envelope, err
	}
	var trailing any
	if err := decoder.Decode(&trailing); !errors.Is(err, io.EOF) {
		if err == nil {
			return envelope, errors.New("multiple JSON values in provider response")
		}
		return envelope, err
	}
	switch envelope.Status {
	case "COMPLETE":
		if strings.TrimSpace(envelope.Refusal) != "" {
			return envelope, errors.New("complete response also contains a refusal")
		}
	case "REFUSED":
		if strings.TrimSpace(envelope.Refusal) == "" || len(envelope.Proofs) != 0 {
			return envelope, errors.New("refused response must contain a refusal and no proof payload")
		}
	default:
		return envelope, fmt.Errorf("unsupported proof response status %q", envelope.Status)
	}
	return envelope, nil
}

// decodeM7StudentProviderResponse derives the learner envelope from the exact
// saved HTTP response. Direct envelopes remain supported for local fixtures;
// provider-backed calls retain the full transport bytes in RawResponse.
func decodeM7StudentProviderResponse(raw []byte) ([]byte, domain.M7StudentResponseEnvelopeV1, bool, error) {
	if envelope, err := parseM7StudentResponse(raw); err == nil {
		return append([]byte(nil), raw...), envelope, envelope.Status == "REFUSED", nil
	}
	response, err := provider.DecodeChatCompletionsResponse(raw)
	if err != nil {
		return nil, domain.M7StudentResponseEnvelopeV1{}, false, err
	}
	if len(response.Choices) != 1 {
		return nil, domain.M7StudentResponseEnvelopeV1{}, false, errors.New("provider response must contain exactly one learner choice")
	}
	content := []byte(response.Choices[0].Message.Content)
	if response.Choices[0].FinishReason == "content_filter" {
		return content, domain.M7StudentResponseEnvelopeV1{Status: "REFUSED"}, true, nil
	}
	envelope, err := parseM7StudentResponse(content)
	if err != nil {
		return content, domain.M7StudentResponseEnvelopeV1{}, false, err
	}
	return content, envelope, false, nil
}

func rejectDuplicateJSONKeys(raw []byte) error {
	decoder := json.NewDecoder(bytes.NewReader(raw))
	var walk func() error
	walk = func() error {
		token, err := decoder.Token()
		if err != nil {
			return err
		}
		delim, isDelim := token.(json.Delim)
		if !isDelim {
			return nil
		}
		switch delim {
		case '{':
			seen := make(map[string]struct{})
			for decoder.More() {
				keyToken, err := decoder.Token()
				if err != nil {
					return err
				}
				key, ok := keyToken.(string)
				if !ok {
					return errors.New("JSON object key is not a string")
				}
				if _, duplicate := seen[key]; duplicate {
					return fmt.Errorf("duplicate JSON object key %q", key)
				}
				seen[key] = struct{}{}
				if err := walk(); err != nil {
					return err
				}
			}
			_, err = decoder.Token()
			return err
		case '[':
			for decoder.More() {
				if err := walk(); err != nil {
					return err
				}
			}
			_, err = decoder.Token()
			return err
		default:
			return errors.New("unexpected JSON closing delimiter")
		}
	}
	if err := walk(); err != nil {
		return err
	}
	if _, err := decoder.Token(); !errors.Is(err, io.EOF) {
		if err == nil {
			return errors.New("trailing JSON value")
		}
		return err
	}
	return nil
}

func (c LeanM7StudentProofChecker) check(ctx context.Context, item domain.M7StudentTaskItemV1, proof string) (domain.M7StudentLeanCheckV1, error) {
	problem := domain.MathProblem{ID: item.ProblemID, Statement: item.Statement, LeanStatement: item.LeanStatement}
	verification, runErr := c.Verifier.Verify(ctx, problem, proof)
	check := domain.M7StudentLeanCheckV1{ItemID: item.ID}
	if verification.EvidenceID == "" {
		check.CheckStatus = M7StudentLeanTechnical
		check.FailureNote = boundedM7FailureNote(runErr)
		return check, nil
	}
	receiptPath := filepath.Join(c.Verifier.ReceiptRoot, verification.EvidenceID+".json")
	receiptBytes, err := os.ReadFile(receiptPath)
	if err != nil {
		return check, fmt.Errorf("read preserved Lean receipt %q: %w", verification.EvidenceID, err)
	}
	status, _, _, err := verifyM7StudentLeanReceipt(item, proof, receiptBytes)
	if err != nil {
		return check, err
	}
	check.ReceiptBytes = receiptBytes
	switch status {
	case solver.LeanAttemptProofPassed:
		check.CheckStatus = M7StudentLeanPass
	case solver.LeanAttemptRejectedProof:
		check.CheckStatus = M7StudentLeanRejected
	case solver.LeanAttemptInfrastructureFailure:
		check.CheckStatus = M7StudentLeanTechnical
	default:
		return check, fmt.Errorf("unexpected validated Lean attempt disposition %q", status)
	}
	if runErr != nil && check.CheckStatus == M7StudentLeanPass {
		return check, errors.New("Lean verifier returned an error alongside a passing receipt")
	}
	return check, nil
}

func verifyM7StudentLeanReceipt(
	item domain.M7StudentTaskItemV1,
	proof string,
	receiptBytes []byte,
) (solver.LeanAttemptDisposition, string, string, error) {
	var receipt solver.LeanVerificationReceipt
	if len(receiptBytes) == 0 {
		return "", "", "", errors.New("Lean checker receipt bytes are missing")
	}
	decoder := json.NewDecoder(bytes.NewReader(receiptBytes))
	decoder.DisallowUnknownFields()
	if err := decoder.Decode(&receipt); err != nil {
		return "", "", "", err
	}
	var trailing any
	if err := decoder.Decode(&trailing); !errors.Is(err, io.EOF) {
		if err == nil {
			return "", "", "", errors.New("Lean receipt has multiple JSON values")
		}
		return "", "", "", err
	}
	problem := domain.MathProblem{ID: item.ProblemID, Statement: item.Statement, LeanStatement: item.LeanStatement}
	if receipt.InputProof != proof {
		return "", "", "", errors.New("Lean receipt input proof differs from the exact model response")
	}
	disposition, err := solver.ValidateExecutionBoundAttemptReceipt(receipt, problem)
	if err != nil {
		return "", "", "", err
	}
	digest := sha256.Sum256(receiptBytes)
	return disposition, receipt.EvidenceID, hex.EncodeToString(digest[:]), nil
}

func m7StudentTask(taskSet domain.M7StudentTaskSetV1, taskID string) (domain.M7StudentTaskV1, bool) {
	for _, task := range taskSet.Tasks {
		if task.ID == taskID {
			return task, true
		}
	}
	return domain.M7StudentTaskV1{}, false
}

func m7StudentItem(taskSet domain.M7StudentTaskSetV1, taskID, itemID string) (domain.M7StudentTaskItemV1, bool) {
	task, found := m7StudentTask(taskSet, taskID)
	if !found {
		return domain.M7StudentTaskItemV1{}, false
	}
	for _, item := range task.Items {
		if item.ID == itemID {
			return item, true
		}
	}
	return domain.M7StudentTaskItemV1{}, false
}

func boundedM7FailureNote(err error) string {
	if err == nil {
		return "Lean verifier returned no execution-bound receipt."
	}
	const max = 512
	note := strings.TrimSpace(err.Error())
	if len(note) > max {
		note = note[:max]
	}
	return note
}
