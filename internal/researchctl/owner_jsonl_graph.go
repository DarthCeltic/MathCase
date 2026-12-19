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
	"strings"
)

const (
	ownerGraphSchemaVersion = "mathcase-owner-knowledge-graph-v2"
	ownerGraphStatus        = "OWNER_LOCAL_NORMALIZED"
	ownerGraphHashBasis     = "SHA256_UTF8_LEAN_STATEMENT_EXACT"
	ownerGraphMaxBytes      = 128 << 20
	ownerGraphMaxRowBytes   = 4 << 20
)

type ownerGraphCorrection struct {
	CaseID                    string `json:"case_id"`
	SourceStatementSHA256     string `json:"source_statement_sha256"`
	RecomputedStatementSHA256 string `json:"recomputed_statement_sha256"`
	SourceRowSHA256           string `json:"source_row_sha256"`
}

type ownerGraphManifest struct {
	SchemaVersion                string                 `json:"schema_version"`
	Status                       string                 `json:"status"`
	StatementHashBasis           string                 `json:"statement_hash_basis"`
	NormalizerScriptSHA256       string                 `json:"normalizer_script_sha256"`
	SourceBuildReportSHA256      string                 `json:"source_build_report_sha256"`
	SourceIndexSHA256            string                 `json:"source_index_sha256"`
	SourceAttemptsSHA256         string                 `json:"source_attempts_sha256"`
	RecordCount                  int                    `json:"record_count"`
	StatementHashCorrectionCount int                    `json:"statement_hash_correction_count"`
	StatementHashCorrections     []ownerGraphCorrection `json:"statement_hash_corrections"`
	IndexPath                    string                 `json:"index_path"`
	IndexSHA256                  string                 `json:"index_sha256"`
	AttemptsPath                 string                 `json:"attempts_path"`
	AttemptsSHA256               string                 `json:"attempts_sha256"`
	M4Promotions                 int                    `json:"m4_promotions"`
	ExternalCalls                int                    `json:"external_calls"`
	CostUSD                      float64                `json:"cost_usd"`
	PublicExport                 bool                   `json:"public_export"`
}

type ownerGraphRow struct {
	CaseID                 string   `json:"case_id"`
	LeanStatementExact     string   `json:"lean_statement_exact"`
	StatementSHA256        string   `json:"statement_sha256"`
	StatementHashBasis     string   `json:"statement_hash_basis"`
	SourceStatementSHA     string   `json:"source_statement_sha256"`
	GraphRowSHA256         string   `json:"-"`
	LeanStatus             string   `json:"lean_status,omitempty"`
	Axioms                 []string `json:"axioms,omitempty"`
	ReceiptSHA256          string   `json:"-"`
	SourceHashes           []string `json:"-"`
	CompiledArtifactSHA256 string   `json:"-"`
	M0Status               string   `json:"m0_status,omitempty"`
	M4Status               string   `json:"m4_status,omitempty"`
	NoveltyStatus          string   `json:"novelty_status,omitempty"`
}

// OwnerJSONLGraph loads a hash-pinned owner-only graph snapshot. It provides
// exact statement lookup only; it does not rank or infer related theorems.
type OwnerJSONLGraph struct {
	manifestSHA256                      string
	indexSHA256                         string
	normalizerScriptSHA256              string
	normalizerBindingStatus             string
	byStatement                         map[string][]string
	byCaseID                            map[string]ownerGraphRow
	dependenciesByTarget                map[string][]KnowledgeDependencyEdge
	dependencyOverlayManifestSHA256     string
	dependencyOverlayEdgeFileSHA256     string
	longFormResultCards                 []ownerLongFormResultCardLoaded
	longFormResultOverlayManifestSHA256 string
	longFormResultOverlayRecordsSHA256  string
	correctionCount                     int
	manifest                            ownerGraphManifest
}

// OpenOwnerJSONLGraph verifies a normalized owner-only graph v2 directory.
// expectedManifestSHA256 must be carried independently by the operator.
func OpenOwnerJSONLGraph(root, expectedManifestSHA256 string) (*OwnerJSONLGraph, error) {
	return openOwnerJSONLGraph(root, expectedManifestSHA256, false)
}

