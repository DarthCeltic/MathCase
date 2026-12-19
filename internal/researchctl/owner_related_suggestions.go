package researchctl

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"sort"
	"strings"
	"unicode"
	"unicode/utf8"
)

const (
	RelatedKnowledgeSuggestionSchemaVersion       = "mathcase-related-knowledge-suggestions-v1"
	relatedSuggestionMethod                       = "WEIGHTED_LEAN_IDENTIFIER_AND_NOTATION_OVERLAP_V2"
	relatedSuggestionMethodLegacy                 = "WEIGHTED_IDENTIFIER_OVERLAP_V1"
	relatedSuggestionProofUseDisposition          = "NOT_AUTHORIZED_BY_RETRIEVAL"
	maxRelatedSuggestionCandidates                = 20
	maxRelatedSuggestionReceiptBytes              = 64 << 10
	maxRelatedSuggestionStatementBytes            = 16 << 10
	minRelatedSuggestionTokenWeight         int64 = 200
	minRelatedSuggestionScore               int64 = 200
)

// RelatedKnowledgeSuggestionCandidate contains a reference and provenance,
// not the candidate theorem text. A caller must not treat a suggestion as
// proof input or as source-use authorization.
type RelatedKnowledgeSuggestionCandidate struct {
	CaseID                      string   `json:"case_id"`
	StatementSHA256             string   `json:"statement_sha256"`
	GraphRowSHA256              string   `json:"graph_row_sha256"`
	RecordKind                  string   `json:"record_kind,omitempty"`
	EvidenceProfile             string   `json:"evidence_profile,omitempty"`
	Title                       string   `json:"title,omitempty"`
	Summary                     string   `json:"summary,omitempty"`
	StatementSourcePath         string   `json:"statement_source_path,omitempty"`
	ClaimLimit                  string   `json:"claim_limit,omitempty"`
	ResultOverlayManifestSHA256 string   `json:"result_overlay_manifest_sha256,omitempty"`
	OverlayRecordSHA256         string   `json:"overlay_record_sha256,omitempty"`
	LeanStatus                  string   `json:"lean_status"`
	Axioms                      []string `json:"axioms"`
	ReceiptSHA256               string   `json:"receipt_sha256"`
	SourceHashes                []string `json:"source_hashes"`
	CompiledArtifactSHA256      string   `json:"compiled_artifact_sha256,omitempty"`
	M0Status                    string   `json:"m0_status"`
	M4Status                    string   `json:"m4_status"`
	NoveltyStatus               string   `json:"novelty_status"`
	// MatchedIdentifiers contains Lean identifier tokens plus canonical names
	// for notation (for example, the glyph ≤ maps to "le").
	MatchedIdentifiers   []string `json:"matched_identifiers"`
	WeightedOverlapScore int64    `json:"weighted_overlap_score"`
}

// RelatedKnowledgeSuggestionReceipt binds an owner-local lexical suggestion
// list to the exact query and graph snapshot. It deliberately makes no
// semantic-relevance or proof-use claim.
type RelatedKnowledgeSuggestionReceipt struct {
	SchemaVersion               string                                `json:"schema_version"`
	GraphScope                  string                                `json:"graph_scope"`
	GraphManifestSHA256         string                                `json:"graph_manifest_sha256"`
	GraphIndexSHA256            string                                `json:"graph_index_sha256"`
	NormalizerScriptSHA256      string                                `json:"normalizer_script_sha256,omitempty"`
	NormalizerBindingStatus     string                                `json:"normalizer_binding_status"`
	ResultOverlayManifestSHA256 string                                `json:"result_overlay_manifest_sha256,omitempty"`
	ProblemID                   string                                `json:"problem_id"`
	StatementSHA256             string                                `json:"statement_sha256"`
	LeanStatementSHA256         string                                `json:"lean_statement_sha256"`
	CatalogSnapshotSHA256       string                                `json:"catalog_snapshot_sha256"`
	Method                      string                                `json:"method"`
	EligibleCandidateCount      int                                   `json:"eligible_candidate_count"`
	Limit                       int                                   `json:"limit"`
	ProofUseDisposition         string                                `json:"proof_use_disposition"`
	SemanticInference           bool                                  `json:"semantic_inference"`
	StatementTextIncluded       bool                                  `json:"statement_text_included"`
	Candidates                  []RelatedKnowledgeSuggestionCandidate `json:"candidates"`
}

