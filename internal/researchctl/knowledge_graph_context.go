package researchctl

import (
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"sort"
	"strings"
)

const (
	KnowledgeGraphContextReceiptSchemaVersion = "mathcase-knowledge-graph-context-v1"
	maxKnowledgeGraphContextBytes             = 64 << 10
	maxKnowledgeGraphContextRecords           = 128
	maxKnowledgeGraphContextEdges             = 64
	maxKnowledgeGraphStatementBytes           = 16 << 10
)

type KnowledgeGraphRecord struct {
	CaseID                      string   `json:"case_id"`
	LeanStatementExact          string   `json:"lean_statement_exact"`
	StatementSHA256             string   `json:"statement_sha256"`
	GraphRowSHA256              string   `json:"graph_row_sha256"`
	RecordKind                  string   `json:"record_kind,omitempty"`
	EvidenceProfile             string   `json:"evidence_profile,omitempty"`
	Title                       string   `json:"title,omitempty"`
	Summary                     string   `json:"summary,omitempty"`
	StatementSourcePath         string   `json:"statement_source_path,omitempty"`
	ClaimLimit                  string   `json:"claim_limit,omitempty"`
	ProofUseDisposition         string   `json:"proof_use_disposition,omitempty"`
	ResultOverlayManifestSHA256 string   `json:"result_overlay_manifest_sha256,omitempty"`
	LeanStatus                  string   `json:"lean_status,omitempty"`
	Axioms                      []string `json:"axioms"`
	ReceiptSHA256               string   `json:"receipt_sha256,omitempty"`
	SourceHashes                []string `json:"source_hashes"`
	CompiledArtifactSHA256      string   `json:"compiled_artifact_sha256,omitempty"`
	M0Status                    string   `json:"m0_status,omitempty"`
	M4Status                    string   `json:"m4_status,omitempty"`
	NoveltyStatus               string   `json:"novelty_status,omitempty"`
}

type KnowledgeDependencyEdge struct {
	EdgeID                           string   `json:"edge_id"`
	EdgeKind                         string   `json:"edge_kind"`
	EdgeRecordSHA256                 string   `json:"edge_record_sha256"`
	SourceCaseID                     string   `json:"source_case_id"`
	TargetCaseID                     string   `json:"target_case_id"`
	SourceStatementSHA256            string   `json:"source_statement_sha256"`
	TargetStatementSHA256            string   `json:"target_statement_sha256"`
	SourceCompatibilityReceiptSHA256 string   `json:"source_compatibility_receipt_sha256"`
	SourceGraphReceiptSHA256         string   `json:"source_graph_receipt_sha256"`
	TargetLeanReceiptSHA256          string   `json:"target_lean_receipt_sha256"`
	SourceArtifactSHA256             string   `json:"source_artifact_sha256"`
	SourceM4Status                   string   `json:"source_m4_status"`
	TargetM0AtAttemptBinding         string   `json:"target_m0_at_attempt_binding"`
	TargetM0Current                  string   `json:"target_m0_current"`
	TargetM4Status                   string   `json:"target_m4_status"`
	TargetKernelPassed               bool     `json:"target_kernel_passed"`
	TargetObservedAxioms             []string `json:"target_observed_axioms"`
	ImportedModule                   string   `json:"imported_module"`
	ImportedDeclaration              string   `json:"imported_declaration"`
	Relation                         string   `json:"relation"`
	NoveltyStatus                    string   `json:"novelty_status"`
}

type KnowledgeGraphContextReceipt struct {
	SchemaVersion                       string                    `json:"schema_version"`
	GraphScope                          string                    `json:"graph_scope"`
	SearchReceiptSHA256                 string                    `json:"search_receipt_sha256"`
	GraphManifestSHA256                 string                    `json:"graph_manifest_sha256"`
	GraphIndexSHA256                    string                    `json:"graph_index_sha256"`
	NormalizerScriptSHA256              string                    `json:"normalizer_script_sha256,omitempty"`
	NormalizerBindingStatus             string                    `json:"normalizer_binding_status"`
	MatchedCaseIDs                      []string                  `json:"matched_case_ids"`
	Records                             []KnowledgeGraphRecord    `json:"records"`
	DependencyEdges                     []KnowledgeDependencyEdge `json:"dependency_edges"`
	DependencyOverlayManifestSHA256     string                    `json:"dependency_overlay_manifest_sha256,omitempty"`
	DependencyOverlayEdgeFileSHA256     string                    `json:"dependency_overlay_edge_file_sha256,omitempty"`
	LongFormResultOverlayManifestSHA256 string                    `json:"long_form_result_overlay_manifest_sha256,omitempty"`
	LongFormResultOverlayRecordsSHA256  string                    `json:"long_form_result_overlay_records_sha256,omitempty"`
}