// OpenOwnerJSONLGraphAllowLegacyNormalizerUnbound explicitly opens an older
// normalized v2 snapshot whose manifest hash does not bind the normalizer
// script. Results retain that provenance gap in their graph-context receipt.
func OpenOwnerJSONLGraphAllowLegacyNormalizerUnbound(root, expectedManifestSHA256 string) (*OwnerJSONLGraph, error) {
	return openOwnerJSONLGraph(root, expectedManifestSHA256, true)
}

func openOwnerJSONLGraph(root, expectedManifestSHA256 string, allowLegacyNormalizerUnbound bool) (*OwnerJSONLGraph, error) {
	if strings.TrimSpace(root) == "" {
		return nil, errors.New("researchctl: owner graph directory is required")
	}
	if !validSHA256(expectedManifestSHA256) {
		return nil, errors.New("researchctl: independently pinned owner graph manifest SHA-256 is required")
	}
	rootInfo, err := os.Lstat(root)
	if err != nil {
		return nil, fmt.Errorf("researchctl: inspect owner graph directory: %w", err)
	}
	if rootInfo.Mode()&os.ModeSymlink != 0 || !rootInfo.IsDir() {
		return nil, errors.New("researchctl: owner graph root must be a regular directory")
	}
	manifestBytes, err := readOwnerGraphFile(root, "manifest.json")
	if err != nil {
		return nil, err
	}
	manifestSHA := sha256Hex(manifestBytes)
	if manifestSHA != expectedManifestSHA256 {
		return nil, errors.New("researchctl: owner graph manifest does not match the independent SHA-256 pin")
	}
	checksumBytes, err := readOwnerGraphFile(root, "manifest.sha256")
	if err != nil {
		return nil, err
	}
	checksumFields := strings.Fields(string(checksumBytes))
	if len(checksumFields) != 2 || checksumFields[0] != manifestSHA || checksumFields[1] != "manifest.json" {
		return nil, errors.New("researchctl: owner graph checksum does not match manifest.json")
	}
	if _, err := uniqueJSONObject(manifestBytes); err != nil {
		return nil, fmt.Errorf("researchctl: owner graph manifest JSON is ambiguous: %w", err)
	}
	var manifest ownerGraphManifest
	if err := decodeStrict(manifestBytes, &manifest); err != nil {
		return nil, fmt.Errorf("researchctl: decode owner graph manifest: %w", err)
	}
	if err := validateOwnerGraphManifest(manifest, allowLegacyNormalizerUnbound); err != nil {
		return nil, err
	}
	indexBytes, err := readOwnerGraphFile(root, manifest.IndexPath)
	if err != nil {
		return nil, err
	}
	if sha256Hex(indexBytes) != manifest.IndexSHA256 {
		return nil, errors.New("researchctl: normalized owner graph index does not match manifest.json")
	}
	attemptBytes, err := readOwnerGraphFile(root, manifest.AttemptsPath)
	if err != nil {
		return nil, err
	}
	if sha256Hex(attemptBytes) != manifest.AttemptsSHA256 {
		return nil, errors.New("researchctl: owner graph attempts do not match manifest.json")
	}
	byStatement, byCaseID, count, corrections, err := parseOwnerGraphRows(indexBytes, manifest.StatementHashCorrections)
	if err != nil {
		return nil, err
	}
	if count != manifest.RecordCount || corrections != manifest.StatementHashCorrectionCount {
		return nil, fmt.Errorf("researchctl: owner graph rows=%d corrections=%d; manifest declares %d and %d", count, corrections, manifest.RecordCount, manifest.StatementHashCorrectionCount)
	}
	normalizerBindingStatus := "SCRIPT_HASH_PINNED"
	if manifest.NormalizerScriptSHA256 == "" {
		normalizerBindingStatus = "LEGACY_NORMALIZER_HASH_UNBOUND"
	}
	return &OwnerJSONLGraph{
		manifestSHA256: manifestSHA, indexSHA256: manifest.IndexSHA256,
		normalizerScriptSHA256: manifest.NormalizerScriptSHA256, normalizerBindingStatus: normalizerBindingStatus,
		byStatement: byStatement, byCaseID: byCaseID, dependenciesByTarget: make(map[string][]KnowledgeDependencyEdge),
		correctionCount: corrections, manifest: manifest,
	}, nil
}