// RelatedKnowledgeSuggestionResult is separate from exact graph search and
// is not consumed by the controller's proof-attempt path.
type RelatedKnowledgeSuggestionResult struct {
	ReceiptSHA256    string   `json:"receipt_sha256"`
	Receipt          []byte   `json:"receipt"`
	CandidateCaseIDs []string `json:"candidate_case_ids"`
	MatchCount       int      `json:"match_count"`
}

type relatedSuggestionRow struct {
	row        ownerGraphRow
	tokens     []string
	resultCard *ownerLongFormResultCardLoaded
}

type relatedSuggestionRanked struct {
	candidate RelatedKnowledgeSuggestionCandidate
}

// SuggestRelated returns deterministic identifier and Lean-notation overlap
// references from an independently hash-pinned owner graph. Generic type
// tokens and low-information overlap are suppressed. Only rows with M0 YES, a
// passed Lean status, and a bound receipt can be suggested. It returns hashes
// and status metadata but not theorem text; suggestions are not proof input or
// source-use authorization.
func (g *OwnerJSONLGraph) SuggestRelated(
	ctx context.Context,
	binding CaseBinding,
	leanStatement string,
	limit int,
) (RelatedKnowledgeSuggestionResult, error) {
	if g == nil || ctx == nil {
		return RelatedKnowledgeSuggestionResult{}, errors.New("researchctl: owner graph and context are required")
	}
	if err := ctx.Err(); err != nil {
		return RelatedKnowledgeSuggestionResult{}, err
	}
	if err := binding.Validate(); err != nil {
		return RelatedKnowledgeSuggestionResult{}, err
	}
	if !validSHA256(binding.LeanStatementSHA256) || len(leanStatement) == 0 ||
		len(leanStatement) > maxRelatedSuggestionStatementBytes || !utf8.ValidString(leanStatement) ||
		sha256Hex([]byte(leanStatement)) != binding.LeanStatementSHA256 {
		return RelatedKnowledgeSuggestionResult{}, errors.New("researchctl: related suggestions require the exact bounded Lean statement bound by the case")
	}
	if limit < 1 || limit > maxRelatedSuggestionCandidates {
		return RelatedKnowledgeSuggestionResult{}, fmt.Errorf("researchctl: related suggestion limit must be between 1 and %d", maxRelatedSuggestionCandidates)
	}
	if !validSHA256(g.manifestSHA256) || !validSHA256(g.indexSHA256) {
		return RelatedKnowledgeSuggestionResult{}, errors.New("researchctl: related suggestions require a validated, hash-pinned owner graph")
	}
	if g.normalizerBindingStatus != "SCRIPT_HASH_PINNED" && g.normalizerBindingStatus != "LEGACY_NORMALIZER_HASH_UNBOUND" {
		return RelatedKnowledgeSuggestionResult{}, errors.New("researchctl: owner graph normalizer binding status is invalid")
	}
	if g.normalizerBindingStatus == "SCRIPT_HASH_PINNED" && !validSHA256(g.normalizerScriptSHA256) {
		return RelatedKnowledgeSuggestionResult{}, errors.New("researchctl: pinned owner graph normalizer digest is invalid")
	}

	queryTokens := leanIdentifierTokens(leanStatement)
	if len(queryTokens) == 0 {
		return RelatedKnowledgeSuggestionResult{}, errors.New("researchctl: query has no indexable Lean identifiers")
	}
	querySet := make(map[string]struct{}, len(queryTokens))
	for _, token := range queryTokens {
		querySet[token] = struct{}{}
	}

	eligible := make([]relatedSuggestionRow, 0, len(g.byCaseID)+len(g.longFormResultCards))
	for _, row := range g.byCaseID {
		if err := ctx.Err(); err != nil {
			return RelatedKnowledgeSuggestionResult{}, err
		}
		if row.StatementSHA256 == binding.LeanStatementSHA256 || row.M0Status != string(ReviewYes) ||
			!strings.HasPrefix(strings.ToUpper(row.LeanStatus), "PASSED") || !validSHA256(row.ReceiptSHA256) {
			continue
		}
		tokens := leanIdentifierTokens(row.LeanStatementExact)
		if len(tokens) == 0 {
			continue
		}
		eligible = append(eligible, relatedSuggestionRow{row: row, tokens: tokens})
	}
	for index := range g.longFormResultCards {
		if err := ctx.Err(); err != nil {
			return RelatedKnowledgeSuggestionResult{}, err
		}
		card := &g.longFormResultCards[index]
		if card.card.LeanStatementSHA256 == binding.LeanStatementSHA256 || card.card.M0Status != string(ReviewYes) ||
			!strings.HasPrefix(strings.ToUpper(card.card.LeanStatus), "PASSED") || !validSHA256(card.card.ReceiptSHA256) {
			continue
		}
		if len(card.tokens) == 0 {
			continue
		}
		row := ownerGraphRow{
			CaseID: card.card.CaseID, LeanStatementExact: card.statementText,
			StatementSHA256: card.card.LeanStatementSHA256, GraphRowSHA256: card.rowSHA256,
			LeanStatus: card.card.LeanStatus, Axioms: append([]string{}, card.card.Axioms...),
			ReceiptSHA256: card.card.ReceiptSHA256, SourceHashes: append([]string{}, card.card.SourceHashes...),
			CompiledArtifactSHA256: card.card.CompiledArtifactSHA256,
			M0Status:               card.card.M0Status, M4Status: card.card.M4Status, NoveltyStatus: card.card.NoveltyStatus,
		}
		eligible = append(eligible, relatedSuggestionRow{row: row, tokens: card.tokens, resultCard: card})
	}
	if len(eligible) > 0 {
		sort.Slice(eligible, func(i, j int) bool { return eligible[i].row.CaseID < eligible[j].row.CaseID })
	}

	documentFrequency := make(map[string]int, len(queryTokens))
	for _, item := range eligible {
		for _, token := range item.tokens {
			if _, wanted := querySet[token]; wanted {
				documentFrequency[token]++
			}
		}
	}

	ranked := make([]relatedSuggestionRanked, 0, len(eligible))
	for _, item := range eligible {
		if err := ctx.Err(); err != nil {
			return RelatedKnowledgeSuggestionResult{}, err
		}
		matched := make([]string, 0, len(queryTokens))
		var score int64
		for _, token := range queryTokens {
			frequency := documentFrequency[token]
			if frequency == 0 || !containsSortedString(item.tokens, token) {
				continue
			}
			weight := int64((len(eligible) - frequency + 1) * 1000 / len(eligible))
			if weight < minRelatedSuggestionTokenWeight {
				continue
			}
			score += weight
			matched = append(matched, token)
		}
		if score < minRelatedSuggestionScore {
			continue
		}
		row := item.row
		candidate := RelatedKnowledgeSuggestionCandidate{
			CaseID: row.CaseID, StatementSHA256: row.StatementSHA256, GraphRowSHA256: row.GraphRowSHA256,
			LeanStatus: row.LeanStatus, Axioms: sortedUniqueStrings(append([]string{}, row.Axioms...)),
			ReceiptSHA256: row.ReceiptSHA256, SourceHashes: sortedUniqueStrings(append([]string{}, row.SourceHashes...)),
			CompiledArtifactSHA256: row.CompiledArtifactSHA256, M0Status: row.M0Status, M4Status: row.M4Status,
			NoveltyStatus: row.NoveltyStatus, MatchedIdentifiers: matched, WeightedOverlapScore: score,
		}
		if item.resultCard != nil {
			candidate.RecordKind = item.resultCard.card.RecordKind
			candidate.EvidenceProfile = item.resultCard.card.EvidenceProfile
			candidate.Title = item.resultCard.card.Title
			candidate.Summary = item.resultCard.card.Summary
			candidate.StatementSourcePath = item.resultCard.card.StatementSourcePath
			candidate.ClaimLimit = item.resultCard.card.ClaimLimit
			candidate.ResultOverlayManifestSHA256 = g.longFormResultOverlayManifestSHA256
			candidate.OverlayRecordSHA256 = item.resultCard.rowSHA256
		}
		ranked = append(ranked, relatedSuggestionRanked{candidate: candidate})
	}
	sort.Slice(ranked, func(i, j int) bool {
		left, right := ranked[i].candidate, ranked[j].candidate
		if left.WeightedOverlapScore != right.WeightedOverlapScore {
			return left.WeightedOverlapScore > right.WeightedOverlapScore
		}
		if left.CaseID != right.CaseID {
			return left.CaseID < right.CaseID
		}
		return left.StatementSHA256 < right.StatementSHA256
	})
	if len(ranked) > limit {
		ranked = ranked[:limit]
	}

	candidates := make([]RelatedKnowledgeSuggestionCandidate, 0, len(ranked))
	caseIDs := make([]string, 0, len(ranked))
	for _, item := range ranked {
		candidates = append(candidates, item.candidate)
		caseIDs = append(caseIDs, item.candidate.CaseID)
	}
	receipt := RelatedKnowledgeSuggestionReceipt{
		SchemaVersion: RelatedKnowledgeSuggestionSchemaVersion, GraphScope: GraphScopeOwnerLocal,
		GraphManifestSHA256: g.manifestSHA256, GraphIndexSHA256: g.indexSHA256,
		NormalizerScriptSHA256: g.normalizerScriptSHA256, NormalizerBindingStatus: g.normalizerBindingStatus,
		ResultOverlayManifestSHA256: g.longFormResultOverlayManifestSHA256,
		ProblemID:                   binding.ProblemID, StatementSHA256: binding.StatementSHA256,
		LeanStatementSHA256: binding.LeanStatementSHA256, CatalogSnapshotSHA256: binding.CatalogSnapshotSHA256,
		Method: relatedSuggestionMethod, EligibleCandidateCount: len(eligible), Limit: limit,
		ProofUseDisposition: relatedSuggestionProofUseDisposition, SemanticInference: false,
		StatementTextIncluded: false, Candidates: candidates,
	}
	encoded, err := json.Marshal(receipt)
	if err != nil {
		return RelatedKnowledgeSuggestionResult{}, fmt.Errorf("researchctl: encode related suggestion receipt: %w", err)
	}
	if len(encoded) > maxRelatedSuggestionReceiptBytes {
		return RelatedKnowledgeSuggestionResult{}, errors.New("researchctl: related suggestion receipt exceeds its byte bound")
	}
	result := RelatedKnowledgeSuggestionResult{
		ReceiptSHA256: sha256Hex(encoded), Receipt: encoded,
		CandidateCaseIDs: caseIDs, MatchCount: len(candidates),
	}
	if err := validateRelatedKnowledgeSuggestionResult(binding, result); err != nil {
		return RelatedKnowledgeSuggestionResult{}, err
	}
	return result, nil
}

