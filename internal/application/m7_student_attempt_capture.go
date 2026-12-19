package application

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"io/fs"
	"os"
	"path/filepath"
	"reflect"
	"sort"
	"strings"

	"github.com/DarthCeltic/MathCase/internal/budget"
	"github.com/DarthCeltic/MathCase/internal/domain"
	"github.com/DarthCeltic/MathCase/internal/expositor"
	"github.com/DarthCeltic/MathCase/internal/provider"
	"github.com/DarthCeltic/MathCase/internal/state"
)

// M7StudentAttemptCaptureV1 is a local record assembled from one already
// returned provider call. It is not learner evidence until this capture is
// independently reopened through the bundle audit and identity gates.
type M7StudentAttemptCaptureV1 struct {
	Binding     domain.M7ArtifactBinding
	RunReceipt  domain.M7RunReceiptV2
	Attempt     domain.M7StudentAttemptOutputV2
	CostReceipt budget.CostCallReceipt
	Files       map[string][]byte
	FileOrder   []string
}

type M7StudentEvidenceAssemblyV2 struct {
	Manifest          domain.M7EvidenceManifestV2
	ManifestPath      string
	ManifestBytes     []byte
	StudentEvidenceID string
	Files             map[string][]byte
}

// CaptureM7StudentAttemptV1 joins one exact provider call to the frozen task,
// arm, sequence, provider envelope, scorer result, and budget receipt. The
// caller supplies the saved task-set FS so the input cannot be built from a
// different in-memory task-bank revision.
func CaptureM7StudentAttemptV1(
	ctx context.Context,
	evidenceFS fs.FS,
	taskSetPath string,
	taskSet domain.M7StudentTaskSetV1,
	outputContext domain.M7OutputContext,
	trialID string,
	taskID string,
	arm domain.M7StudentArm,
	sequence int,
	call M7StudentProviderCall,
	providerCallErr error,
	checker expositor.LeanM7StudentProofChecker,
) (M7StudentAttemptCaptureV1, error) {
	capture := M7StudentAttemptCaptureV1{Files: make(map[string][]byte)}
	if ctx == nil || evidenceFS == nil || !fs.ValidPath(taskSetPath) || strings.Contains(taskSetPath, "\\") {
		return capture, errors.New("application: M7 student capture requires context, safe task-set path, and evidence FS")
	}
	if err := taskSet.Validate(); err != nil {
		return capture, fmt.Errorf("application: validate frozen M7 task set: %w", err)
	}
	taskSetBytes, err := fs.ReadFile(evidenceFS, taskSetPath)
	if err != nil {
		return capture, fmt.Errorf("application: reopen frozen M7 task set: %w", err)
	}
	var savedTaskSet domain.M7StudentTaskSetV1
	if err := json.Unmarshal(taskSetBytes, &savedTaskSet); err != nil {
		return capture, fmt.Errorf("application: decode saved M7 task set: %w", err)
	}
	savedDigest, err := savedTaskSet.Digest()
	if err != nil {
		return capture, err
	}
	providedDigest, err := taskSet.Digest()
	if err != nil || savedDigest != providedDigest {
		return capture, errors.New("application: in-memory M7 task set differs from saved task-set bytes")
	}
	if err := expositor.ValidateM7StudentTaskSetSources(evidenceFS, savedTaskSet); err != nil {
		return capture, fmt.Errorf("application: frozen M7 task-set source/key audit: %w", err)
	}
	if err := state.ValidateIdentifier("M7 local call ID", call.CallID); err != nil {
		return capture, err
	}
	if err := state.ValidateIdentifier("M7 provider run ID", call.RunID); err != nil {
		return capture, err
	}
	if err := state.ValidateIdentifier("M7 budget run ID", call.BudgetRunID); err != nil {
		return capture, err
	}
	if call.TrialID != trialID || call.TaskID != taskID || call.Arm != arm {
		return capture, errors.New("application: returned M7 provider call trial/task/arm differs from the requested capture")
	}
	directory := "m7-student/" + call.CallID
	capture.Files[directory+"/request.bin"] = append([]byte(nil), call.InputBytes...)
	capture.Files[directory+"/provider-response.bin"] = append([]byte(nil), call.ResponseBytes...)
	capture.FileOrder = []string{directory + "/request.bin", directory + "/provider-response.bin"}
	if call.ProviderID != taskSet.ProviderID || call.Endpoint != taskSet.Endpoint || call.ModelVersion != taskSet.ModelVersion {
		return capture, errors.New("application: returned M7 provider identity differs from the frozen task-set configuration")
	}
	if err := call.CostReceipt.Validate(); err != nil || call.CostReceipt.CallID != call.CallID ||
		call.CostReceipt.Start.RunID != call.BudgetRunID || call.CostReceipt.Start.Model != taskSet.ModelID ||
		call.CostReceipt.Start.ProviderID != taskSet.ProviderID || call.CostReceipt.Start.CandidateID != taskID {
		return capture, errors.New("application: M7 provider call lacks its matching durable budget receipt")
	}
	if call.CostJournalPath == "" || budget.VerifyCostCallReceiptJSONL(call.CostJournalPath, call.CostReceipt) != nil {
		return capture, errors.New("application: M7 provider call cost receipt does not reopen against its durable cost journal")
	}
	costLedger, err := os.ReadFile(call.CostJournalPath)
	if err != nil || call.CostReceipt.JournalPrefixBytes <= 0 || call.CostReceipt.JournalPrefixBytes > int64(len(costLedger)) {
		return capture, errors.New("application: M7 provider cost receipt prefix cannot be reopened")
	}
	costLedgerPrefix := append([]byte(nil), costLedger[:call.CostReceipt.JournalPrefixBytes]...)
	if err := budget.VerifyCostCallReceiptBytes(costLedgerPrefix, call.CostReceipt); err != nil {
		return capture, fmt.Errorf("application: verify M7 provider cost ledger prefix: %w", err)
	}
	task, found := findM7CaptureTask(taskSet, taskID)
	if !found {
		return capture, errors.New("application: M7 student call references a task outside the frozen bank")
	}
	exposition := ""
	if arm == domain.M7ArmExposition {
		exposition = taskSet.ExpositionText
	}
	request, err := expositor.BuildM7StudentRunInputV1(outputContext, trialID, taskID, arm, taskSet, exposition)
	if err != nil {
		return capture, err
	}
	expectedInput, err := expositor.EncodeM7StudentProviderRequest(request)
	if err != nil {
		return capture, err
	}
	if !bytes.Equal(call.InputBytes, expectedInput) {
		return capture, errors.New("application: returned M7 provider request bytes do not match the frozen task, trial, arm, or model configuration")
	}
	if err := outputContext.Validate(); err != nil {
		return capture, err
	}
	var content []byte
	decoded, decodeErr := provider.DecodeChatCompletionsResponse(call.ResponseBytes)
	if decodeErr == nil && len(decoded.Choices) == 1 && !call.ResponseTruncated {
		content = []byte(decoded.Choices[0].Message.Content)
	}
	capture.Files[directory+"/provider-content.bin"] = append([]byte(nil), content...)
	capture.FileOrder = append(capture.FileOrder, directory+"/provider-content.bin")
	if decodeErr == nil && !call.ResponseTruncated {
		if (decoded.Model != "" && decoded.Model != taskSet.ModelID) ||
			(decoded.ID != "" && decoded.ID != call.ProviderCallID) ||
			(call.ProviderModel != "" && decoded.Model != "" && call.ProviderModel != decoded.Model) {
			return capture, errors.New("application: M7 provider response model or call ID differs from the returned call metadata")
		}
		if len(decoded.Choices) == 1 && (decoded.Model != taskSet.ModelID || decoded.ID == "" || decoded.ID != call.ProviderCallID) {
			return capture, errors.New("application: M7 provider answer lacks the frozen model or provider call identity")
		}
	}
	responseStatus := domain.M7StudentResponseComplete
	failureNote := ""
	if providerCallErr != nil || call.ResponseTruncated || call.HTTPStatusCode < 200 || call.HTTPStatusCode > 299 || decodeErr != nil || len(decoded.Choices) != 1 {
		responseStatus = domain.M7StudentResponseError
		failureNote = "provider call did not return one successful response from the frozen model"
	}
	response, err := expositor.CheckM7StudentResponse(ctx, task, 1, responseStatus, content, failureNote, checker)
	if err != nil {
		return capture, fmt.Errorf("application: score M7 student response: %w", err)
	}
	attempt, err := expositor.BuildM7StudentAttemptOutputV2(outputContext, trialID, taskID, arm, taskSet,
		[]domain.M7StudentResponseRecordV1{response}, sequence)
	if err != nil {
		return capture, err
	}
	outputBytes, err := json.Marshal(attempt)
	if err != nil {
		return capture, fmt.Errorf("application: encode M7 student attempt output: %w", err)
	}
	capture.Files[directory+"/attempt.json"] = outputBytes
	capture.FileOrder = append(capture.FileOrder, directory+"/attempt.json")
	costReceiptBytes, err := json.Marshal(call.CostReceipt)
	if err != nil {
		return capture, fmt.Errorf("application: encode M7 student cost receipt: %w", err)
	}
	costReceiptPath := directory + "/cost-call-receipt.json"
	capture.Files[costReceiptPath] = costReceiptBytes
	capture.FileOrder = append(capture.FileOrder, costReceiptPath)
	costLedgerPath := directory + "/cost-ledger-prefix.jsonl"
	capture.Files[costLedgerPath] = costLedgerPrefix
	capture.FileOrder = append(capture.FileOrder, costLedgerPath)
	model := domain.M7ModelIdentity{
		Provider: taskSet.ProviderID, Surface: taskSet.Endpoint,
		ModelID: taskSet.ModelID, ModelVersion: taskSet.ModelVersion,
	}
	receipt, err := expositor.BuildM7StudentRunReceiptV2(
		call.CallID, call.RunID, call.ProviderCallID, outputContext,
		directory+"/request.bin", call.InputBytes,
		directory+"/provider-response.bin", call.ResponseBytes,
		directory+"/provider-content.bin", content, costReceiptPath, costReceiptBytes, call.BudgetRunID, costLedgerPath, costLedgerPrefix,
		call.HTTPStatusCode, providerTransportOutcome(call.HTTPStatusCode), call.ResponseTruncated,
		directory+"/attempt.json", outputBytes, model,
	)
	if err != nil {
		return capture, err
	}
	receiptBytes, err := json.Marshal(receipt)
	if err != nil {
		return capture, fmt.Errorf("application: encode M7 student run receipt: %w", err)
	}
	receiptPath := directory + "/run-receipt.json"
	capture.Files[receiptPath] = receiptBytes
	capture.FileOrder = append(capture.FileOrder, receiptPath)
	capture.CostReceipt = call.CostReceipt
	capture.Attempt = attempt
	capture.RunReceipt = receipt
	capture.Binding = domain.M7ArtifactBinding{
		ID: trialID + "-" + string(arm), Role: domain.M7RunStudentAttempt,
		RunReceiptPath: receiptPath, RunReceiptSHA256: hashM7Capture(receiptBytes),
		OutputPath: directory + "/attempt.json", OutputSHA256: hashM7Capture(outputBytes),
	}
	return capture, nil
}

