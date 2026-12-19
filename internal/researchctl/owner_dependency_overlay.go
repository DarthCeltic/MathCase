package researchctl

import (
	"bufio"
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"sort"
	"strings"
	"time"
)

const (
	ownerDependencyOverlaySchema = "mathcase-owner-theorem-dependency-audit-manifest-v1"
	ownerDependencyOverlayStatus = "PASS_ONE_HASH_BOUND_IMPORTED_LEMMA_EDGE"
	ownerDependencyEdgeSchema    = "mathcase-owner-theorem-dependency-edge-v1"
	ownerDependencyAuditSchema   = "mathcase-owner-theorem-dependency-audit-v1"
	ownerDependencyMaxEdges      = 64
)

type ownerDependencyOverlayManifest struct {
	Schema                  string  `json:"schema"`
	Status                  string  `json:"status"`
	CreatedAtLocal          string  `json:"created_at_local"`
	BuilderScriptSHA256     string  `json:"builder_script_sha256"`
	BaseGraphManifestSHA256 string  `json:"base_graph_manifest_sha256"`
	BaseGraphIndexSHA256    string  `json:"base_graph_index_sha256"`
	EdgeCount               int     `json:"edge_count"`
	EdgeFileSHA256          string  `json:"edge_file_sha256"`
	SummarySHA256           string  `json:"summary_sha256"`
	M4Promotions            int     `json:"m4_promotions"`
	ExternalCalls           int     `json:"external_calls"`
	CostUSD                 float64 `json:"cost_usd"`
	PublicExport            bool    `json:"public_export"`
}

type ownerDependencyEdgeRecord struct {
	Schema                   string          `json:"schema"`
	ClaimBoundary            string          `json:"claim_boundary"`
	EdgeID                   string          `json:"edge_id"`
	EdgeKind                 string          `json:"edge_kind"`
	Evidence                 json.RawMessage `json:"evidence"`
	ImportedDeclaration      string          `json:"imported_declaration"`
	ImportedModule           string          `json:"imported_module"`
	NoveltyStatus            string          `json:"novelty_status"`
	Relation                 string          `json:"relation"`
	SourceArtifactSHA256     string          `json:"source_artifact_sha256"`
	SourceCaseID             string          `json:"source_case_id"`
	SourceLeanReceiptSHA256  string          `json:"source_lean_receipt_sha256"`
	SourceM4Status           string          `json:"source_m4_status"`
	SourceStatementExact     string          `json:"source_statement_exact"`
	SourceStatementSHA256    string          `json:"source_statement_sha256"`
	TargetCaseID             string          `json:"target_case_id"`
	TargetKernelPassed       bool            `json:"target_kernel_passed"`
	TargetLeanReceiptSHA256  string          `json:"target_lean_receipt_sha256"`
	TargetM0AtAttemptBinding string          `json:"target_m0_at_attempt_binding"`
	TargetM0Current          string          `json:"target_m0_current"`
	TargetM4Status           string          `json:"target_m4_status"`
	TargetObservedAxioms     []string        `json:"target_observed_axioms"`
	TargetStatementExact     string          `json:"target_statement_exact"`
	TargetStatementSHA256    string          `json:"target_statement_sha256"`
}

type ownerDependencyEvidenceFile struct {
	Path   string `json:"path"`
	SHA256 string `json:"sha256"`
}

type ownerDependencyEdgeEvidence struct {
	BaseGraphIndex             ownerDependencyEvidenceFile `json:"base_graph_index"`
	BaseGraphManifest          ownerDependencyEvidenceFile `json:"base_graph_manifest"`
	LocatorReconciliation      ownerDependencyEvidenceFile `json:"locator_reconciliation"`
	SourceCompatibilityReceipt ownerDependencyEvidenceFile `json:"source_compatibility_receipt"`
	SourceGraphReceipt         ownerDependencyEvidenceFile `json:"source_graph_receipt"`
	SourceGraphRowSHA256       string                      `json:"source_graph_row_sha256"`
	SourceImportPacket         ownerDependencyEvidenceFile `json:"source_import_packet"`
	TargetAttemptBinding       ownerDependencyEvidenceFile `json:"target_attempt_binding"`
	TargetGraphRowSHA256       string                      `json:"target_graph_row_sha256"`
	TargetImportPacket         ownerDependencyEvidenceFile `json:"target_import_packet"`
	TargetM0Packet             ownerDependencyEvidenceFile `json:"target_m0_packet"`
	TargetProofCandidate       ownerDependencyEvidenceFile `json:"target_proof_candidate"`
	TargetReceipt              ownerDependencyEvidenceFile `json:"target_receipt"`
}