func validateRelatedKnowledgeSuggestionResult(binding CaseBinding, result RelatedKnowledgeSuggestionResult) error {
	if err := binding.Validate(); err != nil {
		return err
	}
	if len(result.Receipt) == 0 || len(result.Receipt) > maxRelatedSuggestionReceiptBytes ||
		!validSHA256(result.ReceiptSHA256) || sha256Hex(result.Receipt) != result.ReceiptSHA256 {
		return errors.New("researchctl: related suggestion receipt bytes do not match their bounded SHA-256 binding")
	}
	if _, err := uniqueJSONObject(result.Receipt); err != nil {
		return fmt.Errorf("researchctl: related suggestion receipt JSON is ambiguous: %w", err)
	}
	var receipt RelatedKnowledgeSuggestionReceipt
	if err := decodeStrict(result.Receipt, &receipt); err != nil {
		return fmt.Errorf("researchctl: decode related suggestion receipt: %w", err)
	}
	canonicalReceipt, err := json.Marshal(receipt)
	if err != nil || !bytes.Equal(canonicalReceipt, result.Receipt) {
		return errors.New("researchctl: related suggestion receipt is not canonical JSON")
	}
	if receipt.SchemaVersion != RelatedKnowledgeSuggestionSchemaVersion || receipt.GraphScope != GraphScopeOwnerLocal ||
		receipt.ProblemID != binding.ProblemID || receipt.StatementSHA256 != binding.StatementSHA256 ||
		receipt.LeanStatementSHA256 != binding.LeanStatementSHA256 || receipt.CatalogSnapshotSHA256 != binding.CatalogSnapshotSHA256 ||
		!supportedRelatedSuggestionMethod(receipt.Method) || receipt.ProofUseDisposition != relatedSuggestionProofUseDisposition ||
		receipt.SemanticInference || receipt.StatementTextIncluded || receipt.Limit < 1 || receipt.Limit > maxRelatedSuggestionCandidates ||
		len(receipt.Candidates) > receipt.Limit || receipt.EligibleCandidateCount < len(receipt.Candidates) ||
		!validSHA256(receipt.GraphManifestSHA256) || !validSHA256(receipt.GraphIndexSHA256) {
		return errors.New("researchctl: related suggestion receipt has invalid scope, binding, limit, or use disposition")
	}
	if receipt.NormalizerBindingStatus != "SCRIPT_HASH_PINNED" && receipt.NormalizerBindingStatus != "LEGACY_NORMALIZER_HASH_UNBOUND" {
		return errors.New("researchctl: related suggestion receipt has an invalid normalizer binding status")
	}
	if receipt.NormalizerBindingStatus == "SCRIPT_HASH_PINNED" && !validSHA256(receipt.NormalizerScriptSHA256) {
		return errors.New("researchctl: related suggestion receipt omits its pinned normalizer digest")
	}
	if receipt.ResultOverlayManifestSHA256 != "" && !validSHA256(receipt.ResultOverlayManifestSHA256) {
		return errors.New("researchctl: related suggestion receipt has an invalid result-overlay pin")
	}
	if !equalStringSlices(result.CandidateCaseIDs, relatedSuggestionCaseIDs(receipt.Candidates)) || result.MatchCount != len(receipt.Candidates) {
		return errors.New("researchctl: related suggestion result IDs do not match its receipt")
	}
	seen := make(map[string]struct{}, len(receipt.Candidates))
	for i, candidate := range receipt.Candidates {
		if strings.TrimSpace(candidate.CaseID) == "" || len(candidate.CaseID) > 512 || !validSHA256(candidate.StatementSHA256) ||
			!validSHA256(candidate.GraphRowSHA256) || !validSHA256(candidate.ReceiptSHA256) ||
			candidate.StatementSHA256 == receipt.LeanStatementSHA256 ||
			candidate.M0Status != string(ReviewYes) || !strings.HasPrefix(strings.ToUpper(candidate.LeanStatus), "PASSED") ||
			candidate.WeightedOverlapScore <= 0 || len(candidate.MatchedIdentifiers) == 0 ||
			!equalStringSlices(candidate.MatchedIdentifiers, sortedUniqueStrings(candidate.MatchedIdentifiers)) ||
			!equalStringSlices(candidate.Axioms, sortedUniqueStrings(candidate.Axioms)) ||
			!equalStringSlices(candidate.SourceHashes, sortedUniqueStrings(candidate.SourceHashes)) {
			return fmt.Errorf("researchctl: related suggestion candidate %d has invalid evidence fields", i)
		}
		if candidate.RecordKind == "" {
			if candidate.EvidenceProfile != "" || candidate.Title != "" || candidate.Summary != "" || candidate.StatementSourcePath != "" || candidate.ClaimLimit != "" ||
				candidate.ResultOverlayManifestSHA256 != "" || candidate.OverlayRecordSHA256 != "" {
				return fmt.Errorf("researchctl: base graph candidate %q carries unbound overlay metadata", candidate.CaseID)
			}
		} else if candidate.RecordKind != "LONG_FORM_LEAN_RESULT_REFERENCE" || candidate.EvidenceProfile != "COLLATZ_M20_COMPOSITION_V1" || strings.TrimSpace(candidate.Title) == "" ||
			len(candidate.Title) > 512 || strings.TrimSpace(candidate.Summary) == "" || len(candidate.Summary) > 2048 ||
			!isCaseRootRelativePath(candidate.StatementSourcePath) || strings.TrimSpace(candidate.ClaimLimit) == "" ||
			len(candidate.ClaimLimit) > 2048 || !validSHA256(candidate.ResultOverlayManifestSHA256) ||
			candidate.ResultOverlayManifestSHA256 != receipt.ResultOverlayManifestSHA256 || !validSHA256(candidate.OverlayRecordSHA256) {
			return fmt.Errorf("researchctl: long-form result candidate %q lacks its pinned overlay reference or claim limit", candidate.CaseID)
		}
		if _, exists := seen[candidate.CaseID]; exists {
			return errors.New("researchctl: related suggestion receipt repeats a candidate case ID")
		}
		seen[candidate.CaseID] = struct{}{}
		for _, sourceHash := range candidate.SourceHashes {
			if !validSHA256(sourceHash) {
				return fmt.Errorf("researchctl: related suggestion candidate %q has an invalid source hash", candidate.CaseID)
			}
		}
		for _, identifier := range candidate.MatchedIdentifiers {
			if strings.TrimSpace(identifier) != identifier || utf8.RuneCountInString(identifier) < 2 {
				return fmt.Errorf("researchctl: related suggestion candidate %q has an invalid matched identifier", candidate.CaseID)
			}
		}
		if i > 0 && relatedSuggestionRanksBefore(candidate, receipt.Candidates[i-1]) {
			return errors.New("researchctl: related suggestion candidates are not in deterministic rank order")
		}
	}
	return nil
}

