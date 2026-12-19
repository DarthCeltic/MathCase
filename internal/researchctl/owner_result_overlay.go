package researchctl

import (
	"bufio"
	"bytes"
	"encoding/csv"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"sort"
	"strings"
	"time"
)

const (
	ownerResultOverlaySchema          = "mathcase-owner-long-form-result-overlay-v1"
	ownerResultOverlayStatus          = "OWNER_LOCAL_LONG_FORM_RESULT_REFERENCES"
	ownerResultOverlayMaxRecords      = 256
	ownerResultOverlayMaxFiles        = 32
	ownerResultOverlayMaxSourceBytes  = 16 << 20
	ownerResultOverlayMaxReceiptBytes = 16 << 20
)

type ownerResultOverlayManifest struct {
	Schema                  string  `json:"schema"`
	Status                  string  `json:"status"`
	CreatedAtLocal          string  `json:"created_at_local"`
	BuilderSHA256           string  `json:"builder_sha256"`
	BaseGraphManifestSHA256 string  `json:"base_graph_manifest_sha256"`
	BaseGraphIndexSHA256    string  `json:"base_graph_index_sha256"`
	RecordCount             int     `json:"record_count"`
	RecordsPath             string  `json:"records_path"`
	RecordsSHA256           string  `json:"records_sha256"`
	M4Promotions            int     `json:"m4_promotions"`
	ExternalCalls           int     `json:"external_calls"`
	CostUSD                 float64 `json:"cost_usd"`
	PublicExport            bool    `json:"public_export"`
}

type ownerResultEvidenceFile struct {
	Path   string `json:"path"`
	SHA256 string `json:"sha256"`
}

type ownerLongFormResultCard struct {
	CaseID                  string                    `json:"case_id"`
	RecordKind              string                    `json:"record_kind"`
	EvidenceProfile         string                    `json:"evidence_profile"`
	Title                   string                    `json:"title"`
	Summary                 string                    `json:"summary"`
	Topics                  []string                  `json:"topics"`
	LeanTheoremName         string                    `json:"lean_theorem_name"`
	LeanStatementSHA256     string                    `json:"lean_statement_sha256"`
	StatementSourcePath     string                    `json:"statement_source_path"`
	StatementSourceSHA256   string                    `json:"statement_source_sha256"`
	M0TargetSourcePath      string                    `json:"m0_target_source_path"`
	LeanStatus              string                    `json:"lean_status"`
	Axioms                  []string                  `json:"axioms"`
	ReceiptPath             string                    `json:"receipt_path"`
	ReceiptSHA256           string                    `json:"receipt_sha256"`
	RunManifestPath         string                    `json:"run_manifest_path"`
	RunManifestSHA256       string                    `json:"run_manifest_sha256"`
	RunManifestChecksumPath string                    `json:"run_manifest_checksum_path"`
	CompiledArtifactSHA256  string                    `json:"compiled_artifact_sha256"`
	CompiledArtifactPath    string                    `json:"compiled_artifact_path"`
	SourceHashes            []string                  `json:"source_hashes"`
	M0Status                string                    `json:"m0_status"`
	M0PacketPath            string                    `json:"m0_packet_path"`
	M0PacketSHA256          string                    `json:"m0_packet_sha256"`
	M0RecordPath            string                    `json:"m0_record_path"`
	M0RecordSHA256          string                    `json:"m0_record_sha256"`
	PackageManifestPath     string                    `json:"package_manifest_path"`
	PackageManifestSHA256   string                    `json:"package_manifest_sha256"`
	FailedAttemptsPath      string                    `json:"failed_attempts_manifest_path"`
	FailedAttemptsSHA256    string                    `json:"failed_attempts_manifest_sha256"`
	HistoricalStopPath      string                    `json:"historical_stop_path"`
	HistoricalStopSHA256    string                    `json:"historical_stop_sha256"`
	HistoricalReceiptPath   string                    `json:"historical_batch_receipt_path"`
	HistoricalReceiptSHA256 string                    `json:"historical_batch_receipt_sha256"`
	M4Status                string                    `json:"m4_status"`
	NoveltyStatus           string                    `json:"novelty_status"`
	ClaimLimit              string                    `json:"claim_limit"`
	SummaryPath             string                    `json:"summary_path"`
	SummarySHA256           string                    `json:"summary_sha256"`
	AuditPath               string                    `json:"audit_path"`
	AuditSHA256             string                    `json:"audit_sha256"`
	EvidenceFiles           []ownerResultEvidenceFile `json:"evidence_files"`
}

type ownerLongFormResultCardLoaded struct {
	card          ownerLongFormResultCard
	rowSHA256     string
	statementText string
	tokens        []string
}

// OpenOwnerJSONLGraphWithLongFormResultOverlay opens an owner-only exact graph
// plus a separately pinned index of long theorem results. Long-form records
// are available to lexical suggestions only; they do not become exact proof
// matches or authorize proof use.
func OpenOwnerJSONLGraphWithLongFormResultOverlay(
	graphRoot, expectedGraphManifestSHA256, caseRoot, overlayRoot, expectedOverlayManifestSHA256 string,
) (*OwnerJSONLGraph, error) {
	return openOwnerJSONLGraphWithLongFormResultOverlay(graphRoot, expectedGraphManifestSHA256, caseRoot, overlayRoot, expectedOverlayManifestSHA256, false)
}