// PersistM7StudentAttemptCapture appends capture files without overwriting an
// earlier run. Partial raw-response files returned on an integrity error can
// be persisted separately as quarantine evidence, but must never be added to
// an accepted M7 manifest.
func PersistM7StudentAttemptCapture(evidenceRoot string, capture M7StudentAttemptCaptureV1) error {
	if evidenceRoot == "" || len(capture.FileOrder) == 0 {
		return errors.New("application: evidence root and captured M7 student files are required")
	}
	root, err := os.OpenRoot(evidenceRoot)
	if err != nil {
		return fmt.Errorf("application: open M7 evidence root: %w", err)
	}
	defer root.Close()
	for _, name := range capture.FileOrder {
		if !fs.ValidPath(name) || strings.Contains(name, "\\") {
			return fmt.Errorf("application: unsafe M7 evidence file path %q", name)
		}
		if err := root.MkdirAll(filepath.ToSlash(filepath.Dir(name)), 0o700); err != nil {
			return fmt.Errorf("application: create M7 evidence directory: %w", err)
		}
		data, ok := capture.Files[name]
		if !ok {
			return fmt.Errorf("application: captured M7 evidence file %q is missing", name)
		}
		file, err := root.OpenFile(filepath.FromSlash(name), os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0o600)
		if err != nil {
			return fmt.Errorf("application: append M7 evidence file %q: %w", name, err)
		}
		_, writeErr := file.Write(data)
		syncErr := file.Sync()
		closeErr := file.Close()
		if writeErr != nil || syncErr != nil || closeErr != nil {
			return errors.Join(writeErr, syncErr, closeErr)
		}
	}
	return nil
}