// OpenOwnerJSONLGraphWithDependencyOverlay composes a separately pinned,
// owner-only dependency audit over an unchanged normalized exact-statement
// graph. It never promotes a review or proof gate.
func OpenOwnerJSONLGraphWithDependencyOverlay(
	graphRoot, expectedGraphManifestSHA256 string,
	overlayRoot, expectedOverlayManifestSHA256 string,
) (*OwnerJSONLGraph, error) {
	return openOwnerJSONLGraphWithDependencyOverlay(graphRoot, expectedGraphManifestSHA256, overlayRoot, expectedOverlayManifestSHA256, false)
}

// OpenOwnerJSONLGraphWithDependencyOverlayAllowLegacyNormalizerUnbound opens
// a separately pinned historical snapshot whose manifest predates normalizer
// script binding. The resulting search receipt states this provenance gap.
func OpenOwnerJSONLGraphWithDependencyOverlayAllowLegacyNormalizerUnbound(
	graphRoot, expectedGraphManifestSHA256 string,
	overlayRoot, expectedOverlayManifestSHA256 string,
) (*OwnerJSONLGraph, error) {
	return openOwnerJSONLGraphWithDependencyOverlay(graphRoot, expectedGraphManifestSHA256, overlayRoot, expectedOverlayManifestSHA256, true)
}

func openOwnerJSONLGraphWithDependencyOverlay(
	graphRoot, expectedGraphManifestSHA256 string,
	overlayRoot, expectedOverlayManifestSHA256 string,
	allowLegacyNormalizerUnbound bool,
) (*OwnerJSONLGraph, error) {
	graph, err := openOwnerJSONLGraph(graphRoot, expectedGraphManifestSHA256, allowLegacyNormalizerUnbound)
	if err != nil {
		return nil, err
	}
	if strings.TrimSpace(overlayRoot) == "" {
		return nil, errors.New("researchctl: owner dependency overlay directory is required")
	}
	if !validSHA256(expectedOverlayManifestSHA256) {
		return nil, errors.New("researchctl: independently pinned dependency-overlay manifest SHA-256 is required")
	}
	rootInfo, err := os.Lstat(overlayRoot)
	if err != nil {
		return nil, fmt.Errorf("researchctl: inspect owner dependency overlay directory: %w", err)
	}
	if rootInfo.Mode()&os.ModeSymlink != 0 || !rootInfo.IsDir() {
		return nil, errors.New("researchctl: dependency-overlay root must be a regular directory")
	}
	manifestBytes, err := readOwnerGraphFile(overlayRoot, "manifest.json")
	if err != nil {
		return nil, err
	}
	manifestSHA256 := sha256Hex(manifestBytes)
	if manifestSHA256 != expectedOverlayManifestSHA256 {
		return nil, errors.New("researchctl: dependency-overlay manifest does not match its independent SHA-256 pin")
	}
	if _, err := uniqueJSONObject(manifestBytes); err != nil {
		return nil, fmt.Errorf("researchctl: dependency-overlay manifest is ambiguous: %w", err)
	}
	var manifest ownerDependencyOverlayManifest
	if err := decodeStrict(manifestBytes, &manifest); err != nil {
		return nil, fmt.Errorf("researchctl: decode dependency-overlay manifest: %w", err)
	}
	if err := validateOwnerDependencyOverlayManifest(manifest, graph); err != nil {
		return nil, err
	}
	edgeBytes, err := readOwnerGraphFile(overlayRoot, "dependency-edges.jsonl")
	if err != nil {
		return nil, err
	}
	if sha256Hex(edgeBytes) != manifest.EdgeFileSHA256 {
		return nil, errors.New("researchctl: dependency-overlay edges do not match their manifest hash")
	}
	summaryBytes, err := readOwnerGraphFile(overlayRoot, "summary.json")
	if err != nil {
		return nil, err
	}
	if sha256Hex(summaryBytes) != manifest.SummarySHA256 {
		return nil, errors.New("researchctl: dependency-overlay summary does not match its manifest hash")
	}
	if err := validateOwnerDependencySummary(summaryBytes, manifest, graph); err != nil {
		return nil, err
	}
	edgesByTarget, count, err := parseOwnerDependencyEdges(edgeBytes, graph)
	if err != nil {
		return nil, err
	}
	if count != manifest.EdgeCount {
		return nil, fmt.Errorf("researchctl: dependency-overlay rows=%d; manifest declares %d", count, manifest.EdgeCount)
	}
	graph.dependenciesByTarget = edgesByTarget
	graph.dependencyOverlayManifestSHA256 = manifestSHA256
	graph.dependencyOverlayEdgeFileSHA256 = manifest.EdgeFileSHA256
	return graph, nil
}