func relatedSuggestionCaseIDs(candidates []RelatedKnowledgeSuggestionCandidate) []string {
	ids := make([]string, 0, len(candidates))
	for _, candidate := range candidates {
		ids = append(ids, candidate.CaseID)
	}
	return ids
}

func supportedRelatedSuggestionMethod(method string) bool {
	return method == relatedSuggestionMethod || method == relatedSuggestionMethodLegacy
}

func relatedSuggestionRanksBefore(left, right RelatedKnowledgeSuggestionCandidate) bool {
	if left.WeightedOverlapScore != right.WeightedOverlapScore {
		return left.WeightedOverlapScore > right.WeightedOverlapScore
	}
	if left.CaseID != right.CaseID {
		return left.CaseID < right.CaseID
	}
	return left.StatementSHA256 < right.StatementSHA256
}

func leanIdentifierTokens(statement string) []string {
	statement = stripLeanDeclarationName(statement)
	tokens := make(map[string]struct{})
	var token strings.Builder
	hasLetter := false
	flush := func() {
		if token.Len() == 0 {
			return
		}
		value := strings.ToLower(token.String())
		if hasLetter {
			for _, part := range strings.Split(value, "_") {
				if utf8.RuneCountInString(part) > 1 && !isRelatedSuggestionStopWord(part) {
					tokens[part] = struct{}{}
				}
			}
		}
		token.Reset()
		hasLetter = false
	}
	for _, r := range statement {
		if alias := leanNotationAlias(r); alias != "" {
			flush()
			if !isRelatedSuggestionStopWord(alias) {
				tokens[alias] = struct{}{}
			}
			continue
		}
		if unicode.IsLetter(r) || unicode.IsDigit(r) || r == '\'' {
			token.WriteRune(r)
			if unicode.IsLetter(r) {
				hasLetter = true
			}
			continue
		}
		flush()
	}
	flush()
	result := make([]string, 0, len(tokens))
	for value := range tokens {
		result = append(result, value)
	}
	sort.Strings(result)
	return result
}