func (g *OwnerJSONLGraph) Search(ctx context.Context, binding CaseBinding) (KnowledgeSearchResult, error) {
	if g == nil || ctx == nil {
		return KnowledgeSearchResult{}, errors.New("researchctl: owner graph and context are required")
	}
	if err := ctx.Err(); err != nil {
		return KnowledgeSearchResult{}, err
	}
	if err := binding.Validate(); err != nil {
		return KnowledgeSearchResult{}, err
	}
	if !validSHA256(binding.LeanStatementSHA256) {
		return KnowledgeSearchResult{}, errors.New("researchctl: exact owner graph lookup requires the Lean statement SHA-256")
	}
	caseIDs := append([]string(nil), g.byStatement[binding.LeanStatementSHA256]...)
	for _, card := range g.longFormResultCards {
		if card.card.LeanStatementSHA256 == binding.LeanStatementSHA256 {
			caseIDs = append(caseIDs, card.card.CaseID)
		}
	}
	caseIDs = sortedUniqueStrings(caseIDs)
	result, err := newKnowledgeSearchResult(binding, GraphScopeOwnerLocal, g.manifestSHA256, g.indexSHA256,
		caseIDs, g.correctionCount, g.manifest.SourceBuildReportSHA256, g.manifest.SourceIndexSHA256,
		g.manifest.SourceAttemptsSHA256)
	if err != nil {
		return KnowledgeSearchResult{}, err
	}
	result.NormalizerScriptSHA256 = g.normalizerScriptSHA256
	result.NormalizerBindingStatus = g.normalizerBindingStatus
	result.LongFormResultOverlayManifestSHA256 = g.longFormResultOverlayManifestSHA256
	result.LongFormResultOverlayRecordsSHA256 = g.longFormResultOverlayRecordsSHA256
	if err := bindLongFormResultOverlaySearchReceipt(&result); err != nil {
		return KnowledgeSearchResult{}, err
	}
	rows := make(map[string]ownerGraphRow, len(caseIDs)+4)
	longFormRows := make(map[string]KnowledgeGraphRecord)
	var edges []KnowledgeDependencyEdge
	for _, caseID := range caseIDs {
		row, ok := g.byCaseID[caseID]
		if ok {
			rows[caseID] = row
			for _, edge := range g.dependenciesByTarget[caseID] {
				edges = append(edges, edge)
				source, ok := g.byCaseID[edge.SourceCaseID]
				if !ok {
					return KnowledgeSearchResult{}, fmt.Errorf("researchctl: dependency source %q is absent from the owner graph", edge.SourceCaseID)
				}
				rows[edge.SourceCaseID] = source
			}
			continue
		}
		for _, card := range g.longFormResultCards {
			if card.card.CaseID == caseID && card.card.LeanStatementSHA256 == binding.LeanStatementSHA256 {
				longFormRows[caseID] = knowledgeGraphRecordFromLongFormResult(card, g.longFormResultOverlayManifestSHA256)
				break
			}
		}
		if _, ok := longFormRows[caseID]; !ok {
			return KnowledgeSearchResult{}, fmt.Errorf("researchctl: exact owner graph match %q lacks its normalized or long-form record", caseID)
		}
	}
	graphRecords := make([]KnowledgeGraphRecord, 0, len(rows)+len(longFormRows))
	for _, row := range rows {
		graphRecords = append(graphRecords, knowledgeGraphRecordFromOwnerRow(row))
	}
	for _, row := range longFormRows {
		graphRecords = append(graphRecords, row)
	}
	if err := bindKnowledgeGraphContext(binding, &result, graphRecords, edges,
		g.dependencyOverlayManifestSHA256, g.dependencyOverlayEdgeFileSHA256,
		g.longFormResultOverlayManifestSHA256, g.longFormResultOverlayRecordsSHA256); err != nil {
		return KnowledgeSearchResult{}, err
	}
	return result, nil
}