// OpenOwnerJSONLGraphAllowLegacyNormalizerUnboundWithLongFormResultOverlay
// explicitly preserves the legacy-normalizer status when opening an older
// owner graph with separately pinned long-form references.
func OpenOwnerJSONLGraphAllowLegacyNormalizerUnboundWithLongFormResultOverlay(
	graphRoot, expectedGraphManifestSHA256, caseRoot, overlayRoot, expectedOverlayManifestSHA256 string,
) (*OwnerJSONLGraph, error) {
	return openOwnerJSONLGraphWithLongFormResultOverlay(graphRoot, expectedGraphManifestSHA256, caseRoot, overlayRoot, expectedOverlayManifestSHA256, true)
}

func openOwnerJSONLGraphWithLongFormResultOverlay(
	graphRoot, expectedGraphManifestSHA256, caseRoot, overlayRoot, expectedOverlayManifestSHA256 string,
	allowLegacyNormalizerUnbound bool,
) (*OwnerJSONLGraph, error) {
	var graph *OwnerJSONLGraph
	var err error
	if allowLegacyNormalizerUnbound {
		graph, err = OpenOwnerJSONLGraphAllowLegacyNormalizerUnbound(graphRoot, expectedGraphManifestSHA256)
	} else {
		graph, err = OpenOwnerJSONLGraph(graphRoot, expectedGraphManifestSHA256)
	}
	if err != nil {
		return nil, err
	}
	if err := graph.AttachLongFormResultOverlay(caseRoot, overlayRoot, expectedOverlayManifestSHA256); err != nil {
		return nil, err
	}
	return graph, nil
}

// AttachLongFormResultOverlay validates the complete overlay before mutating
// the graph. It leaves the base graph and any dependency overlay untouched.
func (g *OwnerJSONLGraph) AttachLongFormResultOverlay(caseRoot, overlayRoot, expectedOverlayManifestSHA256 string) error {
	if g == nil {
		return errors.New("researchctl: owner graph is required for long-form result overlay")
	}
	if len(g.longFormResultCards) != 0 || g.longFormResultOverlayManifestSHA256 != "" {
		return errors.New("researchctl: a long-form result overlay is already attached")
	}
	if strings.TrimSpace(caseRoot) == "" || strings.TrimSpace(overlayRoot) == "" {
		return errors.New("researchctl: case root and long-form result overlay directory are required")
	}
	if !validSHA256(expectedOverlayManifestSHA256) {
		return errors.New("researchctl: independently pinned long-form result overlay manifest SHA-256 is required")
	}
	caseInfo, err := os.Lstat(caseRoot)
	if err != nil {
		return fmt.Errorf("researchctl: inspect MathCase root: %w", err)
	}
	if caseInfo.Mode()&os.ModeSymlink != 0 || !caseInfo.IsDir() {
		return errors.New("researchctl: MathCase root must be a regular directory")
	}
	caseRoot, err = filepath.Abs(caseRoot)
	if err != nil {
		return fmt.Errorf("researchctl: resolve MathCase root: %w", err)
	}
	overlayInfo, err := os.Lstat(overlayRoot)
	if err != nil {
		return fmt.Errorf("researchctl: inspect long-form result overlay directory: %w", err)
	}
	if overlayInfo.Mode()&os.ModeSymlink != 0 || !overlayInfo.IsDir() {
		return errors.New("researchctl: long-form result overlay root must be a regular directory")
	}
	manifestBytes, err := readOwnerGraphFile(overlayRoot, "manifest.json")
	if err != nil {
		return err
	}
	manifestSHA256 := sha256Hex(manifestBytes)
	if manifestSHA256 != expectedOverlayManifestSHA256 {
		return errors.New("researchctl: long-form result overlay manifest does not match its independent pin")
	}
	if _, err := uniqueJSONObject(manifestBytes); err != nil {
		return fmt.Errorf("researchctl: long-form result overlay manifest is ambiguous: %w", err)
	}
	var manifest ownerResultOverlayManifest
	if err := decodeStrict(manifestBytes, &manifest); err != nil {
		return fmt.Errorf("researchctl: decode long-form result overlay manifest: %w", err)
	}
	if err := validateOwnerResultOverlayManifest(manifest, g); err != nil {
		return err
	}
	checksumBytes, err := readOwnerGraphFile(overlayRoot, "manifest.sha256")
	if err != nil {
		return err
	}
	checksumFields := strings.Fields(string(checksumBytes))
	if len(checksumFields) != 2 || checksumFields[0] != manifestSHA256 || checksumFields[1] != "manifest.json" {
		return errors.New("researchctl: long-form result overlay checksum does not match manifest.json")
	}
	recordsBytes, err := readOwnerGraphFile(overlayRoot, manifest.RecordsPath)
	if err != nil {
		return err
	}
	if sha256Hex(recordsBytes) != manifest.RecordsSHA256 {
		return errors.New("researchctl: long-form result records do not match their manifest hash")
	}
	cards, err := parseOwnerLongFormResultCards(recordsBytes, caseRoot)
	if err != nil {
		return err
	}
	if len(cards) != manifest.RecordCount {
		return fmt.Errorf("researchctl: long-form result rows=%d; manifest declares %d", len(cards), manifest.RecordCount)
	}
	for _, card := range cards {
		if _, exists := g.byCaseID[card.card.CaseID]; exists {
			return fmt.Errorf("researchctl: long-form result ID %q collides with a base graph record", card.card.CaseID)
		}
	}
	g.longFormResultCards = cards
	g.longFormResultOverlayManifestSHA256 = manifestSHA256
	g.longFormResultOverlayRecordsSHA256 = manifest.RecordsSHA256
	return nil
}