// LoadM7StudentAttemptCapturesV1 reopens every append-only call directory in
// sequence order. It allows later assembly to resume after interruption
// without rerunning or replacing any provider call.
func LoadM7StudentAttemptCapturesV1(evidenceFS fs.FS, taskSet domain.M7StudentTaskSetV1, outputContext domain.M7OutputContext) ([]M7StudentAttemptCaptureV1, error) {
	if evidenceFS == nil {
		return nil, errors.New("application: M7 capture loader requires an evidence filesystem")
	}
	if err := taskSet.Validate(); err != nil {
		return nil, err
	}
	if err := outputContext.Validate(); err != nil {
		return nil, err
	}
	directories, err := fs.ReadDir(evidenceFS, "m7-student")
	if err != nil {
		return nil, fmt.Errorf("application: list append-only M7 student calls: %w", err)
	}
	sort.Slice(directories, func(i, j int) bool { return directories[i].Name() < directories[j].Name() })
	captures := make([]M7StudentAttemptCaptureV1, 0, len(directories))
	for _, entry := range directories {
		if !entry.IsDir() || !fs.ValidPath("m7-student/"+entry.Name()) || strings.Contains(entry.Name(), "\\") {
			return nil, fmt.Errorf("application: invalid M7 student capture directory %q", entry.Name())
		}
		capture, err := loadM7StudentAttemptCaptureV1(evidenceFS, "m7-student/"+entry.Name(), taskSet, outputContext)
		if err != nil {
			return nil, err
		}
		captures = append(captures, capture)
	}
	return captures, nil
}