func validateOwnerGraphManifest(manifest ownerGraphManifest, allowLegacyNormalizerUnbound bool) error {
	normalizerPinValid := validSHA256(manifest.NormalizerScriptSHA256)
	if !normalizerPinValid && !(allowLegacyNormalizerUnbound && manifest.NormalizerScriptSHA256 == "") {
		return errors.New("researchctl: owner graph manifest does not bind its normalizer script; use the explicit legacy-open path only for a hash-pinned archived snapshot")
	}
	if manifest.SchemaVersion != ownerGraphSchemaVersion || manifest.Status != ownerGraphStatus ||
		manifest.StatementHashBasis != ownerGraphHashBasis || manifest.RecordCount <= 0 ||
		manifest.StatementHashCorrectionCount < 0 || manifest.StatementHashCorrectionCount != len(manifest.StatementHashCorrections) ||
		manifest.IndexPath != "index.jsonl" || manifest.AttemptsPath != "attempts.jsonl" ||
		!validSHA256(manifest.SourceBuildReportSHA256) || !validSHA256(manifest.SourceIndexSHA256) ||
		!validSHA256(manifest.SourceAttemptsSHA256) || !validSHA256(manifest.IndexSHA256) || !validSHA256(manifest.AttemptsSHA256) ||
		manifest.M4Promotions != 0 || manifest.ExternalCalls != 0 || manifest.CostUSD != 0 || manifest.PublicExport {
		return errors.New("researchctl: owner graph manifest is outside the supported owner-only, normalized, zero-cost contract")
	}
	seen := make(map[string]struct{}, len(manifest.StatementHashCorrections))
	for _, correction := range manifest.StatementHashCorrections {
		if strings.TrimSpace(correction.CaseID) == "" || len(correction.CaseID) > 512 ||
			!validSHA256(correction.SourceStatementSHA256) || !validSHA256(correction.RecomputedStatementSHA256) ||
			!validSHA256(correction.SourceRowSHA256) || correction.SourceStatementSHA256 == correction.RecomputedStatementSHA256 {
			return errors.New("researchctl: owner graph manifest contains an invalid statement-hash correction")
		}
		if _, exists := seen[correction.CaseID]; exists {
			return errors.New("researchctl: owner graph manifest repeats a correction case ID")
		}
		seen[correction.CaseID] = struct{}{}
	}
	return nil
}

func parseOwnerGraphRows(data []byte, declaredCorrections []ownerGraphCorrection) (map[string][]string, map[string]ownerGraphRow, int, int, error) {
	scanner := bufio.NewScanner(bytes.NewReader(data))
	scanner.Buffer(make([]byte, 64*1024), ownerGraphMaxRowBytes)
	byStatement := make(map[string][]string)
	byCaseID := make(map[string]ownerGraphRow)
	seenCaseIDs := make(map[string]struct{})
	correctionByCase := make(map[string]ownerGraphCorrection, len(declaredCorrections))
	for _, correction := range declaredCorrections {
		correctionByCase[correction.CaseID] = correction
	}
	count := 0
	corrections := 0
	for scanner.Scan() {
		line := scanner.Bytes()
		if len(bytes.TrimSpace(line)) == 0 {
			return nil, nil, 0, 0, errors.New("researchctl: normalized owner graph contains a blank row")
		}
		fields, err := uniqueJSONObject(line)
		if err != nil {
			return nil, nil, 0, 0, fmt.Errorf("researchctl: decode owner graph row %d: %w", count+1, err)
		}
		var row ownerGraphRow
		if err := unmarshalOwnerGraphRow(fields, &row); err != nil {
			return nil, nil, 0, 0, fmt.Errorf("researchctl: decode owner graph row %d: %w", count+1, err)
		}
		if strings.TrimSpace(row.CaseID) == "" || len(row.CaseID) > 512 || row.StatementHashBasis != ownerGraphHashBasis ||
			row.LeanStatementExact == "" || !validSHA256(row.StatementSHA256) ||
			sha256Hex([]byte(row.LeanStatementExact)) != row.StatementSHA256 {
			return nil, nil, 0, 0, fmt.Errorf("researchctl: owner graph row %d lacks a canonical exact Lean statement binding", count+1)
		}
		if _, exists := seenCaseIDs[row.CaseID]; exists {
			return nil, nil, 0, 0, fmt.Errorf("researchctl: owner graph repeats case ID %q", row.CaseID)
		}
		seenCaseIDs[row.CaseID] = struct{}{}
		if row.SourceStatementSHA != "" {
			correction, exists := correctionByCase[row.CaseID]
			if !exists || correction.SourceStatementSHA256 != row.SourceStatementSHA || correction.RecomputedStatementSHA256 != row.StatementSHA256 {
				return nil, nil, 0, 0, fmt.Errorf("researchctl: owner graph row %q has an unbound source hash correction", row.CaseID)
			}
			delete(correctionByCase, row.CaseID)
			corrections++
		} else if _, exists := correctionByCase[row.CaseID]; exists {
			return nil, nil, 0, 0, fmt.Errorf("researchctl: owner graph correction for %q is absent from its row", row.CaseID)
		}
		row.GraphRowSHA256 = sha256Hex(bytes.TrimRight(line, "\r\n"))
		byStatement[row.StatementSHA256] = append(byStatement[row.StatementSHA256], row.CaseID)
		byCaseID[row.CaseID] = row
		count++
	}
	if err := scanner.Err(); err != nil {
		return nil, nil, 0, 0, fmt.Errorf("researchctl: scan owner graph index: %w", err)
	}
	if len(correctionByCase) != 0 {
		return nil, nil, 0, 0, errors.New("researchctl: owner graph manifest declares a correction not present in the index")
	}
	return byStatement, byCaseID, count, corrections, nil
}