func bindKnowledgeGraphContext(
	binding CaseBinding,
	result *KnowledgeSearchResult,
	records []KnowledgeGraphRecord,
	edges []KnowledgeDependencyEdge,
	overlayManifestSHA256, overlayEdgeFileSHA256 string,
	longFormOverlayManifestSHA256, longFormOverlayRecordsSHA256 string,
) error {
	if result == nil {
		return errors.New("researchctl: graph result is required to bind graph context")
	}
	records = append([]KnowledgeGraphRecord{}, records...)
	edges = append([]KnowledgeDependencyEdge{}, edges...)
	for i := range records {
		records[i].Axioms = sortedUniqueStrings(records[i].Axioms)
		records[i].SourceHashes = sortedUniqueStrings(records[i].SourceHashes)
	}
	for i := range edges {
		edges[i].TargetObservedAxioms = sortedUniqueStrings(edges[i].TargetObservedAxioms)
	}
	sort.Slice(records, func(i, j int) bool { return records[i].CaseID < records[j].CaseID })
	sort.Slice(edges, func(i, j int) bool { return edges[i].EdgeID < edges[j].EdgeID })

	receipt := KnowledgeGraphContextReceipt{
		SchemaVersion:                       KnowledgeGraphContextReceiptSchemaVersion,
		GraphScope:                          result.GraphScope,
		SearchReceiptSHA256:                 result.SearchReceiptSHA256,
		GraphManifestSHA256:                 result.GraphManifestSHA256,
		GraphIndexSHA256:                    result.GraphIndexSHA256,
		NormalizerScriptSHA256:              result.NormalizerScriptSHA256,
		NormalizerBindingStatus:             result.NormalizerBindingStatus,
		MatchedCaseIDs:                      append([]string{}, result.MatchedCaseIDs...),
		Records:                             records,
		DependencyEdges:                     edges,
		DependencyOverlayManifestSHA256:     overlayManifestSHA256,
		DependencyOverlayEdgeFileSHA256:     overlayEdgeFileSHA256,
		LongFormResultOverlayManifestSHA256: longFormOverlayManifestSHA256,
		LongFormResultOverlayRecordsSHA256:  longFormOverlayRecordsSHA256,
	}
	encoded, err := json.Marshal(receipt)
	if err != nil {
		return fmt.Errorf("researchctl: encode graph context receipt: %w", err)
	}
	if len(encoded) > maxKnowledgeGraphContextBytes {
		return errors.New("researchctl: graph context receipt exceeds its byte bound")
	}
	result.GraphContext = encoded
	result.GraphContextSHA256 = sha256Hex(encoded)
	return validateKnowledgeGraphContextReceipt(binding, result, &receipt)
}

func validateKnowledgeGraphContext(binding CaseBinding, result KnowledgeSearchResult) error {
	if len(result.GraphContext) == 0 && result.GraphContextSHA256 == "" {
		return nil
	}
	if len(result.GraphContext) == 0 || len(result.GraphContext) > maxKnowledgeGraphContextBytes ||
		!validSHA256(result.GraphContextSHA256) || sha256Hex(result.GraphContext) != result.GraphContextSHA256 {
		return errors.New("researchctl: graph context bytes do not match their bounded SHA-256 binding")
	}
	var receipt KnowledgeGraphContextReceipt
	if err := decodeKnowledgeGraphContextReceipt(result.GraphContext, &receipt); err != nil {
		return err
	}
	if receipt.SearchReceiptSHA256 != result.SearchReceiptSHA256 ||
		receipt.GraphScope != result.GraphScope ||
		receipt.NormalizerScriptSHA256 != result.NormalizerScriptSHA256 ||
		receipt.NormalizerBindingStatus != result.NormalizerBindingStatus ||
		receipt.GraphManifestSHA256 != result.GraphManifestSHA256 ||
		receipt.GraphIndexSHA256 != result.GraphIndexSHA256 ||
		receipt.LongFormResultOverlayManifestSHA256 != result.LongFormResultOverlayManifestSHA256 ||
		receipt.LongFormResultOverlayRecordsSHA256 != result.LongFormResultOverlayRecordsSHA256 ||
		!equalStringSlices(receipt.MatchedCaseIDs, result.MatchedCaseIDs) {
		return errors.New("researchctl: graph context does not bind the exact search result and graph")
	}
	if binding.LeanStatementSHA256 == "" {
		return errors.New("researchctl: graph context requires an exact Lean statement binding")
	}
	return validateKnowledgeGraphContextReceipt(binding, &result, &receipt)
}