// PersistM7StudentEvidenceAssemblyV2 verifies any already-present evidence
// bytes, appends missing artifacts, and writes the manifest last. Identical
// files are treated as already persisted; different bytes are never replaced.
func PersistM7StudentEvidenceAssemblyV2(evidenceRoot string, assembly M7StudentEvidenceAssemblyV2) error {
	if evidenceRoot == "" || assembly.ManifestPath == "" || len(assembly.ManifestBytes) == 0 ||
		len(assembly.Files) == 0 || !fs.ValidPath(assembly.ManifestPath) || strings.Contains(assembly.ManifestPath, "\\") {
		return errors.New("application: M7 assembly persistence requires a root, manifest, and evidence files")
	}
	if assembly.Manifest.SchemaVersion != domain.M7EvidenceManifestSchemaV2 ||
		assembly.StudentEvidenceID == "" || assembly.StudentEvidenceID != assembly.Manifest.StudentEvidenceID {
		return errors.New("application: M7 assembly typed manifest identity is incomplete or inconsistent")
	}
	if err := assembly.Manifest.Context.Validate(); err != nil {
		return err
	}
	canonicalManifest, err := json.Marshal(assembly.Manifest)
	if err != nil || !bytes.Equal(canonicalManifest, assembly.ManifestBytes) {
		return errors.New("application: M7 assembly manifest bytes are not the canonical typed manifest")
	}
	manifestBytes, ok := assembly.Files[assembly.ManifestPath]
	if !ok || !bytes.Equal(manifestBytes, assembly.ManifestBytes) {
		return errors.New("application: M7 assembly manifest bytes do not match the persisted file map")
	}
	root, err := os.OpenRoot(evidenceRoot)
	if err != nil {
		return fmt.Errorf("application: open M7 assembly evidence root: %w", err)
	}
	defer root.Close()
	paths := make([]string, 0, len(assembly.Files))
	for name := range assembly.Files {
		if !fs.ValidPath(name) || strings.Contains(name, "\\") {
			return fmt.Errorf("application: M7 assembly contains an unsafe evidence file %q", name)
		}
		paths = append(paths, name)
	}
	sort.Slice(paths, func(i, j int) bool {
		if paths[i] == assembly.ManifestPath {
			return false
		}
		if paths[j] == assembly.ManifestPath {
			return true
		}
		return paths[i] < paths[j]
	})
	for _, name := range paths {
		data := assembly.Files[name]
		if err := root.MkdirAll(filepath.ToSlash(filepath.Dir(name)), 0o700); err != nil {
			return fmt.Errorf("application: create M7 assembly evidence directory: %w", err)
		}
		file, err := root.OpenFile(filepath.FromSlash(name), os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0o600)
		if errors.Is(err, os.ErrExist) {
			existing, openErr := root.Open(filepath.FromSlash(name))
			if openErr != nil {
				return fmt.Errorf("application: reopen existing M7 assembly evidence %q: %w", name, openErr)
			}
			existingBytes, readErr := io.ReadAll(existing)
			closeErr := existing.Close()
			if readErr != nil || closeErr != nil || !bytes.Equal(existingBytes, data) {
				return fmt.Errorf("application: existing M7 assembly evidence %q differs from assembled bytes", name)
			}
			continue
		}
		if err != nil {
			return fmt.Errorf("application: create M7 assembly evidence %q: %w", name, err)
		}
		if _, err := file.Write(data); err != nil {
			_ = file.Close()
			return fmt.Errorf("application: write M7 assembly evidence %q: %w", name, err)
		}
		if err := file.Sync(); err != nil {
			_ = file.Close()
			return fmt.Errorf("application: sync M7 assembly evidence %q: %w", name, err)
		}
		if err := file.Close(); err != nil {
			return fmt.Errorf("application: close M7 assembly evidence %q: %w", name, err)
		}
	}
	return nil
}