func validateOwnerResultOverlayManifest(manifest ownerResultOverlayManifest, graph *OwnerJSONLGraph) error {
	if graph == nil || manifest.Schema != ownerResultOverlaySchema || manifest.Status != ownerResultOverlayStatus ||
		strings.TrimSpace(manifest.CreatedAtLocal) == "" || !validSHA256(manifest.BuilderSHA256) ||
		manifest.BaseGraphManifestSHA256 != graph.manifestSHA256 || manifest.BaseGraphIndexSHA256 != graph.indexSHA256 ||
		manifest.RecordCount < 1 || manifest.RecordCount > ownerResultOverlayMaxRecords ||
		manifest.RecordsPath != "result-records.jsonl" || !validSHA256(manifest.RecordsSHA256) ||
		manifest.M4Promotions != 0 || manifest.ExternalCalls != 0 || manifest.CostUSD != 0 || manifest.PublicExport {
		return errors.New("researchctl: long-form result overlay is not bound to this unchanged owner graph and zero-cost local-only contract")
	}
	if _, err := time.Parse(time.RFC3339, manifest.CreatedAtLocal); err != nil {
		return errors.New("researchctl: long-form result overlay has an invalid creation timestamp")
	}
	return nil
}

func parseOwnerLongFormResultCards(data []byte, caseRoot string) ([]ownerLongFormResultCardLoaded, error) {
	scanner := bufio.NewScanner(bytes.NewReader(data))
	scanner.Buffer(make([]byte, 64*1024), ownerGraphMaxRowBytes)
	cards := make([]ownerLongFormResultCardLoaded, 0, 1)
	seen := make(map[string]struct{})
	for scanner.Scan() {
		line := append([]byte(nil), scanner.Bytes()...)
		if len(bytes.TrimSpace(line)) == 0 {
			return nil, errors.New("researchctl: long-form result overlay contains a blank row")
		}
		if _, err := uniqueJSONObject(line); err != nil {
			return nil, fmt.Errorf("researchctl: long-form result row %d: %w", len(cards)+1, err)
		}
		var card ownerLongFormResultCard
		if err := decodeStrict(line, &card); err != nil {
			return nil, fmt.Errorf("researchctl: decode long-form result row %d: %w", len(cards)+1, err)
		}
		canonical, err := json.Marshal(card)
		if err != nil || !bytes.Equal(line, canonical) {
			return nil, fmt.Errorf("researchctl: long-form result row %d is not canonical JSON", len(cards)+1)
		}
		if _, exists := seen[card.CaseID]; exists {
			return nil, fmt.Errorf("researchctl: long-form result overlay repeats case ID %q", card.CaseID)
		}
		seen[card.CaseID] = struct{}{}
		if err := validateOwnerLongFormResultCard(card); err != nil {
			return nil, fmt.Errorf("researchctl: long-form result row %q: %w", card.CaseID, err)
		}
		fileBytes := make(map[string][]byte, len(card.EvidenceFiles))
		for _, evidence := range card.EvidenceFiles {
			contents, err := readCaseRootFile(caseRoot, evidence.Path, ownerResultOverlayMaxReceiptBytes)
			if err != nil {
				return nil, fmt.Errorf("researchctl: read long-form result evidence %q: %w", evidence.Path, err)
			}
			if sha256Hex(contents) != evidence.SHA256 {
				return nil, fmt.Errorf("researchctl: long-form result evidence %q changed from its pinned hash", evidence.Path)
			}
			fileBytes[evidence.Path] = contents
		}
		statementBytes, ok := fileBytes[card.StatementSourcePath]
		if !ok || sha256Hex(statementBytes) != card.StatementSourceSHA256 {
			return nil, errors.New("researchctl: long-form result statement source lacks a matching evidence binding")
		}
		statementType, err := extractLeanTheoremType(statementBytes, card.LeanTheoremName)
		if err != nil {
			return nil, fmt.Errorf("researchctl: extract long-form result statement: %w", err)
		}
		if sha256Hex(statementType) != card.LeanStatementSHA256 {
			return nil, errors.New("researchctl: long-form result theorem type does not match its exact statement digest")
		}
		if err := validateOwnerLongFormM20Evidence(card, fileBytes); err != nil {
			return nil, fmt.Errorf("researchctl: validate long-form result evidence: %w", err)
		}
		loadedRowHash := sha256Hex(canonical)
		searchText := string(statementType) + " " + card.Title + " " + card.Summary + " " + strings.Join(card.Topics, " ")
		cards = append(cards, ownerLongFormResultCardLoaded{
			card: card, rowSHA256: loadedRowHash, statementText: string(statementType),
			tokens: leanIdentifierTokens(searchText),
		})
		if len(cards) > ownerResultOverlayMaxRecords {
			return nil, errors.New("researchctl: long-form result overlay exceeds its record-count bound")
		}
	}
	if err := scanner.Err(); err != nil {
		return nil, fmt.Errorf("researchctl: scan long-form result records: %w", err)
	}
	sort.Slice(cards, func(i, j int) bool { return cards[i].card.CaseID < cards[j].card.CaseID })
	return cards, nil
}