func validateKnowledgeGraphContextReceipt(binding CaseBinding, result *KnowledgeSearchResult, receipt *KnowledgeGraphContextReceipt) error {
	if result == nil || receipt == nil ||
		receipt.SchemaVersion != KnowledgeGraphContextReceiptSchemaVersion ||
		receipt.GraphScope != GraphScopeOwnerLocal ||
		!validSHA256(receipt.SearchReceiptSHA256) ||
		!validSHA256(receipt.GraphManifestSHA256) ||
		!validSHA256(receipt.GraphIndexSHA256) ||
		receipt.NormalizerScriptSHA256 != result.NormalizerScriptSHA256 ||
		receipt.NormalizerBindingStatus != result.NormalizerBindingStatus ||
		(len(receipt.NormalizerScriptSHA256) != 0 && !validSHA256(receipt.NormalizerScriptSHA256)) ||
		(receipt.NormalizerBindingStatus != "SCRIPT_HASH_PINNED" &&
			receipt.NormalizerBindingStatus != "LEGACY_NORMALIZER_HASH_UNBOUND") ||
		(receipt.NormalizerBindingStatus == "SCRIPT_HASH_PINNED" && !validSHA256(receipt.NormalizerScriptSHA256)) ||
		(receipt.NormalizerBindingStatus == "LEGACY_NORMALIZER_HASH_UNBOUND" && receipt.NormalizerScriptSHA256 != "") ||
		len(receipt.MatchedCaseIDs) > maxKnowledgeSearchMatches ||
		len(receipt.Records) > maxKnowledgeGraphContextRecords ||
		len(receipt.DependencyEdges) > maxKnowledgeGraphContextEdges {
		return errors.New("researchctl: graph context receipt is outside its owner-local bounded schema")
	}
	if (receipt.DependencyOverlayManifestSHA256 == "") != (receipt.DependencyOverlayEdgeFileSHA256 == "") ||
		(receipt.DependencyOverlayManifestSHA256 != "" &&
			(!validSHA256(receipt.DependencyOverlayManifestSHA256) || !validSHA256(receipt.DependencyOverlayEdgeFileSHA256))) ||
		(len(receipt.DependencyEdges) > 0 && receipt.DependencyOverlayManifestSHA256 == "") {
		return errors.New("researchctl: dependency edges lack a complete overlay binding")
	}
	if (receipt.LongFormResultOverlayManifestSHA256 == "") != (receipt.LongFormResultOverlayRecordsSHA256 == "") ||
		(receipt.LongFormResultOverlayManifestSHA256 != "" &&
			(!validSHA256(receipt.LongFormResultOverlayManifestSHA256) || !validSHA256(receipt.LongFormResultOverlayRecordsSHA256))) {
		return errors.New("researchctl: long-form result references lack a complete overlay binding")
	}
	for i, id := range receipt.MatchedCaseIDs {
		if strings.TrimSpace(id) == "" || len(id) > 512 || (i > 0 && receipt.MatchedCaseIDs[i-1] >= id) {
			return errors.New("researchctl: graph context matched IDs must be bounded, unique, and sorted")
		}
	}
	recordByID := make(map[string]KnowledgeGraphRecord, len(receipt.Records))
	for i, record := range receipt.Records {
		if err := validateKnowledgeGraphRecord(record); err != nil {
			return err
		}
		if i > 0 && receipt.Records[i-1].CaseID >= record.CaseID {
			return errors.New("researchctl: graph context records must be sorted and unique")
		}
		recordByID[record.CaseID] = record
	}
	expectedRecords := make(map[string]struct{}, len(receipt.MatchedCaseIDs)+len(receipt.DependencyEdges))
	for _, id := range receipt.MatchedCaseIDs {
		record, ok := recordByID[id]
		if !ok || record.StatementSHA256 != binding.LeanStatementSHA256 {
			return fmt.Errorf("researchctl: graph context omits the exact matched record %q", id)
		}
		if record.RecordKind == "LONG_FORM_LEAN_RESULT_REFERENCE" &&
			record.ResultOverlayManifestSHA256 != receipt.LongFormResultOverlayManifestSHA256 {
			return fmt.Errorf("researchctl: long-form graph record %q is not bound to the result overlay", id)
		}
		expectedRecords[id] = struct{}{}
	}
	seenEdges := make(map[string]struct{}, len(receipt.DependencyEdges))
	for i, edge := range receipt.DependencyEdges {
		if err := validateKnowledgeDependencyEdge(edge); err != nil {
			return err
		}
		if i > 0 && receipt.DependencyEdges[i-1].EdgeID >= edge.EdgeID {
			return errors.New("researchctl: dependency edges must be sorted and unique")
		}
		if _, exists := seenEdges[edge.EdgeID]; exists {
			return errors.New("researchctl: graph context repeats a dependency edge")
		}
		seenEdges[edge.EdgeID] = struct{}{}
		source, sourceOK := recordByID[edge.SourceCaseID]
		target, targetOK := recordByID[edge.TargetCaseID]
		if !sourceOK || !targetOK || !containsSortedString(receipt.MatchedCaseIDs, edge.TargetCaseID) ||
			source.StatementSHA256 != edge.SourceStatementSHA256 ||
			target.StatementSHA256 != edge.TargetStatementSHA256 ||
			(source.ReceiptSHA256 != "" && source.ReceiptSHA256 != edge.SourceGraphReceiptSHA256) ||
			(target.ReceiptSHA256 != "" && target.ReceiptSHA256 != edge.TargetLeanReceiptSHA256) ||
			(source.CompiledArtifactSHA256 != "" && source.CompiledArtifactSHA256 != edge.SourceArtifactSHA256) ||
			(source.M4Status != "" && source.M4Status != edge.SourceM4Status) ||
			(target.M0Status != "" && target.M0Status != edge.TargetM0Current) ||
			(target.M4Status != "" && target.M4Status != edge.TargetM4Status) ||
			!equalStringSlices(target.Axioms, edge.TargetObservedAxioms) {
			return fmt.Errorf("researchctl: dependency edge %q does not match its exact owner graph records", edge.EdgeID)
		}
		expectedRecords[edge.SourceCaseID] = struct{}{}
	}
	if len(recordByID) != len(expectedRecords) {
		return errors.New("researchctl: graph context contains unreferenced theorem records")
	}
	for id := range recordByID {
		if _, ok := expectedRecords[id]; !ok {
			return fmt.Errorf("researchctl: graph context record %q is not bound to this result", id)
		}
	}
	return nil
}