func loadM7StudentAttemptCaptureV1(evidenceFS fs.FS, directory string, taskSet domain.M7StudentTaskSetV1, outputContext domain.M7OutputContext) (M7StudentAttemptCaptureV1, error) {
	var capture M7StudentAttemptCaptureV1
	read := func(name string) ([]byte, error) {
		if !fs.ValidPath(name) || strings.Contains(name, "\\") {
			return nil, fmt.Errorf("application: invalid M7 capture path %q", name)
		}
		data, err := fs.ReadFile(evidenceFS, name)
		if err != nil {
			return nil, fmt.Errorf("application: reopen M7 capture file %q: %w", name, err)
		}
		return data, nil
	}
	receiptPath := directory + "/run-receipt.json"
	receiptBytes, err := read(receiptPath)
	if err != nil {
		return capture, err
	}
	var receipt domain.M7RunReceiptV2
	if err := decodeM7CaptureJSON(receiptBytes, &receipt); err != nil {
		return capture, fmt.Errorf("application: decode M7 student run receipt: %w", err)
	}
	if err := receipt.Validate(); err != nil || receipt.Role != domain.M7RunStudentAttempt || receipt.Context != outputContext ||
		directory != "m7-student/"+receipt.CallID {
		return capture, errors.New("application: M7 student capture directory, receipt, or context is inconsistent")
	}
	paths := []string{
		receipt.InputPath, receipt.ProviderResponsePath, receipt.ProviderContentPath,
		receipt.ProviderCostReceiptPath, receipt.ProviderCostLedgerPath, directory + "/attempt.json",
	}
	data := make([][]byte, len(paths))
	for index, name := range paths {
		data[index], err = read(name)
		if err != nil {
			return capture, err
		}
	}
	inputBytes, responseBytes, contentBytes := data[0], data[1], data[2]
	costReceiptBytes, costLedgerBytes, outputBytes := data[3], data[4], data[5]
	if hashM7Capture(inputBytes) != receipt.InputSHA256 || hashM7Capture(responseBytes) != receipt.ProviderResponseSHA256 ||
		hashM7Capture(contentBytes) != receipt.ProviderContentSHA256 || hashM7Capture(outputBytes) != receipt.OutputSHA256 ||
		hashM7Capture(costReceiptBytes) != receipt.ProviderCostReceiptSHA256 || hashM7Capture(costLedgerBytes) != receipt.ProviderCostLedgerSHA256 {
		return capture, errors.New("application: M7 student capture bytes do not match run-receipt hashes")
	}
	var attempt domain.M7StudentAttemptOutputV2
	if err := decodeM7CaptureJSON(outputBytes, &attempt); err != nil {
		return capture, fmt.Errorf("application: decode M7 student attempt: %w", err)
	}
	grade, _, _, err := expositor.RecomputeM7StudentAttempt(taskSet, attempt)
	if err != nil || !reflect.DeepEqual(grade, attempt.GradingReceipt) || attempt.Context != outputContext {
		return capture, errors.New("application: reopened M7 student attempt does not reproduce under the frozen task set")
	}
	var costReceipt budget.CostCallReceipt
	if err := decodeM7CaptureJSON(costReceiptBytes, &costReceipt); err != nil {
		return capture, fmt.Errorf("application: decode M7 cost-call receipt: %w", err)
	}
	if err := costReceipt.Validate(); err != nil || costReceipt.CallID != receipt.CallID ||
		costReceipt.Start.RunID != receipt.ProviderCostRunID || costReceipt.Start.Model != taskSet.ModelID ||
		costReceipt.Start.CandidateID != attempt.TaskID || costReceipt.Finish.HTTPStatusCode != receipt.ProviderHTTPStatusCode ||
		costReceipt.Finish.TransportOutcome != receipt.ProviderTransportOutcome {
		return capture, errors.New("application: reopened M7 cost-call receipt does not match the student run receipt")
	}
	if err := budget.VerifyCostCallReceiptBytes(costLedgerBytes, costReceipt); err != nil {
		return capture, fmt.Errorf("application: reopened M7 cost ledger prefix is invalid: %w", err)
	}
	binding := domain.M7ArtifactBinding{
		ID: attempt.TrialID + "-" + string(attempt.Arm), Role: domain.M7RunStudentAttempt,
		RunReceiptPath: receiptPath, RunReceiptSHA256: hashM7Capture(receiptBytes),
		OutputPath: directory + "/attempt.json", OutputSHA256: hashM7Capture(outputBytes),
	}
	capture = M7StudentAttemptCaptureV1{Binding: binding, RunReceipt: receipt, Attempt: attempt, CostReceipt: costReceipt, Files: make(map[string][]byte)}
	capture.Files[binding.OutputPath] = append([]byte(nil), outputBytes...)
	capture.Files[receiptPath] = append([]byte(nil), receiptBytes...)
	for index, name := range paths {
		if index == 5 {
			continue
		}
		capture.Files[name] = append([]byte(nil), data[index]...)
	}
	return capture, nil
}

func decodeM7CaptureJSON(data []byte, destination any) error {
	decoder := json.NewDecoder(bytes.NewReader(data))
	decoder.DisallowUnknownFields()
	if err := decoder.Decode(destination); err != nil {
		return err
	}
	var trailing any
	if err := decoder.Decode(&trailing); !errors.Is(err, io.EOF) {
		return errors.New("application: M7 capture JSON has trailing content")
	}
	canonical, err := json.Marshal(destination)
	if err != nil {
		return err
	}
	if !bytes.Equal(canonical, data) {
		return errors.New("application: M7 capture JSON is not canonical")
	}
	return nil
}