func validateOwnerLongFormResultCard(card ownerLongFormResultCard) error {
	if strings.TrimSpace(card.CaseID) == "" || len(card.CaseID) > 512 ||
		card.RecordKind != "LONG_FORM_LEAN_RESULT_REFERENCE" ||
		card.EvidenceProfile != "COLLATZ_M20_COMPOSITION_V1" ||
		strings.TrimSpace(card.Title) == "" || len(card.Title) > 512 ||
		strings.TrimSpace(card.Summary) == "" || len(card.Summary) > 2048 ||
		len(card.Topics) == 0 || len(card.Topics) > 32 || !isSortedUniqueStrings(card.Topics) ||
		strings.TrimSpace(card.LeanTheoremName) == "" || len(card.LeanTheoremName) > 512 ||
		!validSHA256(card.LeanStatementSHA256) || !validSHA256(card.StatementSourceSHA256) ||
		!strings.HasPrefix(strings.ToUpper(card.LeanStatus), "PASSED") || len(card.LeanStatus) > 128 ||
		!isSortedUniqueStrings(card.Axioms) || len(card.Axioms) > 64 ||
		!validSHA256(card.ReceiptSHA256) || !validSHA256(card.RunManifestSHA256) || !validSHA256(card.CompiledArtifactSHA256) ||
		len(card.SourceHashes) == 0 || len(card.SourceHashes) > 32 || !isSortedUniqueStrings(card.SourceHashes) ||
		card.M0Status != string(ReviewYes) || !validSHA256(card.M0PacketSHA256) || !validSHA256(card.M0RecordSHA256) ||
		card.M4Status != "NOT_PROMOTED" || card.NoveltyStatus != "NOT_CLAIMED" ||
		strings.TrimSpace(card.ClaimLimit) == "" || len(card.ClaimLimit) > 2048 ||
		!validSHA256(card.SummarySHA256) || !validSHA256(card.AuditSHA256) ||
		!isSortedEvidenceFiles(card.EvidenceFiles) || len(card.EvidenceFiles) > ownerResultOverlayMaxFiles {
		return errors.New("record is outside the bounded reviewed local-only long-form result schema")
	}
	for _, path := range []string{card.StatementSourcePath, card.M0TargetSourcePath, card.ReceiptPath, card.CompiledArtifactPath,
		card.M0PacketPath, card.M0RecordPath, card.RunManifestPath, card.RunManifestChecksumPath,
		card.PackageManifestPath, card.FailedAttemptsPath,
		card.HistoricalStopPath, card.HistoricalReceiptPath, card.SummaryPath, card.AuditPath} {
		if !isCaseRootRelativePath(path) {
			return errors.New("record contains a non-local evidence reference")
		}
	}
	for _, hash := range append(append([]string{}, card.SourceHashes...), card.Axioms...) {
		if strings.TrimSpace(hash) == "" {
			return errors.New("record contains a blank source hash or axiom")
		}
	}
	for _, hash := range card.SourceHashes {
		if !validSHA256(hash) {
			return errors.New("record contains a malformed source hash")
		}
	}
	for _, topic := range card.Topics {
		if strings.TrimSpace(topic) != topic || topic == "" || len(topic) > 128 {
			return errors.New("record contains an invalid topic token")
		}
	}
	for _, axiom := range card.Axioms {
		if strings.TrimSpace(axiom) != axiom || axiom == "" || len(axiom) > 256 {
			return errors.New("record contains an invalid axiom name")
		}
	}
	for path, expected := range map[string]string{
		card.StatementSourcePath:     card.StatementSourceSHA256,
		card.M0TargetSourcePath:      "",
		card.ReceiptPath:             card.ReceiptSHA256,
		card.CompiledArtifactPath:    card.CompiledArtifactSHA256,
		card.M0PacketPath:            card.M0PacketSHA256,
		card.M0RecordPath:            card.M0RecordSHA256,
		card.RunManifestPath:         card.RunManifestSHA256,
		card.RunManifestChecksumPath: "",
		card.PackageManifestPath:     card.PackageManifestSHA256,
		card.FailedAttemptsPath:      card.FailedAttemptsSHA256,
		card.HistoricalStopPath:      card.HistoricalStopSHA256,
		card.HistoricalReceiptPath:   card.HistoricalReceiptSHA256,
		card.SummaryPath:             card.SummarySHA256,
		card.AuditPath:               card.AuditSHA256,
	} {
		actual := hashFromCardEvidence(card, path)
		if actual == "" || (expected != "" && actual != expected) {
			return fmt.Errorf("record evidence list does not bind %q to its declared hash", path)
		}
	}
	return nil
}

