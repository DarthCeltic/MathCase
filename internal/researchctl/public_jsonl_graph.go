package researchctl

import (
	"bufio"
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"sort"
	"strings"
)

const (
	publicGraphSchemaVersion = "mathcase-public-knowledge-graph-v1"
	publicGraphStatus        = "PUBLIC_SAFE_PARTIAL_SLICE"
	publicGraphMaxBytes      = 128 << 20
	publicGraphMaxRowBytes   = 4 << 20
)

// PublicJSONLGraph is an exact-statement lookup adapter for a hash-checked
// public-safe graph slice. It does not claim semantic retrieval. Callers must
// still search a richer owner-local graph when one is available.
type PublicJSONLGraph struct {
	indexSHA256    string
	manifestSHA256 string
	byStatement    map[string][]string
}

type publicGraphManifest struct {
	SchemaVersion              string         `json:"schema_version"`
	Status                     string         `json:"status"`
	RecordCount                int            `json:"record_count"`
	CohortCounts               map[string]int `json:"cohort_counts"`
	IndexPath                  string         `json:"index_path"`
	IndexSHA256                string         `json:"index_sha256"`
	M4Promotions               int            `json:"m4_promotions"`
	ExternalCalls              int            `json:"external_calls"`
	ExternalSpendUSD           float64        `json:"external_spend_usd"`
	ExcludedOwnerOnlyRecords   int            `json:"excluded_owner_only_records"`
	ExclusionNote              string         `json:"exclusion_note"`
	ExcludedSourceGraphRecords int            `json:"excluded_source_graph_records"`
	ExcludedHistoricalRecords  int            `json:"excluded_historical_aggregate_records"`
}

type publicGraphRow struct {
	CaseID          string `json:"case_id"`
	StatementSHA256 string `json:"statement_sha256"`
}

var requiredPublicGraphManifestFields = [...]string{
	"schema_version",
	"status",
	"record_count",
	"cohort_counts",
	"index_path",
	"index_sha256",
	"m4_promotions",
	"external_calls",
	"external_spend_usd",
	"excluded_owner_only_records",
	"exclusion_note",
	"excluded_source_graph_records",
	"excluded_historical_aggregate_records",
}

// OpenPublicJSONLGraph verifies a staged public-safe graph directory and
// loads its statement digests for exact duplicate checks. expectedManifestSHA256
// must come from an independently reviewed package inventory, not from the
// graph directory itself. The expected files are manifest.sha256, manifest.json,
// and the manifest-bound index.jsonl.
func OpenPublicJSONLGraph(root, expectedManifestSHA256 string) (*PublicJSONLGraph, error) {
	if strings.TrimSpace(root) == "" {
		return nil, errors.New("researchctl: public graph directory is required")
	}
	if !validSHA256(expectedManifestSHA256) {
		return nil, errors.New("researchctl: independently pinned public graph manifest SHA-256 is required")
	}
	rootInfo, err := os.Lstat(root)
	if err != nil {
		return nil, fmt.Errorf("researchctl: inspect public graph directory: %w", err)
	}
	if rootInfo.Mode()&os.ModeSymlink != 0 || !rootInfo.IsDir() {
		return nil, errors.New("researchctl: public graph root must be a regular directory")
	}

	manifestBytes, err := readPublicGraphFile(root, "manifest.json")
	if err != nil {
		return nil, err
	}
	manifestSHA := sha256Hex(manifestBytes)
	if manifestSHA != expectedManifestSHA256 {
		return nil, errors.New("researchctl: public graph manifest does not match the independently pinned SHA-256")
	}
	checksumBytes, err := readPublicGraphFile(root, "manifest.sha256")
	if err != nil {
		return nil, err
	}
	checksumFields := strings.Fields(string(checksumBytes))
	if len(checksumFields) != 2 || checksumFields[0] != manifestSHA || checksumFields[1] != "manifest.json" {
		return nil, errors.New("researchctl: public graph manifest checksum does not match manifest.json")
	}
	if err := requirePublicGraphManifestFields(manifestBytes); err != nil {
		return nil, err
	}

	var manifest publicGraphManifest
	decoder := json.NewDecoder(bytes.NewReader(manifestBytes))
	decoder.DisallowUnknownFields()
	if err := decoder.Decode(&manifest); err != nil {
		return nil, fmt.Errorf("researchctl: decode public graph manifest: %w", err)
	}
	if err := requireJSONEOF(decoder); err != nil {
		return nil, fmt.Errorf("researchctl: public graph manifest has trailing data: %w", err)
	}
	if manifest.SchemaVersion != publicGraphSchemaVersion || manifest.Status != publicGraphStatus ||
		manifest.RecordCount <= 0 || manifest.IndexPath != "index.jsonl" || !validSHA256(manifest.IndexSHA256) ||
		manifest.M4Promotions != 0 || manifest.ExternalCalls != 0 || manifest.ExternalSpendUSD != 0 ||
		manifest.ExcludedOwnerOnlyRecords < 0 || manifest.ExcludedSourceGraphRecords < 0 ||
		manifest.ExcludedHistoricalRecords < 0 || strings.TrimSpace(manifest.ExclusionNote) == "" {
		return nil, errors.New("researchctl: public graph manifest is outside the supported safe-slice contract")
	}
	cohortTotal := 0
	for cohort, count := range manifest.CohortCounts {
		if strings.TrimSpace(cohort) == "" || count < 0 {
			return nil, errors.New("researchctl: public graph manifest has an invalid cohort count")
		}
		cohortTotal += count
	}
	if cohortTotal != manifest.RecordCount {
		return nil, errors.New("researchctl: public graph cohort counts do not sum to record_count")
	}

	indexBytes, err := readPublicGraphFile(root, manifest.IndexPath)
	if err != nil {
		return nil, err
	}
	indexSHA := sha256Hex(indexBytes)
	if indexSHA != manifest.IndexSHA256 {
		return nil, errors.New("researchctl: public graph index hash does not match manifest.json")
	}
	byStatement, count, err := parsePublicGraphRows(indexBytes)
	if err != nil {
		return nil, err
	}
	if count != manifest.RecordCount {
		return nil, fmt.Errorf("researchctl: public graph has %d rows; manifest declares %d", count, manifest.RecordCount)
	}
	return &PublicJSONLGraph{indexSHA256: indexSHA, manifestSHA256: manifestSHA, byStatement: byStatement}, nil
}