// AssembleM7StudentEvidenceV2 composes complete matched student trials for one
// audience-tier manifest. The author/reviewer files are supplied by the
// surrounding production pipeline and remain separately audited.
func AssembleM7StudentEvidenceV2(
	evidenceFS fs.FS,
	taskSetPath string,
	taskSet domain.M7StudentTaskSetV1,
	outputContext domain.M7OutputContext,
	manifestPath string,
	author domain.M7ArtifactBinding,
	roundTrip domain.M7ArtifactBinding,
	canon domain.M7ArtifactBinding,
	leakage domain.M7ArtifactBinding,
	captures []M7StudentAttemptCaptureV1,
) (M7StudentEvidenceAssemblyV2, error) {
	assembly := M7StudentEvidenceAssemblyV2{Files: make(map[string][]byte)}
	if evidenceFS == nil || !fs.ValidPath(taskSetPath) || !fs.ValidPath(manifestPath) ||
		strings.Contains(taskSetPath, "\\") || strings.Contains(manifestPath, "\\") {
		return assembly, errors.New("application: M7 assembly requires safe task-set and manifest paths")
	}
	if err := taskSet.Validate(); err != nil {
		return assembly, err
	}
	if err := outputContext.Validate(); err != nil {
		return assembly, err
	}
	if len(captures) != 2*len(taskSet.TrialPlan) {
		return assembly, errors.New("application: M7 assembly requires both arms for every frozen student trial")
	}
	taskSetDigest, err := taskSet.Digest()
	if err != nil {
		return assembly, err
	}
	taskSetBytes, err := fs.ReadFile(evidenceFS, taskSetPath)
	if err != nil {
		return assembly, fmt.Errorf("application: reopen M7 task set for assembly: %w", err)
	}
	var reopened domain.M7StudentTaskSetV1
	if err := json.Unmarshal(taskSetBytes, &reopened); err != nil {
		return assembly, fmt.Errorf("application: decode M7 task set for assembly: %w", err)
	}
	reopenedDigest, err := reopened.Digest()
	if err != nil || reopenedDigest != taskSetDigest {
		return assembly, errors.New("application: M7 assembly task set differs from the saved task-set bytes")
	}
	if err := expositor.ValidateM7StudentTaskSetSources(evidenceFS, reopened); err != nil {
		return assembly, fmt.Errorf("application: M7 assembly source/key audit: %w", err)
	}
	seenArms := make(map[string]map[domain.M7StudentArm]struct{}, len(taskSet.TrialPlan))
	seenRuns, seenFiles := make(map[string]struct{}, len(captures)), make(map[string]struct{})
	for _, binding := range []domain.M7ArtifactBinding{author, roundTrip, canon, leakage} {
		if err := validateM7AssemblyBinding(binding); err != nil {
			return assembly, err
		}
		if err := copyM7RoleBinding(evidenceFS, binding, assembly.Files, seenFiles); err != nil {
			return assembly, err
		}
	}
	if author.Role != domain.M7RunAuthor || roundTrip.Role != domain.M7RunRoundTrip ||
		canon.Role != domain.M7RunCanon || leakage.Role != domain.M7RunLeakage {
		return assembly, errors.New("application: M7 assembly role bindings are incomplete or mislabeled")
	}
	plans := make(map[string]domain.M7StudentTrialPlanV1, len(taskSet.TrialPlan))
	for _, plan := range taskSet.TrialPlan {
		plans[plan.TrialID] = plan
	}
	classes := make(map[string]domain.M7StudentTaskClass, len(taskSet.Tasks))
	for _, task := range taskSet.Tasks {
		classes[task.ID] = task.TaskClass
	}
	bindings := make([]domain.M7ArtifactBinding, 0, len(captures))
	type receiptID struct {
		RunID         string `json:"run_id"`
		ReceiptSHA256 string `json:"receipt_sha256"`
		OutputSHA256  string `json:"output_sha256"`
		Sequence      int    `json:"sequence"`
	}
	identities := make([]receiptID, 0, len(captures))
	for _, capture := range captures {
		attempt, receipt, binding := capture.Attempt, capture.RunReceipt, capture.Binding
		if err := receipt.Validate(); err != nil || receipt.Role != domain.M7RunStudentAttempt || receipt.Context != outputContext ||
			binding.Role != domain.M7RunStudentAttempt || binding.ID != attempt.TrialID+"-"+string(attempt.Arm) ||
			binding.OutputSHA256 != receipt.OutputSHA256 {
			return assembly, errors.New("application: M7 student capture receipt or binding is inconsistent")
		}
		inputBytes, hasInput := capture.Files[receipt.InputPath]
		responseBytes, hasResponse := capture.Files[receipt.ProviderResponsePath]
		contentBytes, hasContent := capture.Files[receipt.ProviderContentPath]
		costReceiptBytes, hasCostReceipt := capture.Files[receipt.ProviderCostReceiptPath]
		costLedgerBytes, hasCostLedger := capture.Files[receipt.ProviderCostLedgerPath]
		if !hasInput || !hasResponse || !hasContent || !hasCostReceipt || !hasCostLedger ||
			hashM7Capture(inputBytes) != receipt.InputSHA256 || hashM7Capture(responseBytes) != receipt.ProviderResponseSHA256 ||
			hashM7Capture(contentBytes) != receipt.ProviderContentSHA256 || hashM7Capture(costReceiptBytes) != receipt.ProviderCostReceiptSHA256 ||
			hashM7Capture(costLedgerBytes) != receipt.ProviderCostLedgerSHA256 {
			return assembly, errors.New("application: M7 student capture is missing exact request, response, content, or cost bytes")
		}
		exposition := ""
		if attempt.Arm == domain.M7ArmExposition {
			exposition = reopened.ExpositionText
		}
		if err := expositor.ValidateM7StudentRunInput(inputBytes, outputContext, attempt.TrialID, attempt.TaskID,
			attempt.Arm, reopened, exposition); err != nil {
			return assembly, fmt.Errorf("application: M7 student request does not match its frozen trial: %w", err)
		}
		if len(attempt.Attempts) != 1 || !bytes.Equal(attempt.Attempts[0].RawResponse, contentBytes) {
			return assembly, errors.New("application: M7 student attempt does not preserve its derived provider content")
		}
		if err := expositor.ValidateM7StudentProviderEnvelope(receipt, responseBytes, contentBytes, attempt.Attempts[0].Status); err != nil {
			return assembly, fmt.Errorf("application: M7 student provider envelope is inconsistent: %w", err)
		}
		var costReceipt budget.CostCallReceipt
		if err := decodeM7CaptureJSON(costReceiptBytes, &costReceipt); err != nil ||
			!reflect.DeepEqual(costReceipt, capture.CostReceipt) || costReceipt.CallID != receipt.CallID ||
			costReceipt.Start.RunID != receipt.ProviderCostRunID || costReceipt.Start.ProviderID != reopened.ProviderID ||
			costReceipt.Start.Model != reopened.ModelID || costReceipt.Start.CandidateID != attempt.TaskID ||
			costReceipt.Finish.HTTPStatusCode != receipt.ProviderHTTPStatusCode ||
			costReceipt.Finish.TransportOutcome != receipt.ProviderTransportOutcome ||
			int64(len(costLedgerBytes)) != costReceipt.JournalPrefixBytes || budget.VerifyCostCallReceiptBytes(costLedgerBytes, costReceipt) != nil {
			return assembly, errors.New("application: M7 student cost receipt does not verify against the captured ledger prefix")
		}
		plan, ok := plans[attempt.TrialID]
		if !ok || plan.TaskID != attempt.TaskID || classes[attempt.TaskID] != attempt.TaskClass ||
			(attempt.Arm == domain.M7ArmBaseline && attempt.Sequence != plan.BaselineSequence) ||
			(attempt.Arm == domain.M7ArmExposition && attempt.Sequence != plan.ExpositionSequence) ||
			(attempt.Arm != domain.M7ArmBaseline && attempt.Arm != domain.M7ArmExposition) {
			return assembly, errors.New("application: M7 student capture violates the frozen task/arm/sequence plan")
		}
		arms := seenArms[attempt.TrialID]
		if arms == nil {
			arms = make(map[domain.M7StudentArm]struct{}, 2)
			seenArms[attempt.TrialID] = arms
		}
		if _, duplicate := arms[attempt.Arm]; duplicate {
			return assembly, fmt.Errorf("application: M7 student trial %q repeats arm %s", attempt.TrialID, attempt.Arm)
		}
		arms[attempt.Arm] = struct{}{}
		if _, duplicate := seenRuns[receipt.RunID]; duplicate {
			return assembly, fmt.Errorf("application: M7 student run ID %q is reused", receipt.RunID)
		}
		seenRuns[receipt.RunID] = struct{}{}
		outputBytes, hasOutput := capture.Files[binding.OutputPath]
		receiptBytes, hasReceipt := capture.Files[binding.RunReceiptPath]
		if !hasOutput || !hasReceipt || hashM7Capture(outputBytes) != binding.OutputSHA256 ||
			hashM7Capture(receiptBytes) != binding.RunReceiptSHA256 || !reflect.DeepEqual(receipt, decodeM7RunReceipt(receiptBytes)) {
			return assembly, errors.New("application: M7 student capture bytes do not match their receipt binding")
		}
		var reopenedAttempt domain.M7StudentAttemptOutputV2
		if err := json.Unmarshal(outputBytes, &reopenedAttempt); err != nil || !reflect.DeepEqual(reopenedAttempt, attempt) {
			return assembly, errors.New("application: M7 student capture output bytes differ from the typed attempt")
		}
		grade, _, _, err := expositor.RecomputeM7StudentAttempt(taskSet, reopenedAttempt)
		if err != nil || !reflect.DeepEqual(grade, attempt.GradingReceipt) {
			return assembly, errors.New("application: M7 student capture grading receipt does not recompute")
		}
		for name, data := range capture.Files {
			if !fs.ValidPath(name) || strings.Contains(name, "\\") {
				return assembly, fmt.Errorf("application: unsafe M7 captured evidence file path %q", name)
			}
			if _, duplicate := seenFiles[name]; duplicate {
				return assembly, fmt.Errorf("application: M7 student captures reuse evidence path %q", name)
			}
			seenFiles[name] = struct{}{}
			assembly.Files[name] = append([]byte(nil), data...)
		}
		bindings = append(bindings, binding)
		identities = append(identities, receiptID{RunID: receipt.RunID, ReceiptSHA256: binding.RunReceiptSHA256,
			OutputSHA256: binding.OutputSHA256, Sequence: attempt.Sequence})
	}
	for trialID := range plans {
		if len(seenArms[trialID]) != 2 {
			return assembly, fmt.Errorf("application: M7 student trial %q is missing a matched arm", trialID)
		}
	}
	sequenceByBinding := make(map[string]int, len(captures))
	for _, capture := range captures {
		sequenceByBinding[capture.Binding.ID] = capture.Attempt.Sequence
	}
	sort.Slice(bindings, func(i, j int) bool {
		return sequenceByBinding[bindings[i].ID] < sequenceByBinding[bindings[j].ID]
	})
	sort.Slice(identities, func(i, j int) bool { return identities[i].Sequence < identities[j].Sequence })
	identityBytes, err := json.Marshal(struct {
		TaskSetSHA256 string      `json:"task_set_sha256"`
		Receipts      []receiptID `json:"receipts"`
	}{TaskSetSHA256: taskSetDigest, Receipts: identities})
	if err != nil {
		return assembly, err
	}
	studentDigest := hashM7Capture(identityBytes)
	studentEvidenceID := "student-" + studentDigest[:32]
	if err := state.ValidateIdentifier("M7 student evidence ID", studentEvidenceID); err != nil {
		return assembly, err
	}
	manifest := domain.M7EvidenceManifestV2{
		SchemaVersion: domain.M7EvidenceManifestSchemaV2, Context: outputContext,
		Author: author, RoundTrip: roundTrip, Canon: canon, Leakage: leakage,
		StudentEvidenceID: studentEvidenceID, StudentTaskSetSHA256: taskSetDigest,
		StudentTaskSetPath: taskSetPath, StudentTrials: bindings,
	}
	manifestBytes, err := json.Marshal(manifest)
	if err != nil {
		return assembly, err
	}
	if _, duplicate := seenFiles[manifestPath]; duplicate {
		return assembly, errors.New("application: M7 manifest path aliases student evidence")
	}
	if _, duplicate := seenFiles[taskSetPath]; duplicate {
		return assembly, errors.New("application: frozen task-set path aliases other M7 evidence")
	}
	seenFiles[taskSetPath] = struct{}{}
	assembly.Files[taskSetPath] = append([]byte(nil), taskSetBytes...)
	if err := copyM7TaskSetEvidence(evidenceFS, taskSet, assembly.Files, seenFiles); err != nil {
		return assembly, err
	}
	assembly.Files[manifestPath] = manifestBytes
	assembly.Manifest, assembly.ManifestPath, assembly.ManifestBytes, assembly.StudentEvidenceID = manifest, manifestPath, manifestBytes, studentEvidenceID
	return assembly, nil
}