func validateKnowledgeGraphRecord(record KnowledgeGraphRecord) error {
	if strings.TrimSpace(record.CaseID) == "" || len(record.CaseID) > 512 ||
		!validSHA256(record.StatementSHA256) || !validSHA256(record.GraphRowSHA256) ||
		(record.ReceiptSHA256 != "" && !validSHA256(record.ReceiptSHA256)) ||
		(record.CompiledArtifactSHA256 != "" && !validSHA256(record.CompiledArtifactSHA256)) {
		return errors.New("researchctl: graph record lacks an exact statement hash, row, receipt, or artifact binding")
	}
	if record.RecordKind == "" {
		if record.LeanStatementExact == "" || len(record.LeanStatementExact) > maxKnowledgeGraphStatementBytes ||
			sha256Hex([]byte(record.LeanStatementExact)) != record.StatementSHA256 || record.Title != "" || record.Summary != "" ||
			record.StatementSourcePath != "" || record.ClaimLimit != "" || record.ProofUseDisposition != "" ||
			record.ResultOverlayManifestSHA256 != "" || record.EvidenceProfile != "" {
			return errors.New("researchctl: exact graph record does not bind its bounded statement bytes")
		}
	} else if record.RecordKind != "LONG_FORM_LEAN_RESULT_REFERENCE" || record.EvidenceProfile != "COLLATZ_M20_COMPOSITION_V1" || record.LeanStatementExact != "" ||
		strings.TrimSpace(record.Title) == "" || len(record.Title) > 512 ||
		strings.TrimSpace(record.Summary) == "" || len(record.Summary) > 2048 ||
		!isCaseRootRelativePath(record.StatementSourcePath) || strings.TrimSpace(record.ClaimLimit) == "" ||
		len(record.ClaimLimit) > 2048 || record.ProofUseDisposition != relatedSuggestionProofUseDisposition ||
		!validSHA256(record.ResultOverlayManifestSHA256) || record.M0Status != string(ReviewYes) || record.M4Status != "NOT_PROMOTED" {
		return errors.New("researchctl: long-form graph record lacks its bounded reference-only evidence binding")
	}
	for _, status := range []string{record.LeanStatus, record.M0Status, record.M4Status, record.NoveltyStatus} {
		if len(status) > 128 || strings.TrimSpace(status) != status {
			return errors.New("researchctl: graph record has an invalid bounded status field")
		}
	}
	if len(record.Axioms) > 64 || !isSortedUniqueStrings(record.Axioms) ||
		len(record.SourceHashes) > 32 || !isSortedUniqueStrings(record.SourceHashes) {
		return errors.New("researchctl: graph record axioms and source hashes must be bounded, sorted, and unique")
	}
	for _, digest := range record.SourceHashes {
		if !validSHA256(digest) {
			return errors.New("researchctl: graph record contains an invalid source hash")
		}
	}
	for _, axiom := range record.Axioms {
		if strings.TrimSpace(axiom) == "" || len(axiom) > 256 {
			return errors.New("researchctl: graph record contains an invalid axiom name")
		}
	}
	return nil
}