func validateOwnerDependencyOverlayManifest(manifest ownerDependencyOverlayManifest, graph *OwnerJSONLGraph) error {
	if graph == nil ||
		manifest.Schema != ownerDependencyOverlaySchema ||
		manifest.Status != ownerDependencyOverlayStatus ||
		strings.TrimSpace(manifest.CreatedAtLocal) == "" ||
		!validSHA256(manifest.BuilderScriptSHA256) ||
		manifest.BaseGraphManifestSHA256 != graph.manifestSHA256 ||
		manifest.BaseGraphIndexSHA256 != graph.indexSHA256 ||
		manifest.EdgeCount <= 0 || manifest.EdgeCount > ownerDependencyMaxEdges ||
		!validSHA256(manifest.EdgeFileSHA256) || !validSHA256(manifest.SummarySHA256) ||
		manifest.M4Promotions != 0 || manifest.ExternalCalls != 0 ||
		manifest.CostUSD != 0 || manifest.PublicExport {
		return errors.New("researchctl: dependency overlay is not bound to this unchanged owner graph and local-only contract")
	}
	if _, err := time.Parse(time.RFC3339, manifest.CreatedAtLocal); err != nil {
		return errors.New("researchctl: dependency overlay has an invalid creation timestamp")
	}
	return nil
}

func validateOwnerDependencySummary(data []byte, manifest ownerDependencyOverlayManifest, graph *OwnerJSONLGraph) error {
	fields, err := uniqueJSONObject(data)
	if err != nil {
		return fmt.Errorf("researchctl: dependency-overlay summary is ambiguous: %w", err)
	}
	var schema, status, baseManifestSHA256, baseIndexSHA256, edgeFileSHA256 string
	var baseUnchanged, publicExport bool
	var edgeCount, m4Promotions, externalCalls int
	var costUSD float64
	for name, target := range map[string]any{
		"schema": &schema, "status": &status,
		"base_graph_manifest_sha256":   &baseManifestSHA256,
		"base_graph_index_sha256":      &baseIndexSHA256,
		"edge_file_sha256":             &edgeFileSHA256,
		"base_graph_unchanged":         &baseUnchanged,
		"validated_overlay_edge_count": &edgeCount,
		"m4_promotions":                &m4Promotions, "external_calls": &externalCalls,
		"cost_usd": &costUSD, "public_export": &publicExport,
	} {
		raw, ok := fields[name]
		if !ok {
			return fmt.Errorf("researchctl: dependency-overlay summary omits %q", name)
		}
		if err := json.Unmarshal(raw, target); err != nil {
			return fmt.Errorf("researchctl: dependency-overlay summary field %q: %w", name, err)
		}
	}
	if schema != ownerDependencyAuditSchema || status != ownerDependencyOverlayStatus ||
		baseManifestSHA256 != graph.manifestSHA256 || baseIndexSHA256 != graph.indexSHA256 ||
		edgeFileSHA256 != manifest.EdgeFileSHA256 || !baseUnchanged ||
		edgeCount != manifest.EdgeCount || m4Promotions != 0 || externalCalls != 0 ||
		costUSD != 0 || publicExport {
		return errors.New("researchctl: dependency-overlay summary does not match its pinned zero-cost audit")
	}
	return nil
}