func validateM7AssemblyBinding(binding domain.M7ArtifactBinding) error {
	if binding.ID == "" || binding.Role == "" || !fs.ValidPath(binding.RunReceiptPath) ||
		!fs.ValidPath(binding.OutputPath) || strings.Contains(binding.RunReceiptPath, "\\") ||
		strings.Contains(binding.OutputPath, "\\") || len(binding.RunReceiptSHA256) != 64 || len(binding.OutputSHA256) != 64 {
		return errors.New("application: M7 assembly received an incomplete role artifact binding")
	}
	if _, err := hex.DecodeString(binding.RunReceiptSHA256); err != nil {
		return errors.New("application: M7 assembly received a malformed run-receipt digest")
	}
	if _, err := hex.DecodeString(binding.OutputSHA256); err != nil {
		return errors.New("application: M7 assembly received a malformed output digest")
	}
	return nil
}

func decodeM7RunReceipt(data []byte) domain.M7RunReceiptV2 {
	var receipt domain.M7RunReceiptV2
	_ = json.Unmarshal(data, &receipt)
	return receipt
}

func copyM7RoleBinding(evidenceFS fs.FS, binding domain.M7ArtifactBinding, files map[string][]byte, seen map[string]struct{}) error {
	for _, item := range []struct {
		path   string
		digest string
	}{
		{path: binding.RunReceiptPath, digest: binding.RunReceiptSHA256},
		{path: binding.OutputPath, digest: binding.OutputSHA256},
	} {
		if _, duplicate := seen[item.path]; duplicate {
			return fmt.Errorf("application: M7 role artifact path %q is reused", item.path)
		}
		data, err := fs.ReadFile(evidenceFS, item.path)
		if err != nil {
			return fmt.Errorf("application: reopen M7 role artifact %q: %w", item.path, err)
		}
		if hashM7Capture(data) != item.digest {
			return fmt.Errorf("application: M7 role artifact %q differs from its frozen digest", item.path)
		}
		files[item.path] = append([]byte(nil), data...)
		seen[item.path] = struct{}{}
	}
	return nil
}