// Search returns only exact statement-digest matches. The receipt hash binds
// the case, catalog snapshot, manifest, index, and deterministic match set.
func (g *PublicJSONLGraph) Search(ctx context.Context, binding CaseBinding) (KnowledgeSearchResult, error) {
	if g == nil || ctx == nil {
		return KnowledgeSearchResult{}, errors.New("researchctl: graph and context are required")
	}
	if err := ctx.Err(); err != nil {
		return KnowledgeSearchResult{}, err
	}
	if err := binding.Validate(); err != nil {
		return KnowledgeSearchResult{}, err
	}
	if !validSHA256(binding.LeanStatementSHA256) {
		return KnowledgeSearchResult{}, errors.New("researchctl: exact public graph lookup requires the Lean statement SHA-256")
	}
	caseIDs := append([]string(nil), g.byStatement[binding.LeanStatementSHA256]...)
	sort.Strings(caseIDs)
	return newKnowledgeSearchResult(binding, GraphScopePublic, g.manifestSHA256, g.indexSHA256,
		caseIDs, 0, "", "", "")
}

func readPublicGraphFile(root, name string) ([]byte, error) {
	if filepath.Base(name) != name || name == "." || name == ".." {
		return nil, errors.New("researchctl: public graph file name is not a direct child")
	}
	path := filepath.Join(root, name)
	info, err := os.Lstat(path)
	if err != nil {
		return nil, fmt.Errorf("researchctl: inspect public graph file %s: %w", name, err)
	}
	if info.Mode()&os.ModeSymlink != 0 || !info.Mode().IsRegular() || info.Size() < 0 || info.Size() > publicGraphMaxBytes {
		return nil, fmt.Errorf("researchctl: public graph file %s is not a bounded regular file", name)
	}
	file, err := os.Open(path)
	if err != nil {
		return nil, fmt.Errorf("researchctl: open public graph file %s: %w", name, err)
	}
	defer file.Close()
	data, err := io.ReadAll(io.LimitReader(file, publicGraphMaxBytes+1))
	if err != nil {
		return nil, fmt.Errorf("researchctl: read public graph file %s: %w", name, err)
	}
	if len(data) > publicGraphMaxBytes {
		return nil, fmt.Errorf("researchctl: public graph file %s exceeds its bound", name)
	}
	return data, nil
}

func parsePublicGraphRows(data []byte) (map[string][]string, int, error) {
	scanner := bufio.NewScanner(bytes.NewReader(data))
	scanner.Buffer(make([]byte, 64*1024), publicGraphMaxRowBytes)
	byStatement := make(map[string][]string)
	seenCaseIDs := make(map[string]struct{})
	count := 0
	for scanner.Scan() {
		line := scanner.Bytes()
		if len(bytes.TrimSpace(line)) == 0 {
			return nil, 0, errors.New("researchctl: public graph index contains a blank row")
		}
		var row publicGraphRow
		decoder := json.NewDecoder(bytes.NewReader(line))
		decoder.DisallowUnknownFields()
		if err := decoder.Decode(&row); err != nil {
			return nil, 0, fmt.Errorf("researchctl: decode public graph row %d: %w", count+1, err)
		}
		if err := requireJSONEOF(decoder); err != nil {
			return nil, 0, fmt.Errorf("researchctl: public graph row %d has trailing data: %w", count+1, err)
		}
		if strings.TrimSpace(row.CaseID) == "" || len(row.CaseID) > 512 || !validSHA256(row.StatementSHA256) {
			return nil, 0, fmt.Errorf("researchctl: public graph row %d lacks a bounded case ID or canonical statement digest", count+1)
		}
		if _, exists := seenCaseIDs[row.CaseID]; exists {
			return nil, 0, fmt.Errorf("researchctl: public graph repeats case ID %q", row.CaseID)
		}
		seenCaseIDs[row.CaseID] = struct{}{}
		byStatement[row.StatementSHA256] = append(byStatement[row.StatementSHA256], row.CaseID)
		count++
	}
	if err := scanner.Err(); err != nil {
		return nil, 0, fmt.Errorf("researchctl: scan public graph index: %w", err)
	}
	return byStatement, count, nil
}

func requirePublicGraphManifestFields(data []byte) error {
	var fields map[string]json.RawMessage
	if err := json.Unmarshal(data, &fields); err != nil {
		return fmt.Errorf("researchctl: decode public graph manifest fields: %w", err)
	}
	for _, name := range requiredPublicGraphManifestFields {
		value, exists := fields[name]
		if !exists || bytes.Equal(bytes.TrimSpace(value), []byte("null")) {
			return fmt.Errorf("researchctl: public graph manifest is missing required field %q", name)
		}
	}
	return nil
}

func requireJSONEOF(decoder *json.Decoder) error {
	var trailing any
	if err := decoder.Decode(&trailing); err != io.EOF {
		if err == nil {
			return errors.New("more than one JSON value")
		}
		return err
	}
	return nil
}