func parseOwnerDependencyEdges(data []byte, graph *OwnerJSONLGraph) (map[string][]KnowledgeDependencyEdge, int, error) {
	scanner := bufio.NewScanner(bytes.NewReader(data))
	scanner.Buffer(make([]byte, 64*1024), ownerGraphMaxRowBytes)
	byTarget := make(map[string][]KnowledgeDependencyEdge)
	seen := make(map[string]struct{})
	count := 0
	for scanner.Scan() {
		line := scanner.Bytes()
		if len(bytes.TrimSpace(line)) == 0 {
			return nil, 0, errors.New("researchctl: dependency overlay contains a blank row")
		}
		fields, err := uniqueJSONObject(line)
		if err != nil {
			return nil, 0, fmt.Errorf("researchctl: dependency edge row %d: %w", count+1, err)
		}
		var raw ownerDependencyEdgeRecord
		if err := decodeStrict(line, &raw); err != nil {
			return nil, 0, fmt.Errorf("researchctl: decode dependency edge row %d: %w", count+1, err)
		}
		if _, ok := fields["evidence"]; !ok || len(raw.Evidence) == 0 {
			return nil, 0, fmt.Errorf("researchctl: dependency edge row %d omits its evidence bindings", count+1)
		}
		edge, err := validateOwnerDependencyEdge(raw, sha256Hex(append(append([]byte{}, line...), '\n')), graph)
		if err != nil {
			return nil, 0, fmt.Errorf("researchctl: dependency edge row %d: %w", count+1, err)
		}
		if _, exists := seen[edge.EdgeID]; exists {
			return nil, 0, fmt.Errorf("researchctl: dependency overlay repeats edge ID %q", edge.EdgeID)
		}
		seen[edge.EdgeID] = struct{}{}
		byTarget[edge.TargetCaseID] = append(byTarget[edge.TargetCaseID], edge)
		count++
		if count > ownerDependencyMaxEdges {
			return nil, 0, errors.New("researchctl: dependency overlay exceeds its edge-count bound")
		}
	}
	if err := scanner.Err(); err != nil {
		return nil, 0, fmt.Errorf("researchctl: scan dependency overlay: %w", err)
	}
	for target := range byTarget {
		sort.Slice(byTarget[target], func(i, j int) bool {
			return byTarget[target][i].EdgeID < byTarget[target][j].EdgeID
		})
	}
	return byTarget, count, nil
}