func validateOwnerLongFormM20Evidence(card ownerLongFormResultCard, files map[string][]byte) error {
	read := func(path string) ([]byte, error) {
		data, ok := files[path]
		if !ok {
			return nil, fmt.Errorf("required evidence file %q is not hash-bound", path)
		}
		return data, nil
	}
	var summary struct {
		Status                         string   `json:"status"`
		TargetTheorem                  string   `json:"target_theorem"`
		TargetSourceSHA256             string   `json:"target_source_sha256"`
		TargetTypeSHA256               string   `json:"target_type_sha256"`
		FamiliesComposed               int      `json:"families_composed"`
		IntermediateModules            int      `json:"intermediate_modules_compiled"`
		FinalAxioms                    []string `json:"final_axioms"`
		SorryAxReported                bool     `json:"sorryAx_reported"`
		FinalOleanSHA256               string   `json:"final_olean_sha256"`
		M0PacketSHA256                 string   `json:"m0_packet_sha256"`
		M4GateEffect                   string   `json:"gate_effect"`
		HistoricalFailureOK            bool     `json:"historical_failure_preserved"`
		HistoricalFailureReceiptSHA256 string   `json:"historical_failure_receipt_sha256"`
		HistoricalStopSHA256           string   `json:"historical_stop_sha256"`
	}
	summaryBytes, err := read(card.SummaryPath)
	if err != nil {
		return err
	}
	if _, err := uniqueJSONObject(summaryBytes); err != nil {
		return fmt.Errorf("summary JSON is ambiguous: %w", err)
	}
	if err := json.Unmarshal(summaryBytes, &summary); err != nil {
		return fmt.Errorf("decode composition summary: %w", err)
	}
	if sha256Hex(summaryBytes) != card.SummarySHA256 || summary.Status != "PASS_COMPOSED_AGGREGATE_CANDIDATE" ||
		summary.TargetTheorem != card.LeanTheoremName || summary.TargetTypeSHA256 != card.LeanStatementSHA256 ||
		summary.FamiliesComposed != 2652 || summary.IntermediateModules != 133 ||
		!equalStringSlices(sortedUniqueStrings(summary.FinalAxioms), card.Axioms) || summary.SorryAxReported ||
		summary.FinalOleanSHA256 != card.CompiledArtifactSHA256 || summary.M0PacketSHA256 != card.M0PacketSHA256 ||
		summary.M4GateEffect != "No M4 or downstream gate promotion." || !summary.HistoricalFailureOK ||
		summary.HistoricalFailureReceiptSHA256 != card.HistoricalReceiptSHA256 ||
		summary.HistoricalStopSHA256 != card.HistoricalStopSHA256 {
		return errors.New("composition summary does not match the pinned long-form result record")
	}

	var m0 struct {
		Schema             string `json:"schema"`
		Decision           string `json:"decision"`
		GateEffect         string `json:"gate_effect"`
		PacketSHA256       string `json:"packet_sha256"`
		TargetSourceSHA256 string `json:"target_source_sha256"`
		ReviewScope        string `json:"review_scope"`
	}
	m0Bytes, err := read(card.M0RecordPath)
	if err != nil {
		return err
	}
	if sha256Hex(m0Bytes) != card.M0RecordSHA256 {
		return errors.New("M0 review record hash differs from the overlay")
	}
	if _, err := uniqueJSONObject(m0Bytes); err != nil {
		return fmt.Errorf("M0 review JSON is ambiguous: %w", err)
	}
	if err := json.Unmarshal(m0Bytes, &m0); err != nil {
		return fmt.Errorf("decode M0 review record: %w", err)
	}
	if m0.Schema != "mathcase-owner-m0-review-record-v1" || m0.Decision != string(ReviewYes) ||
		m0.GateEffect != "M0 statement review only; no M4 or downstream status change." ||
		m0.PacketSHA256 != card.M0PacketSHA256 || m0.TargetSourceSHA256 != summary.TargetSourceSHA256 ||
		m0.ReviewScope != "statement fidelity only" {
		return errors.New("M0 record does not bind a YES statement review to the composed target")
	}
	if hashFromCardEvidence(card, card.M0TargetSourcePath) != m0.TargetSourceSHA256 {
		return errors.New("M0 target source file does not match its review binding")
	}
	packetBytes, err := read(card.M0PacketPath)
	if err != nil {
		return err
	}
	if sha256Hex(packetBytes) != card.M0PacketSHA256 {
		return errors.New("M0 packet bytes do not match the reviewed packet digest")
	}

	var audit struct {
		Schema                        string  `json:"schema"`
		Status                        string  `json:"status"`
		NoLeanProcessLaunched         bool    `json:"no_lean_process_launched"`
		CompositionManifestFilesMatch int     `json:"composition_manifest_files_matching"`
		CompositionManifestFiles      int     `json:"composition_manifest_files_checked"`
		ReceiptRowsMatch              int     `json:"composition_receipt_rows_matching"`
		ReceiptRows                   int     `json:"composition_receipt_rows"`
		RunManifestSHA256             string  `json:"run_manifest_sha256"`
		M0PacketSHA256                string  `json:"m0_packet_sha256"`
		SummarySHA256                 string  `json:"summary_sha256"`
		FinalOleanSHA256              string  `json:"final_olean_sha256"`
		M4Promoted                    bool    `json:"m4_promoted"`
		ProviderCalls                 int     `json:"provider_calls"`
		ModelCalls                    int     `json:"model_calls"`
		SearchCalls                   int     `json:"search_calls"`
		CostUSD                       float64 `json:"cost_usd"`
		Failures                      []any   `json:"failures"`
	}
	auditBytes, err := read(card.AuditPath)
	if err != nil {
		return err
	}
	if sha256Hex(auditBytes) != card.AuditSHA256 {
		return errors.New("read-only audit verification hash differs from the overlay")
	}
	if _, err := uniqueJSONObject(auditBytes); err != nil {
		return fmt.Errorf("audit verification JSON is ambiguous: %w", err)
	}
	if err := json.Unmarshal(auditBytes, &audit); err != nil {
		return fmt.Errorf("decode read-only audit verification: %w", err)
	}
	if audit.Schema != "mathcase-m20-composition-readonly-audit-v1" ||
		audit.Status != "PASS_STORED_COMPOSITION_EVIDENCE_HASH_AUDIT" || !audit.NoLeanProcessLaunched ||
		audit.CompositionManifestFiles != 151 || audit.CompositionManifestFilesMatch != audit.CompositionManifestFiles ||
		audit.ReceiptRows != 134 || audit.ReceiptRowsMatch != audit.ReceiptRows ||
		audit.RunManifestSHA256 != card.RunManifestSHA256 ||
		audit.M0PacketSHA256 != card.M0PacketSHA256 || audit.SummarySHA256 != card.SummarySHA256 ||
		audit.FinalOleanSHA256 != card.CompiledArtifactSHA256 || audit.M4Promoted ||
		audit.ProviderCalls != 0 || audit.ModelCalls != 0 || audit.SearchCalls != 0 || audit.CostUSD != 0 || len(audit.Failures) != 0 {
		return errors.New("stored composition evidence audit does not validate the overlay result")
	}
	if hashFromCardEvidence(card, card.CompiledArtifactPath) != card.CompiledArtifactSHA256 {
		return errors.New("compiled theorem artifact does not match the overlay result binding")
	}
	checksumBytes, err := read(card.RunManifestChecksumPath)
	if err != nil {
		return err
	}
	checksumFields := strings.Fields(string(checksumBytes))
	if len(checksumFields) != 2 || checksumFields[0] != card.RunManifestSHA256 || checksumFields[1] != "run-manifest.json" {
		return errors.New("composition run-manifest checksum does not bind the pinned run manifest")
	}
	if err := validateOwnerLongFormM20HistoricalFailures(card, files); err != nil {
		return err
	}

	receiptBytes, err := read(card.ReceiptPath)
	if err != nil {
		return err
	}
	if sha256Hex(receiptBytes) != card.ReceiptSHA256 {
		return errors.New("compile receipt table hash differs from the overlay")
	}
	reader := csv.NewReader(bytes.NewReader(receiptBytes))
	reader.Comma = '\t'
	reader.FieldsPerRecord = -1
	rows, err := reader.ReadAll()
	if err != nil || len(rows) < 2 {
		return errors.New("compile receipt table is malformed")
	}
	header := make(map[string]int, len(rows[0]))
	for i, name := range rows[0] {
		header[name] = i
	}
	for _, name := range []string{"module", "source_sha256", "olean_sha256", "exit_code"} {
		if _, ok := header[name]; !ok {
			return fmt.Errorf("compile receipt table lacks %q", name)
		}
	}
	found := false
	for _, row := range rows[1:] {
		if len(row) != len(rows[0]) || row[header["module"]] != "M20CompositionAllFamiliesV1" {
			continue
		}
		if row[header["source_sha256"]] != card.StatementSourceSHA256 ||
			row[header["olean_sha256"]] != card.CompiledArtifactSHA256 || row[header["exit_code"]] != "0" {
			return errors.New("final theorem compile receipt does not match its source, artifact, or exit code")
		}
		found = true
		break
	}
	if !found {
		return errors.New("compile receipt table omits the final composed theorem")
	}
	return nil
}

