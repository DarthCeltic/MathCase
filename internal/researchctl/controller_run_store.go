package researchctl

import (
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"sort"
	"strings"
)

const maxLocalControllerRunBytes = 8 << 20
const maxLocalControllerRunsPerCase = 4096
const maxLocalControllerRunListingBytes = 64 << 20

type LocalControllerRunStoredReceipt struct {
	CaseID        string `json:"case_id"`
	RunID         string `json:"run_id"`
	Path          string `json:"path"`
	RelativePath  string `json:"relative_path"`
	ReceiptSHA256 string `json:"receipt_sha256"`
	FileSHA256    string `json:"file_sha256"`
	ByteLength    int    `json:"byte_length"`
}

type localControllerRunEnvelope struct {
	SchemaVersion string                    `json:"schema_version"`
	Receipt       LocalControllerRunReceipt `json:"receipt"`
	ReceiptSHA256 string                    `json:"receipt_sha256"`
}

// LocalControllerRunStore writes one immutable file per run ID. O_EXCL makes
// a repeated run unable to overwrite the original receipt.
type LocalControllerRunStore struct {
	root string
}

func NewLocalControllerRunStore(root string) (*LocalControllerRunStore, error) {
	if strings.TrimSpace(root) == "" {
		return nil, errors.New("researchctl: local controller receipt root is required")
	}
	absolute, err := filepath.Abs(root)
	if err != nil {
		return nil, fmt.Errorf("researchctl: resolve local controller receipt root: %w", err)
	}
	return &LocalControllerRunStore{root: filepath.Clean(absolute)}, nil
}

// Append stores a run only after reconstructing its deterministic local role
// outputs from the exact immutable case record. A self-consistent receipt hash
// alone is not sufficient: callers must not be able to persist invented role
// results under a real case binding.
func (s *LocalControllerRunStore) Append(record Record, receipt LocalControllerRunReceipt) (LocalControllerRunStoredReceipt, error) {
	if s == nil || s.root == "" {
		return LocalControllerRunStoredReceipt{}, errors.New("researchctl: local controller receipt store is not initialized")
	}
	if err := ValidateLocalControllerRun(record, receipt); err != nil {
		return LocalControllerRunStoredReceipt{}, fmt.Errorf("researchctl: refuse local controller receipt not reproduced by its case: %w", err)
	}
	return s.appendValidatedReceipt(receipt)
}

// appendValidatedReceipt writes a self-contained receipt that already passed
// its appropriate producer-side validation. It is private so CLI and package
// callers must use Append and provide the exact case record.
func (s *LocalControllerRunStore) appendValidatedReceipt(receipt LocalControllerRunReceipt) (LocalControllerRunStoredReceipt, error) {
	if s == nil || s.root == "" {
		return LocalControllerRunStoredReceipt{}, errors.New("researchctl: local controller receipt store is not initialized")
	}
	if err := ValidateLocalControllerRunReceipt(receipt); err != nil {
		return LocalControllerRunStoredReceipt{}, fmt.Errorf("researchctl: refuse invalid local controller receipt: %w", err)
	}
	receiptBytes, err := json.Marshal(receipt)
	if err != nil {
		return LocalControllerRunStoredReceipt{}, fmt.Errorf("researchctl: encode local controller receipt: %w", err)
	}
	envelope := localControllerRunEnvelope{
		SchemaVersion: LocalControllerRunEnvelopeSchemaVersion,
		Receipt:       receipt,
		ReceiptSHA256: sha256Hex(receiptBytes),
	}
	encoded, err := json.MarshalIndent(envelope, "", "  ")
	if err != nil {
		return LocalControllerRunStoredReceipt{}, fmt.Errorf("researchctl: encode local controller receipt envelope: %w", err)
	}
	if len(encoded) > maxLocalControllerRunBytes {
		return LocalControllerRunStoredReceipt{}, errors.New("researchctl: local controller receipt exceeds the storage size limit")
	}

	relative := filepath.Join(receipt.CaseID, receipt.RunID+".json")
	path := filepath.Join(s.root, relative)
	stored := LocalControllerRunStoredReceipt{
		CaseID: receipt.CaseID, RunID: receipt.RunID, Path: path,
		RelativePath: filepath.ToSlash(relative), ReceiptSHA256: envelope.ReceiptSHA256,
		ByteLength: len(encoded),
	}
	if err := os.MkdirAll(filepath.Dir(path), 0o700); err != nil {
		return stored, fmt.Errorf("researchctl: create local controller receipt directory: %w", err)
	}
	file, err := os.OpenFile(path, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0o600)
	if err != nil {
		if os.IsExist(err) {
			return stored, fmt.Errorf("researchctl: local controller receipt already exists; refusing overwrite: %w", err)
		}
		return stored, fmt.Errorf("researchctl: create local controller receipt file: %w", err)
	}
	written, writeErr := file.Write(encoded)
	if writeErr == nil && written != len(encoded) {
		writeErr = io.ErrShortWrite
	}
	if writeErr == nil {
		writeErr = file.Sync()
	}
	closeErr := file.Close()
	if writeErr != nil {
		return stored, fmt.Errorf("researchctl: write local controller receipt at %s (partial bytes are preserved): %w", path, writeErr)
	}
	if closeErr != nil {
		return stored, fmt.Errorf("researchctl: close local controller receipt at %s (file is preserved): %w", path, closeErr)
	}
	stored.FileSHA256 = sha256Hex(encoded)
	return stored, nil
}