func validateOwnerDependencyEdge(raw ownerDependencyEdgeRecord, rowSHA256 string, graph *OwnerJSONLGraph) (KnowledgeDependencyEdge, error) {
	source, sourceOK := graph.byCaseID[raw.SourceCaseID]
	target, targetOK := graph.byCaseID[raw.TargetCaseID]
	if len(raw.Evidence) == 0 || rejectDuplicateJSONKeys(raw.Evidence) != nil {
		return KnowledgeDependencyEdge{}, errors.New("dependency edge evidence is missing or ambiguous")
	}
	var evidence ownerDependencyEdgeEvidence
	if err := decodeStrict(raw.Evidence, &evidence); err != nil {
		return KnowledgeDependencyEdge{}, fmt.Errorf("decode dependency edge evidence: %w", err)
	}
	for label, file := range map[string]ownerDependencyEvidenceFile{
		"base graph index":             evidence.BaseGraphIndex,
		"base graph manifest":          evidence.BaseGraphManifest,
		"locator reconciliation":       evidence.LocatorReconciliation,
		"source compatibility receipt": evidence.SourceCompatibilityReceipt,
		"source graph receipt":         evidence.SourceGraphReceipt,
		"source import packet":         evidence.SourceImportPacket,
		"target attempt binding":       evidence.TargetAttemptBinding,
		"target import packet":         evidence.TargetImportPacket,
		"target M0 packet":             evidence.TargetM0Packet,
		"target proof candidate":       evidence.TargetProofCandidate,
		"target receipt":               evidence.TargetReceipt,
	} {
		if strings.TrimSpace(file.Path) == "" || len(file.Path) > 4096 || !validSHA256(file.SHA256) {
			return KnowledgeDependencyEdge{}, fmt.Errorf("dependency edge evidence has an invalid %s binding", label)
		}
	}
	checks := []struct {
		name  string
		valid bool
	}{
		{"edge schema and claim metadata", raw.Schema == ownerDependencyEdgeSchema && strings.TrimSpace(raw.ClaimBoundary) != "" && len(raw.ClaimBoundary) <= 1024 && raw.EdgeID != "" && raw.EdgeKind == "CHECKED_IMPORTED_LEMMA_USED_BY_CHECKED_CONSUMER"},
		{"source and target records", sourceOK && targetOK},
		{"source exact statement", sourceOK && raw.SourceStatementExact == source.LeanStatementExact && raw.SourceStatementSHA256 == source.StatementSHA256},
		{"target exact statement", targetOK && raw.TargetStatementExact == target.LeanStatementExact && raw.TargetStatementSHA256 == target.StatementSHA256},
		{"base graph manifest", evidence.BaseGraphManifest.SHA256 == graph.manifestSHA256},
		{"base graph index", evidence.BaseGraphIndex.SHA256 == graph.indexSHA256},
		{"source graph row", sourceOK && evidence.SourceGraphRowSHA256 == source.GraphRowSHA256},
		{"target graph row", targetOK && evidence.TargetGraphRowSHA256 == target.GraphRowSHA256},
		{"source graph receipt", sourceOK && evidence.SourceGraphReceipt.SHA256 == source.ReceiptSHA256},
		{"source compatibility receipt", evidence.SourceCompatibilityReceipt.SHA256 == raw.SourceLeanReceiptSHA256},
		{"target receipt evidence", evidence.TargetReceipt.SHA256 == raw.TargetLeanReceiptSHA256},
		{"target graph receipt", targetOK && raw.TargetLeanReceiptSHA256 == target.ReceiptSHA256},
		{"source compiled artifact", sourceOK && raw.SourceArtifactSHA256 == source.CompiledArtifactSHA256},
		{"source M4 status", sourceOK && raw.SourceM4Status == source.M4Status},
		{"target current M0 status", targetOK && raw.TargetM0Current == target.M0Status},
		{"target M4 status", targetOK && raw.TargetM4Status == target.M4Status},
		{"target axiom report", targetOK && isSortedUniqueStrings(raw.TargetObservedAxioms) && equalStringSlices(raw.TargetObservedAxioms, sortedUniqueStrings(target.Axioms))},
		{"target kernel result", raw.TargetKernelPassed},
		{"novelty boundary", raw.NoveltyStatus == "NOT_CLAIMED"},
	}
	for _, check := range checks {
		if !check.valid {
			return KnowledgeDependencyEdge{}, fmt.Errorf("edge does not match exact source/target records or checked-reuse invariants: %s", check.name)
		}
	}
	edge := KnowledgeDependencyEdge{
		EdgeID: raw.EdgeID, EdgeKind: raw.EdgeKind, EdgeRecordSHA256: rowSHA256,
		SourceCaseID: raw.SourceCaseID, TargetCaseID: raw.TargetCaseID,
		SourceStatementSHA256: raw.SourceStatementSHA256, TargetStatementSHA256: raw.TargetStatementSHA256,
		SourceCompatibilityReceiptSHA256: raw.SourceLeanReceiptSHA256,
		SourceGraphReceiptSHA256:         evidence.SourceGraphReceipt.SHA256,
		TargetLeanReceiptSHA256:          raw.TargetLeanReceiptSHA256,
		SourceArtifactSHA256:             raw.SourceArtifactSHA256, SourceM4Status: raw.SourceM4Status,
		TargetM0AtAttemptBinding: raw.TargetM0AtAttemptBinding, TargetM0Current: raw.TargetM0Current,
		TargetM4Status: raw.TargetM4Status, TargetKernelPassed: raw.TargetKernelPassed,
		TargetObservedAxioms: sortedUniqueStrings(raw.TargetObservedAxioms),
		ImportedModule:       raw.ImportedModule, ImportedDeclaration: raw.ImportedDeclaration,
		Relation: raw.Relation, NoveltyStatus: raw.NoveltyStatus,
	}
	if err := validateKnowledgeDependencyEdge(edge); err != nil {
		return KnowledgeDependencyEdge{}, err
	}
	return edge, nil
}