func leanNotationAlias(r rune) string {
	switch r {
	case '≤':
		return "le"
	case '<':
		return "lt"
	case '∣':
		return "dvd"
	case '^', '²', '³':
		return "pow"
	case '+':
		return "add"
	case '-', '−':
		return "sub"
	case '*', '×':
		return "mul"
	case '=', '＝':
		return "eq"
	case '≠':
		return "ne"
	case '∧':
		return "and"
	case '∨':
		return "or"
	case '↔':
		return "iff"
	case '∈':
		return "mem"
	case '⊆':
		return "subset"
	default:
		return ""
	}
}

func stripLeanDeclarationName(statement string) string {
	trimmed := strings.TrimSpace(statement)
	for _, keyword := range []string{"theorem", "lemma"} {
		if !strings.HasPrefix(trimmed, keyword) || len(trimmed) == len(keyword) || !unicode.IsSpace(rune(trimmed[len(keyword)])) {
			continue
		}
		rest := strings.TrimSpace(trimmed[len(keyword):])
		for index, r := range rest {
			if unicode.IsSpace(r) || r == ':' {
				return strings.TrimSpace(rest[index:])
			}
		}
		return ""
	}
	return trimmed
}

func isRelatedSuggestionStopWord(token string) bool {
	switch token {
	case "theorem", "lemma", "forall", "exists", "fun", "let", "in", "if", "then", "else", "and", "or", "not", "nat", "int", "real", "bool", "implication",
		"true", "false", "prop", "type", "by", "have", "show", "exact", "apply", "intro", "intros", "cases",
		"rcases", "constructor", "left", "right", "simp", "simpa", "rw":
		return true
	default:
		return false
	}
}