// List returns every validated run receipt summary for one case in run-ID
// order. A malformed, partial, unexpected, or oversized entry fails the whole
// listing so callers cannot mistake an incomplete directory for a complete
// history. Missing case directories produce an empty list.
func (s *LocalControllerRunStore) List(caseID string) ([]LocalControllerRunStoredReceipt, error) {
	if s == nil || s.root == "" {
		return nil, errors.New("researchctl: local controller receipt store is not initialized")
	}
	if !validLocalControllerCaseID(caseID) {
		return nil, errors.New("researchctl: local controller case identity is invalid")
	}
	caseDir := filepath.Join(s.root, caseID)
	dirInfo, err := os.Lstat(caseDir)
	if err != nil {
		if errors.Is(err, os.ErrNotExist) {
			return []LocalControllerRunStoredReceipt{}, nil
		}
		return nil, fmt.Errorf("researchctl: inspect local controller receipt directory: %w", err)
	}
	if !dirInfo.IsDir() || dirInfo.Mode()&os.ModeSymlink != 0 {
		return nil, errors.New("researchctl: local controller case path is not a regular directory")
	}
	entries, err := os.ReadDir(caseDir)
	if err != nil {
		return nil, fmt.Errorf("researchctl: list local controller receipts: %w", err)
	}
	if len(entries) > maxLocalControllerRunsPerCase {
		return nil, errors.New("researchctl: local controller receipt count exceeds the listing limit")
	}

	storedReceipts := make([]LocalControllerRunStoredReceipt, 0, len(entries))
	var totalBytes int64
	for _, entry := range entries {
		name := entry.Name()
		if !strings.HasSuffix(name, ".json") {
			return nil, fmt.Errorf("researchctl: unexpected entry in local controller receipt directory: %s", name)
		}
		runID := strings.TrimSuffix(name, ".json")
		if !validLocalControllerRunID(runID) {
			return nil, fmt.Errorf("researchctl: invalid local controller receipt filename: %s", name)
		}
		path := filepath.Join(caseDir, name)
		info, err := os.Lstat(path)
		if err != nil {
			return nil, fmt.Errorf("researchctl: inspect local controller receipt %s: %w", name, err)
		}
		if !info.Mode().IsRegular() || info.Mode()&os.ModeSymlink != 0 {
			return nil, fmt.Errorf("researchctl: local controller receipt %s is not a regular file", name)
		}
		if info.Size() < 0 || info.Size() > maxLocalControllerRunBytes {
			return nil, fmt.Errorf("researchctl: local controller receipt %s exceeds the size limit", name)
		}
		totalBytes += info.Size()
		if totalBytes > maxLocalControllerRunListingBytes {
			return nil, errors.New("researchctl: local controller receipt listing exceeds the total size limit")
		}
		_, stored, err := s.Load(caseID, runID)
		if err != nil {
			return nil, fmt.Errorf("researchctl: validate listed local controller receipt %s: %w", name, err)
		}
		storedReceipts = append(storedReceipts, stored)
	}
	sort.Slice(storedReceipts, func(i, j int) bool {
		return storedReceipts[i].RunID < storedReceipts[j].RunID
	})
	return storedReceipts, nil
}