func validateOwnerLongFormM20HistoricalFailures(card ownerLongFormResultCard, files map[string][]byte) error {
	read := func(path string) ([]byte, error) {
		data, ok := files[path]
		if !ok {
			return nil, fmt.Errorf("required historical failure evidence %q is not hash-bound", path)
		}
		return data, nil
	}
	manifestBytes, err := read(card.FailedAttemptsPath)
	if err != nil {
		return err
	}
	var manifest struct {
		Schema                 string `json:"schema"`
		QualifiedProofFailures int    `json:"qualified_proof_failures"`
		Attempts               []struct {
			Attempt                 string `json:"attempt"`
			DiagnosticCaptureStatus string `json:"diagnostic_capture_status"`
			DiagnosticPath          string `json:"diagnostic_path"`
			ExitCode                int    `json:"exit_code"`
			Failure                 string `json:"failure"`
			ReceiptPath             string `json:"receipt_path"`
		} `json:"attempts"`
	}
	if _, err := uniqueJSONObject(manifestBytes); err != nil {
		return fmt.Errorf("failed-attempt manifest JSON is ambiguous: %w", err)
	}
	if err := json.Unmarshal(manifestBytes, &manifest); err != nil {
		return fmt.Errorf("decode failed-attempt manifest: %w", err)
	}
	if manifest.Schema != "collatz-m20-failed-attempts-manifest-v1" || manifest.QualifiedProofFailures != 0 || len(manifest.Attempts) != 3 {
		return errors.New("M20 historical manifest does not preserve exactly the three bounded failed attempts")
	}
	want := []struct {
		name     string
		exitCode int
	}{
		{name: "compile-smoke-attempt1", exitCode: 1},
		{name: "compile-smoke-attempt2", exitCode: 1},
		{name: "aggregate-memory-cap", exitCode: 137},
	}
	for index, expected := range want {
		attempt := manifest.Attempts[index]
		if attempt.Attempt != expected.name || attempt.ExitCode != expected.exitCode ||
			strings.TrimSpace(attempt.Failure) == "" || strings.TrimSpace(attempt.DiagnosticPath) == "" ||
			strings.TrimSpace(attempt.ReceiptPath) == "" ||
			(attempt.DiagnosticCaptureStatus != "captured" && attempt.DiagnosticCaptureStatus != "empty") {
			return fmt.Errorf("M20 historical attempt %d does not match the preserved failure sequence", index+1)
		}
	}

	stopBytes, err := read(card.HistoricalStopPath)
	if err != nil {
		return err
	}
	var stop struct {
		Schema              string `json:"schema"`
		BatchReceiptPath    string `json:"batch_receipt_path"`
		BatchReceiptSHA256  string `json:"batch_receipt_sha256"`
		ExitCode            int    `json:"exit_code"`
		MemoryLimitBytes    int64  `json:"memory_limit_bytes"`
		OOMKilled           bool   `json:"oom_killed"`
		OperatorStopped     bool   `json:"operator_stopped"`
		RawReceiptExitCode  int    `json:"raw_receipt_exit_code"`
		RawReceiptOOMKilled bool   `json:"raw_receipt_oom_killed"`
	}
	if _, err := uniqueJSONObject(stopBytes); err != nil {
		return fmt.Errorf("historical stop JSON is ambiguous: %w", err)
	}
	if err := json.Unmarshal(stopBytes, &stop); err != nil {
		return fmt.Errorf("decode historical aggregate stop: %w", err)
	}
	if stop.Schema != "mathcase-m20-aggregate-resource-stop-v1" ||
		stop.BatchReceiptSHA256 != card.HistoricalReceiptSHA256 || stop.ExitCode != 137 ||
		stop.RawReceiptExitCode != 137 || stop.MemoryLimitBytes != 2147483648 || stop.OOMKilled ||
		stop.RawReceiptOOMKilled || !stop.OperatorStopped {
		return errors.New("historical M20 aggregate stop does not match the recorded 2 GiB operator stop")
	}
	wantReceiptPath := strings.TrimPrefix(card.HistoricalReceiptPath, "repo/research/collatz/m20/")
	if stop.BatchReceiptPath != wantReceiptPath {
		return errors.New("historical M20 stop record points to a different batch receipt")
	}
	receiptBytes, err := read(card.HistoricalReceiptPath)
	if err != nil {
		return err
	}
	if sha256Hex(receiptBytes) != card.HistoricalReceiptSHA256 {
		return errors.New("historical failed batch receipt differs from its declared digest")
	}
	var packageManifest struct {
		FailedAttemptsManifest  string `json:"failed_attempts_manifest"`
		AggregateAttemptReceipt string `json:"aggregate_attempt_receipt"`
		Files                   []struct {
			Path   string `json:"path"`
			SHA256 string `json:"sha256"`
		} `json:"files"`
	}
	packageBytes, err := read(card.PackageManifestPath)
	if err != nil {
		return err
	}
	if _, err := uniqueJSONObject(packageBytes); err != nil {
		return fmt.Errorf("M20 package manifest JSON is ambiguous: %w", err)
	}
	if err := json.Unmarshal(packageBytes, &packageManifest); err != nil {
		return fmt.Errorf("decode M20 package manifest: %w", err)
	}
	wantManifestPath := strings.TrimPrefix(card.FailedAttemptsPath, "repo/research/collatz/m20/")
	wantStopPath := strings.TrimPrefix(card.HistoricalStopPath, "repo/research/collatz/m20/")
	wantReceiptPath = strings.TrimPrefix(card.HistoricalReceiptPath, "repo/research/collatz/m20/")
	if packageManifest.FailedAttemptsManifest != wantManifestPath || packageManifest.AggregateAttemptReceipt != wantStopPath {
		return errors.New("M20 package manifest does not name the pinned failed-attempt and aggregate-stop records")
	}
	fileHashes := make(map[string]string, len(packageManifest.Files))
	for _, item := range packageManifest.Files {
		if _, duplicate := fileHashes[item.Path]; duplicate {
			return errors.New("M20 package manifest repeats a file path")
		}
		if !isCaseRootRelativePath(item.Path) || !validSHA256(item.SHA256) {
			return errors.New("M20 package manifest has a malformed file binding")
		}
		fileHashes[item.Path] = item.SHA256
	}
	if fileHashes[wantManifestPath] != card.FailedAttemptsSHA256 ||
		fileHashes[wantStopPath] != card.HistoricalStopSHA256 || fileHashes[wantReceiptPath] != card.HistoricalReceiptSHA256 {
		return errors.New("M20 package manifest does not bind the preserved historical stop and failed receipt hashes")
	}
	for _, attempt := range manifest.Attempts {
		for _, relativePath := range []string{attempt.ReceiptPath, attempt.DiagnosticPath} {
			caseRootPath := "repo/research/collatz/m20/" + relativePath
			if !isCaseRootRelativePath(caseRootPath) {
				return errors.New("historical failed-attempt manifest contains a non-local evidence path")
			}
			bytes, err := read(caseRootPath)
			if err != nil {
				return fmt.Errorf("read preserved historical failed-attempt file: %w", err)
			}
			if fileHashes[relativePath] != sha256Hex(bytes) {
				return fmt.Errorf("M20 package manifest does not match preserved failure evidence %q", relativePath)
			}
		}
	}
	return nil
}