func copyM7TaskSetEvidence(evidenceFS fs.FS, taskSet domain.M7StudentTaskSetV1, files map[string][]byte, seen map[string]struct{}) error {
	paths := []string{taskSet.Source.SourcePath, taskSet.AnswerKeyPath, taskSet.AnswerKeyCheckPath}
	for _, task := range taskSet.Tasks {
		for _, item := range task.Items {
			paths = append(paths, item.SourcePath)
		}
	}
	checkBytes, err := fs.ReadFile(evidenceFS, taskSet.AnswerKeyCheckPath)
	if err != nil {
		return err
	}
	var checks domain.M7StudentAnswerKeyCheckSetV1
	if err := json.Unmarshal(checkBytes, &checks); err != nil {
		return err
	}
	for _, check := range checks.Checks {
		paths = append(paths, check.ReceiptPath)
	}
	for _, name := range paths {
		if _, exists := seen[name]; exists {
			continue
		}
		data, err := fs.ReadFile(evidenceFS, name)
		if err != nil {
			return fmt.Errorf("application: copy frozen M7 task evidence %q: %w", name, err)
		}
		files[name] = append([]byte(nil), data...)
		seen[name] = struct{}{}
	}
	return nil
}

func findM7CaptureTask(taskSet domain.M7StudentTaskSetV1, taskID string) (domain.M7StudentTaskV1, bool) {
	for _, task := range taskSet.Tasks {
		if task.ID == taskID {
			return task, true
		}
	}
	return domain.M7StudentTaskV1{}, false
}

func providerTransportOutcome(status int) string {
	if status == 0 {
		return "error"
	}
	return "returned"
}

func hashM7Capture(data []byte) string {
	digest := sha256.Sum256(data)
	return hex.EncodeToString(digest[:])
}