func (s *LocalControllerRunStore) Load(caseID, runID string) (LocalControllerRunReceipt, LocalControllerRunStoredReceipt, error) {
	if s == nil || s.root == "" {
		return LocalControllerRunReceipt{}, LocalControllerRunStoredReceipt{}, errors.New("researchctl: local controller receipt store is not initialized")
	}
	if !validLocalControllerCaseID(caseID) || !validLocalControllerRunID(runID) {
		return LocalControllerRunReceipt{}, LocalControllerRunStoredReceipt{}, errors.New("researchctl: local controller receipt identity is invalid")
	}
	relative := filepath.Join(caseID, runID+".json")
	path := filepath.Join(s.root, relative)
	caseDirInfo, err := os.Lstat(filepath.Join(s.root, caseID))
	if err != nil {
		return LocalControllerRunReceipt{}, LocalControllerRunStoredReceipt{}, fmt.Errorf("researchctl: inspect local controller receipt directory: %w", err)
	}
	if !caseDirInfo.IsDir() || caseDirInfo.Mode()&os.ModeSymlink != 0 {
		return LocalControllerRunReceipt{}, LocalControllerRunStoredReceipt{}, errors.New("researchctl: local controller case path is not a regular directory")
	}
	info, err := os.Lstat(path)
	if err != nil {
		return LocalControllerRunReceipt{}, LocalControllerRunStoredReceipt{}, fmt.Errorf("researchctl: inspect local controller receipt: %w", err)
	}
	if !info.Mode().IsRegular() || info.Mode()&os.ModeSymlink != 0 {
		return LocalControllerRunReceipt{}, LocalControllerRunStoredReceipt{}, errors.New("researchctl: local controller receipt path is not a regular file")
	}
	if info.Size() > maxLocalControllerRunBytes {
		return LocalControllerRunReceipt{}, LocalControllerRunStoredReceipt{}, errors.New("researchctl: stored local controller receipt exceeds the size limit")
	}
	data, err := os.ReadFile(path)
	if err != nil {
		return LocalControllerRunReceipt{}, LocalControllerRunStoredReceipt{}, fmt.Errorf("researchctl: read local controller receipt: %w", err)
	}
	if len(data) > maxLocalControllerRunBytes {
		return LocalControllerRunReceipt{}, LocalControllerRunStoredReceipt{}, errors.New("researchctl: stored local controller receipt exceeds the size limit")
	}
	decoder := json.NewDecoder(bytes.NewReader(data))
	decoder.DisallowUnknownFields()
	var envelope localControllerRunEnvelope
	if err := decoder.Decode(&envelope); err != nil {
		return LocalControllerRunReceipt{}, LocalControllerRunStoredReceipt{}, fmt.Errorf("researchctl: decode local controller receipt envelope: %w", err)
	}
	var trailing any
	if err := decoder.Decode(&trailing); err != io.EOF {
		return LocalControllerRunReceipt{}, LocalControllerRunStoredReceipt{}, errors.New("researchctl: stored local controller receipt has trailing data")
	}
	if envelope.SchemaVersion != LocalControllerRunEnvelopeSchemaVersion {
		return LocalControllerRunReceipt{}, LocalControllerRunStoredReceipt{}, errors.New("researchctl: unsupported local controller receipt envelope")
	}
	receiptBytes, err := json.Marshal(envelope.Receipt)
	if err != nil {
		return LocalControllerRunReceipt{}, LocalControllerRunStoredReceipt{}, err
	}
	if sha256Hex(receiptBytes) != envelope.ReceiptSHA256 {
		return LocalControllerRunReceipt{}, LocalControllerRunStoredReceipt{}, errors.New("researchctl: stored local controller receipt hash mismatch")
	}
	if err := ValidateLocalControllerRunReceipt(envelope.Receipt); err != nil {
		return LocalControllerRunReceipt{}, LocalControllerRunStoredReceipt{}, err
	}
	if envelope.Receipt.CaseID != caseID || envelope.Receipt.RunID != runID {
		return LocalControllerRunReceipt{}, LocalControllerRunStoredReceipt{}, errors.New("researchctl: stored local controller receipt path identity mismatch")
	}
	stored := LocalControllerRunStoredReceipt{
		CaseID: caseID, RunID: runID, Path: path, RelativePath: filepath.ToSlash(relative),
		ReceiptSHA256: envelope.ReceiptSHA256, FileSHA256: sha256Hex(data), ByteLength: len(data),
	}
	return envelope.Receipt, stored, nil
}

func validLocalControllerCaseID(caseID string) bool {
	return strings.HasPrefix(caseID, "mc-") && validSHA256(strings.TrimPrefix(caseID, "mc-"))
}

func validLocalControllerRunID(runID string) bool {
	return strings.HasPrefix(runID, "lcr-") && validSHA256(strings.TrimPrefix(runID, "lcr-"))
}