func hashFromCardEvidence(card ownerLongFormResultCard, path string) string {
	for _, evidence := range card.EvidenceFiles {
		if evidence.Path == path {
			return evidence.SHA256
		}
	}
	return ""
}

func knowledgeGraphRecordFromLongFormResult(card ownerLongFormResultCardLoaded, overlayManifestSHA256 string) KnowledgeGraphRecord {
	return KnowledgeGraphRecord{
		CaseID: card.card.CaseID, StatementSHA256: card.card.LeanStatementSHA256,
		GraphRowSHA256: card.rowSHA256, RecordKind: card.card.RecordKind, EvidenceProfile: card.card.EvidenceProfile, Title: card.card.Title,
		Summary: card.card.Summary, StatementSourcePath: card.card.StatementSourcePath,
		ClaimLimit: card.card.ClaimLimit, ProofUseDisposition: relatedSuggestionProofUseDisposition,
		ResultOverlayManifestSHA256: overlayManifestSHA256,
		LeanStatus:                  card.card.LeanStatus, Axioms: sortedUniqueStrings(card.card.Axioms),
		ReceiptSHA256: card.card.ReceiptSHA256, SourceHashes: sortedUniqueStrings(card.card.SourceHashes),
		CompiledArtifactSHA256: card.card.CompiledArtifactSHA256, M0Status: card.card.M0Status,
		M4Status: card.card.M4Status, NoveltyStatus: card.card.NoveltyStatus,
	}
}