func unmarshalOwnerGraphRow(fields map[string]json.RawMessage, row *ownerGraphRow) error {
	for name, target := range map[string]any{
		"case_id":              &row.CaseID,
		"lean_statement_exact": &row.LeanStatementExact,
		"statement_sha256":     &row.StatementSHA256,
		"statement_hash_basis": &row.StatementHashBasis,
	} {
		if err := json.Unmarshal(fields[name], target); err != nil {
			return fmt.Errorf("field %q: %w", name, err)
		}
	}
	for name, target := range map[string]any{
		"source_statement_sha256": &row.SourceStatementSHA,
		"lean_status":             &row.LeanStatus,
		"m0_status":               &row.M0Status,
		"m4_status":               &row.M4Status,
		"novelty_status":          &row.NoveltyStatus,
	} {
		if raw, exists := fields[name]; exists {
			if err := json.Unmarshal(raw, target); err != nil {
				return fmt.Errorf("field %q: %w", name, err)
			}
		}
	}
	if raw, exists := fields["axioms"]; exists {
		if err := json.Unmarshal(raw, &row.Axioms); err != nil {
			return fmt.Errorf("field %q: %w", "axioms", err)
		}
	}
	if raw, exists := fields["receipt"]; exists {
		receiptFields, err := uniqueJSONObject(raw)
		if err != nil {
			return fmt.Errorf("field %q: %w", "receipt", err)
		}
		if digestRaw, ok := receiptFields["sha256"]; ok {
			if err := json.Unmarshal(digestRaw, &row.ReceiptSHA256); err != nil || !validSHA256(row.ReceiptSHA256) {
				return errors.New("researchctl: owner graph receipt lacks a canonical SHA-256")
			}
		}
	}
	if raw, exists := fields["source"]; exists {
		sourceFields, err := uniqueJSONObject(raw)
		if err != nil {
			return fmt.Errorf("field %q: %w", "source", err)
		}
		for name, digestRaw := range sourceFields {
			if !strings.HasSuffix(strings.ToLower(name), "sha256") {
				continue
			}
			var digest string
			if err := json.Unmarshal(digestRaw, &digest); err != nil || !validSHA256(digest) {
				return fmt.Errorf("researchctl: owner graph source field %q is not a canonical SHA-256", name)
			}
			row.SourceHashes = append(row.SourceHashes, digest)
		}
	}
	if raw, exists := fields["dependencies"]; exists {
		dependencyFields, err := uniqueJSONObject(raw)
		if err != nil {
			return fmt.Errorf("field %q: %w", "dependencies", err)
		}
		if digestRaw, ok := dependencyFields["compiled_artifact_sha256"]; ok {
			if err := json.Unmarshal(digestRaw, &row.CompiledArtifactSHA256); err != nil || !validSHA256(row.CompiledArtifactSHA256) {
				return errors.New("researchctl: owner graph compiled-artifact digest is invalid")
			}
		}
	}
	return nil
}