func validateKnowledgeDependencyEdge(edge KnowledgeDependencyEdge) error {
	if strings.TrimSpace(edge.EdgeID) == "" || len(edge.EdgeID) > 512 ||
		edge.EdgeKind != "CHECKED_IMPORTED_LEMMA_USED_BY_CHECKED_CONSUMER" ||
		!validSHA256(edge.EdgeRecordSHA256) ||
		strings.TrimSpace(edge.SourceCaseID) == "" || len(edge.SourceCaseID) > 512 ||
		strings.TrimSpace(edge.TargetCaseID) == "" || len(edge.TargetCaseID) > 512 ||
		!validSHA256(edge.SourceStatementSHA256) || !validSHA256(edge.TargetStatementSHA256) ||
		!validSHA256(edge.SourceCompatibilityReceiptSHA256) || !validSHA256(edge.SourceGraphReceiptSHA256) ||
		!validSHA256(edge.TargetLeanReceiptSHA256) ||
		!validSHA256(edge.SourceArtifactSHA256) ||
		!edge.TargetKernelPassed ||
		strings.TrimSpace(edge.ImportedModule) == "" || len(edge.ImportedModule) > 256 ||
		strings.TrimSpace(edge.ImportedDeclaration) == "" || len(edge.ImportedDeclaration) > 512 ||
		strings.TrimSpace(edge.Relation) == "" || len(edge.Relation) > 2048 ||
		edge.NoveltyStatus != "NOT_CLAIMED" ||
		len(edge.TargetObservedAxioms) > 64 || !isSortedUniqueStrings(edge.TargetObservedAxioms) {
		return errors.New("researchctl: dependency edge is outside the checked imported-lemma schema")
	}
	for _, status := range []string{edge.SourceM4Status, edge.TargetM0AtAttemptBinding, edge.TargetM0Current, edge.TargetM4Status} {
		if strings.TrimSpace(status) == "" || len(status) > 128 || strings.TrimSpace(status) != status {
			return errors.New("researchctl: dependency edge has an invalid historical or current status")
		}
	}
	for _, axiom := range edge.TargetObservedAxioms {
		if strings.TrimSpace(axiom) == "" || len(axiom) > 256 {
			return errors.New("researchctl: dependency edge contains an invalid observed axiom name")
		}
	}
	return nil
}

func decodeKnowledgeGraphContextReceipt(data []byte, target *KnowledgeGraphContextReceipt) error {
	if _, err := uniqueJSONObject(data); err != nil {
		return fmt.Errorf("researchctl: graph context receipt is ambiguous: %w", err)
	}
	if err := decodeStrict(data, target); err != nil {
		return fmt.Errorf("researchctl: graph context receipt: %w", err)
	}
	canonical, err := json.Marshal(target)
	if err != nil || !bytes.Equal(data, canonical) {
		return errors.New("researchctl: graph context receipt is not canonical JSON")
	}
	return nil
}

func sortedUniqueStrings(input []string) []string {
	output := append([]string{}, input...)
	sort.Strings(output)
	if len(output) == 0 {
		return output
	}
	unique := output[:1]
	for _, value := range output[1:] {
		if value != unique[len(unique)-1] {
			unique = append(unique, value)
		}
	}
	return unique
}

func isSortedUniqueStrings(values []string) bool {
	for i, value := range values {
		if i > 0 && values[i-1] >= value {
			return false
		}
	}
	return true
}

func containsSortedString(values []string, target string) bool {
	index := sort.SearchStrings(values, target)
	return index < len(values) && values[index] == target
}