func bindLongFormResultOverlaySearchReceipt(result *KnowledgeSearchResult) error {
	if result == nil {
		return errors.New("researchctl: search result is required to bind the long-form result overlay")
	}
	manifestSHA256 := result.LongFormResultOverlayManifestSHA256
	recordsSHA256 := result.LongFormResultOverlayRecordsSHA256
	if (manifestSHA256 == "") != (recordsSHA256 == "") {
		return errors.New("researchctl: long-form result overlay search binding is incomplete")
	}
	if manifestSHA256 == "" {
		return nil
	}
	if !validSHA256(manifestSHA256) || !validSHA256(recordsSHA256) {
		return errors.New("researchctl: long-form result overlay search binding is malformed")
	}
	var receipt KnowledgeSearchReceipt
	if err := decodeKnowledgeSearchReceipt(result.SearchReceipt, &receipt); err != nil {
		return err
	}
	receipt.LongFormResultOverlayManifestSHA256 = manifestSHA256
	receipt.LongFormResultOverlayRecordsSHA256 = recordsSHA256
	encoded, err := json.Marshal(receipt)
	if err != nil || len(encoded) == 0 || len(encoded) > maxKnowledgeSearchReceiptBytes {
		return errors.New("researchctl: long-form result overlay search receipt is outside its bound")
	}
	result.SearchReceipt = encoded
	result.SearchReceiptSHA256 = sha256Hex(encoded)
	return nil
}

func extractLeanTheoremType(source []byte, theoremName string) ([]byte, error) {
	localName := theoremName
	if dot := strings.LastIndexByte(localName, '.'); dot >= 0 {
		localName = localName[dot+1:]
	}
	anchor := "theorem " + localName + " :"
	text := string(source)
	if strings.Count(text, anchor) != 1 {
		return nil, errors.New("expected exactly one named theorem declaration")
	}
	start := strings.Index(text, anchor) + len(anchor)
	rest := text[start:]
	end := strings.Index(rest, ":= by")
	if end < 0 {
		return nil, errors.New("named theorem declaration has no proof boundary")
	}
	typeText := strings.TrimSpace(rest[:end])
	if typeText == "" || len(typeText) > ownerResultOverlayMaxSourceBytes {
		return nil, errors.New("named theorem type is empty or exceeds its bound")
	}
	return []byte(typeText), nil
}

func readCaseRootFile(caseRoot, relativePath string, maxBytes int64) ([]byte, error) {
	if !isCaseRootRelativePath(relativePath) || maxBytes <= 0 {
		return nil, errors.New("evidence path is not a bounded case-root-relative path")
	}
	root, err := filepath.Abs(caseRoot)
	if err != nil {
		return nil, err
	}
	parts := strings.Split(filepath.FromSlash(relativePath), string(filepath.Separator))
	path := root
	for index, part := range parts {
		path = filepath.Join(path, part)
		info, err := os.Lstat(path)
		if err != nil {
			return nil, err
		}
		if info.Mode()&os.ModeSymlink != 0 || (index < len(parts)-1 && !info.IsDir()) {
			return nil, errors.New("evidence path traverses a symbolic link or non-directory")
		}
		if index == len(parts)-1 && !info.Mode().IsRegular() {
			return nil, errors.New("evidence path is not a regular file")
		}
	}
	info, err := os.Stat(path)
	if err != nil {
		return nil, err
	}
	if info.Size() < 0 || info.Size() > maxBytes {
		return nil, errors.New("evidence file exceeds its byte bound")
	}
	file, err := os.Open(path)
	if err != nil {
		return nil, err
	}
	defer file.Close()
	data, err := io.ReadAll(io.LimitReader(file, maxBytes+1))
	if err != nil {
		return nil, err
	}
	if int64(len(data)) > maxBytes {
		return nil, errors.New("evidence file exceeds its byte bound")
	}
	return data, nil
}

func isCaseRootRelativePath(path string) bool {
	if strings.TrimSpace(path) == "" || strings.Contains(path, `\`) || strings.HasPrefix(path, "/") ||
		filepath.IsAbs(path) || strings.Contains(path, "//") {
		return false
	}
	clean := filepath.ToSlash(filepath.Clean(filepath.FromSlash(path)))
	return clean == path && clean != "." && clean != ".." && !strings.HasPrefix(clean, "../")
}

func isSortedEvidenceFiles(files []ownerResultEvidenceFile) bool {
	for i, file := range files {
		if !isCaseRootRelativePath(file.Path) || !validSHA256(file.SHA256) ||
			(i > 0 && files[i-1].Path >= file.Path) {
			return false
		}
	}
	return len(files) > 0
}