func knowledgeGraphRecordFromOwnerRow(row ownerGraphRow) KnowledgeGraphRecord {
	sourceHashes := append([]string{}, row.SourceHashes...)
	if row.SourceStatementSHA != "" {
		sourceHashes = append(sourceHashes, row.SourceStatementSHA)
	}
	return KnowledgeGraphRecord{
		CaseID: row.CaseID, LeanStatementExact: row.LeanStatementExact,
		StatementSHA256: row.StatementSHA256, GraphRowSHA256: row.GraphRowSHA256,
		LeanStatus: row.LeanStatus, Axioms: append([]string{}, row.Axioms...),
		ReceiptSHA256: row.ReceiptSHA256, SourceHashes: sortedUniqueStrings(sourceHashes),
		CompiledArtifactSHA256: row.CompiledArtifactSHA256,
		M0Status:               row.M0Status, M4Status: row.M4Status, NoveltyStatus: row.NoveltyStatus,
	}
}

func uniqueJSONObject(data []byte) (map[string]json.RawMessage, error) {
	if err := rejectDuplicateJSONKeys(data); err != nil {
		return nil, err
	}
	decoder := json.NewDecoder(bytes.NewReader(data))
	token, err := decoder.Token()
	if err != nil {
		return nil, err
	}
	delim, ok := token.(json.Delim)
	if !ok || delim != '{' {
		return nil, errors.New("expected a JSON object")
	}
	fields := make(map[string]json.RawMessage)
	for decoder.More() {
		token, err := decoder.Token()
		if err != nil {
			return nil, err
		}
		key, ok := token.(string)
		if !ok {
			return nil, errors.New("object key is not a string")
		}
		if _, exists := fields[key]; exists {
			return nil, fmt.Errorf("duplicate JSON field %q", key)
		}
		var value json.RawMessage
		if err := decoder.Decode(&value); err != nil {
			return nil, err
		}
		fields[key] = value
	}
	if _, err := decoder.Token(); err != nil {
		return nil, err
	}
	if err := requireJSONEOF(decoder); err != nil {
		return nil, err
	}
	return fields, nil
}

func rejectDuplicateJSONKeys(data []byte) error {
	decoder := json.NewDecoder(bytes.NewReader(data))
	if err := walkJSONValue(decoder); err != nil {
		return err
	}
	return requireJSONEOF(decoder)
}

func walkJSONValue(decoder *json.Decoder) error {
	token, err := decoder.Token()
	if err != nil {
		return err
	}
	delim, ok := token.(json.Delim)
	if !ok {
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
			if _, exists := seen[key]; exists {
				return fmt.Errorf("duplicate JSON field %q", key)
			}
			seen[key] = struct{}{}
			if err := walkJSONValue(decoder); err != nil {
				return err
			}
		}
		closing, err := decoder.Token()
		if err != nil {
			return err
		}
		if closing != json.Delim('}') {
			return errors.New("JSON object has an invalid closing delimiter")
		}
	case '[':
		for decoder.More() {
			if err := walkJSONValue(decoder); err != nil {
				return err
			}
		}
		closing, err := decoder.Token()
		if err != nil {
			return err
		}
		if closing != json.Delim(']') {
			return errors.New("JSON array has an invalid closing delimiter")
		}
	default:
		return errors.New("unexpected JSON delimiter")
	}
	return nil
}

func readOwnerGraphFile(root, name string) ([]byte, error) {
	if filepath.Base(name) != name || name == "." || name == ".." {
		return nil, errors.New("researchctl: owner graph file name is not a direct child")
	}
	path := filepath.Join(root, name)
	info, err := os.Lstat(path)
	if err != nil {
		return nil, fmt.Errorf("researchctl: inspect owner graph file %s: %w", name, err)
	}
	if info.Mode()&os.ModeSymlink != 0 || !info.Mode().IsRegular() || info.Size() < 0 || info.Size() > ownerGraphMaxBytes {
		return nil, fmt.Errorf("researchctl: owner graph file %s is not a bounded regular file", name)
	}
	file, err := os.Open(path)
	if err != nil {
		return nil, fmt.Errorf("researchctl: open owner graph file %s: %w", name, err)
	}
	defer file.Close()
	data, err := io.ReadAll(io.LimitReader(file, ownerGraphMaxBytes+1))
	if err != nil {
		return nil, fmt.Errorf("researchctl: read owner graph file %s: %w", name, err)
	}
	if len(data) > ownerGraphMaxBytes {
		return nil, fmt.Errorf("researchctl: owner graph file %s exceeds its bound", name)
	}
	return data, nil
}
