// Package researchctl provides the local evidence-state core for bounded
// MathCase research runs. It makes no provider calls and cannot change M4.
package researchctl

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"sort"
	"strings"
	"time"

	"github.com/DarthCeltic/MathCase/internal/state"
)

// SchemaVersion is the current immutable evidence record format. Versions 1
// and 2 remain readable as historical evidence but cannot be extended.
const SchemaVersion = "mathcase-research-evidence-v3"

const legacySchemaVersionV1 = "mathcase-research-evidence-v1"
const legacySchemaVersionV2 = "mathcase-research-evidence-v2"
const AttemptAuthorizationSchemaVersion = "mathcase-attempt-authorization-v1"
const KnowledgeSearchReceiptSchemaVersion = "mathcase-knowledge-search-receipt-v1"
const GraphScopePublic = "PUBLIC_SAFE_PARTIAL_SLICE"
const GraphScopeOwnerLocal = "OWNER_LOCAL_ONLY"
const maxEventCount = 100_000
const maxAuthorizationPacketBytes = 64 << 10
const maxKnowledgeSearchReceiptBytes = 64 << 10
const maxKnowledgeSearchMatches = 64
const maxAuthorizationAge = 15 * time.Minute

// EventKind identifies an immutable case-history transition.
type EventKind string

const (
	EventCaseCreated       EventKind = "CASE_CREATED"
	EventM0Reviewed        EventKind = "M0_REVIEWED"
	EventKnowledgeSearched EventKind = "KNOWLEDGE_SEARCHED"
	EventPaused            EventKind = "PAUSED"
	EventResumed           EventKind = "RESUMED"
	EventAttemptStarted    EventKind = "ATTEMPT_STARTED"
	EventAttemptFinished   EventKind = "ATTEMPT_FINISHED"
	EventCandidateAttached EventKind = "CANDIDATE_ATTACHED"
)

// ReviewDecision is the owner's decision for one exact statement packet.
type ReviewDecision string

const (
	ReviewYes ReviewDecision = "YES"
	ReviewNo  ReviewDecision = "NO"
)

// AttemptOutcome records the one terminal result for a started proof attempt.
type AttemptOutcome string

const (
	AttemptPass      AttemptOutcome = "PASS"
	AttemptFail      AttemptOutcome = "FAIL"
	AttemptTimeout   AttemptOutcome = "TIMEOUT"
	AttemptBlocked   AttemptOutcome = "BLOCKED"
	AttemptCancelled AttemptOutcome = "CANCELLED"
)

// CaseBinding pins the statement and catalog snapshot before any run begins.
type CaseBinding struct {
	ProblemID             string `json:"problem_id"`
	StatementSHA256       string `json:"statement_sha256"`
	LeanStatementSHA256   string `json:"lean_statement_sha256,omitempty"`
	CatalogSnapshotSHA256 string `json:"catalog_snapshot_sha256"`
}

// KnowledgeSearchResult preserves the exact, bounded local search result and
// receipt so later readers can replay its bindings without trusting a hash-only
// summary.
type KnowledgeSearchResult struct {
	GraphScope                          string
	GraphManifestSHA256                 string
	GraphIndexSHA256                    string
	ResultSetSHA256                     string
	SearchReceiptSHA256                 string
	SearchReceipt                       []byte
	MatchedCaseIDs                      []string
	MatchCount                          int
	StatementHashCorrectionCount        int
	SourceBuildReportSHA256             string
	SourceIndexSHA256                   string
	SourceAttemptsSHA256                string
	GraphContextSHA256                  string
	GraphContext                        []byte
	NormalizerScriptSHA256              string
	NormalizerBindingStatus             string
	LongFormResultOverlayManifestSHA256 string
	LongFormResultOverlayRecordsSHA256  string
}

// KnowledgeSearchReceipt is the exact machine-readable evidence envelope
// stored inside each KNOWLEDGE_SEARCHED event.
type KnowledgeSearchReceipt struct {
	SchemaVersion                       string   `json:"schema_version"`
	GraphScope                          string   `json:"graph_scope"`
	ProblemID                           string   `json:"problem_id"`
	StatementSHA256                     string   `json:"statement_sha256"`
	LeanStatementSHA256                 string   `json:"lean_statement_sha256"`
	CatalogSnapshotSHA256               string   `json:"catalog_snapshot_sha256"`
	GraphManifestSHA256                 string   `json:"graph_manifest_sha256"`
	GraphIndexSHA256                    string   `json:"graph_index_sha256"`
	ResultSetSHA256                     string   `json:"result_set_sha256"`
	MatchedCaseIDs                      []string `json:"matched_case_ids"`
	MatchCount                          int      `json:"match_count"`
	StatementHashCorrectionCount        int      `json:"statement_hash_correction_count"`
	SourceBuildReportSHA256             string   `json:"source_build_report_sha256,omitempty"`
	SourceIndexSHA256                   string   `json:"source_index_sha256,omitempty"`
	SourceAttemptsSHA256                string   `json:"source_attempts_sha256,omitempty"`
	LongFormResultOverlayManifestSHA256 string   `json:"long_form_result_overlay_manifest_sha256,omitempty"`
	LongFormResultOverlayRecordsSHA256  string   `json:"long_form_result_overlay_records_sha256,omitempty"`
}

// KnowledgeGraph is the local retrieval boundary consumed before a proof
// attempt. Implementations should adapt MathCase's checked-result index.
type KnowledgeGraph interface {
	Search(context.Context, CaseBinding) (KnowledgeSearchResult, error)
}

func (b CaseBinding) Validate() error {
	if err := state.ValidateIdentifier("research problem ID", b.ProblemID); err != nil {
		return err
	}
	if !validSHA256(b.StatementSHA256) || !validSHA256(b.CatalogSnapshotSHA256) {
		return errors.New("researchctl: statement and catalog snapshot must be canonical SHA-256 digests")
	}
	if b.LeanStatementSHA256 != "" && !validSHA256(b.LeanStatementSHA256) {
		return errors.New("researchctl: Lean statement digest must be canonical SHA-256 when present")
	}
	return nil
}

// CaseID is stable for one exact problem, statement, and catalog snapshot.
func (b CaseBinding) CaseID() (string, error) {
	if err := b.Validate(); err != nil {
		return "", err
	}
	input := "mathcase-research-case-v1\x00" + b.ProblemID + "\x00" + b.StatementSHA256 + "\x00" + b.CatalogSnapshotSHA256
	digest := sha256.Sum256([]byte(input))
	return "mc-" + hex.EncodeToString(digest[:]), nil
}

// Event is one hash-chained evidence transition. Its payload is strictly
// decoded according to Kind when the history is reopened.
type Event struct {
	SchemaVersion     string          `json:"schema_version"`
	CaseID            string          `json:"case_id"`
	Sequence          uint64          `json:"sequence"`
	Kind              EventKind       `json:"kind"`
	AtUTC             time.Time       `json:"at_utc"`
	PreviousEventHash string          `json:"previous_event_sha256,omitempty"`
	Payload           json.RawMessage `json:"payload"`
	EventHash         string          `json:"event_sha256"`
}

// Record is a complete immutable view of one case's append-only event chain.
type Record struct {
	SchemaVersion string      `json:"schema_version"`
	CaseID        string      `json:"case_id"`
	Binding       CaseBinding `json:"binding"`
	Events        []Event     `json:"events"`
}

// Status keeps review, attempt, evidence, and M4 states independent.
type Status struct {
	Lifecycle        string `json:"lifecycle"`
	M0               string `json:"m0_status"`
	AttemptAuth      string `json:"attempt_authorization_status"`
	ProofAttempt     string `json:"proof_attempt_status"`
	Evidence         string `json:"evidence_status"`
	M4               string `json:"m4_status"`
	AttemptsStarted  int    `json:"attempts_started"`
	FailuresRecorded int    `json:"failures_recorded"`
}

// AttemptAuthorizationPacket is an owner-authored, exact-target permission
// for one bounded attempt. It is a recorded assertion, not a digital signature.
type AttemptAuthorizationPacket struct {
	SchemaVersion              string    `json:"schema_version"`
	Status                     string    `json:"status"`
	CaseID                     string    `json:"case_id"`
	AttemptID                  string    `json:"attempt_id"`
	ProblemID                  string    `json:"problem_id"`
	StatementSHA256            string    `json:"statement_sha256"`
	CatalogSnapshotSHA256      string    `json:"catalog_snapshot_sha256"`
	KnowledgeSearchEventSHA256 string    `json:"knowledge_search_event_sha256"`
	AuthorizedBy               string    `json:"authorized_by"`
	AuthorizedAtUTC            time.Time `json:"authorized_at_utc"`
	MaximumAttempts            int       `json:"maximum_attempts"`
}

type createdPayload struct {
	Binding CaseBinding `json:"binding"`
}

type m0Payload struct {
	Decision              ReviewDecision `json:"decision"`
	ReviewerID            string         `json:"reviewer_id"`
	ReviewPacketSHA256    string         `json:"review_packet_sha256"`
	StatementSHA256       string         `json:"statement_sha256"`
	CatalogSnapshotSHA256 string         `json:"catalog_snapshot_sha256"`
}

type searchPayload struct {
	QuerySHA256                  string `json:"query_sha256"`
	GraphScope                   string `json:"graph_scope"`
	GraphIndexSHA256             string `json:"graph_index_sha256"`
	ResultSetSHA256              string `json:"result_set_sha256"`
	SearchReceiptSHA256          string `json:"search_receipt_sha256"`
	SearchReceiptBase64          string `json:"search_receipt_base64"`
	MatchCount                   int    `json:"match_count"`
	StatementHashCorrectionCount int    `json:"statement_hash_correction_count"`
	GraphContextSHA256           string `json:"graph_context_sha256,omitempty"`
	GraphContextBase64           string `json:"graph_context_base64,omitempty"`
	NormalizerScriptSHA256       string `json:"normalizer_script_sha256,omitempty"`
	NormalizerBindingStatus      string `json:"normalizer_binding_status,omitempty"`
}

type reasonPayload struct {
	Reason string `json:"reason"`
}

type attemptStartedPayload struct {
	AttemptID                 string `json:"attempt_id"`
	SearchEventSHA256         string `json:"search_event_sha256"`
	AuthorizationPacketBase64 string `json:"authorization_packet_base64"`
	AuthorizationPacketSHA256 string `json:"authorization_packet_sha256"`
}

type attemptFinishedPayload struct {
	AttemptID            string         `json:"attempt_id"`
	Outcome              AttemptOutcome `json:"outcome"`
	ReceiptSHA256        string         `json:"receipt_sha256,omitempty"`
	FailureReceiptSHA256 string         `json:"failure_receipt_sha256,omitempty"`
}

type candidatePayload struct {
	AttemptID       string `json:"attempt_id"`
	ReceiptSHA256   string `json:"receipt_sha256"`
	CandidateSHA256 string `json:"candidate_sha256"`
}

type replayState struct {
	status        Status
	m0Decision    ReviewDecision
	activeAttempt string
	attempts      map[string]AttemptOutcome
	passReceipts  map[string]string
	searches      map[string]time.Time
	usedSearches  map[string]bool
	attached      map[string]bool
	m0ReviewedAt  time.Time
}

// NewRecord creates an unassessed case with one hash-bound creation event.
func NewRecord(binding CaseBinding, at time.Time) (Record, error) {
	caseID, err := binding.CaseID()
	if err != nil {
		return Record{}, err
	}
	if at.IsZero() {
		return Record{}, errors.New("researchctl: case creation time is required")
	}
	event, err := makeEvent(caseID, 1, EventCaseCreated, at, "", createdPayload{Binding: binding})
	if err != nil {
		return Record{}, err
	}
	record := Record{SchemaVersion: SchemaVersion, CaseID: caseID, Binding: binding, Events: []Event{event}}
	if err := record.Validate(); err != nil {
		return Record{}, err
	}
	return record, nil
}

// Validate checks the complete event sequence, hash chain, and transitions.
func (r Record) Validate() error {
	if !supportedEvidenceSchema(r.SchemaVersion) {
		return errors.New("researchctl: unsupported record schema")
	}
	caseID, err := r.Binding.CaseID()
	if err != nil {
		return err
	}
	if r.CaseID != caseID || len(r.Events) == 0 || len(r.Events) > maxEventCount {
		return errors.New("researchctl: record identity or event history is invalid")
	}
	_, err = replay(r)
	return err
}

// Status derives the current view by replaying the immutable history.
func (r Record) Status() (Status, error) {
	caseID, err := r.Binding.CaseID()
	if err != nil {
		return Status{}, err
	}
	if !supportedEvidenceSchema(r.SchemaVersion) || r.CaseID != caseID || len(r.Events) == 0 || len(r.Events) > maxEventCount {
		return Status{}, errors.New("researchctl: record identity or event history is invalid")
	}
	state, err := replay(r)
	if err != nil {
		return Status{}, err
	}
	return state.status, nil
}

// ReviewM0 appends a human statement review bound to the exact packet and
// catalog snapshot recorded by this case.
func (r Record) ReviewM0(decision ReviewDecision, reviewerID, packetSHA256 string, at time.Time) (Record, error) {
	payload := m0Payload{
		Decision: decision, ReviewerID: reviewerID, ReviewPacketSHA256: packetSHA256,
		StatementSHA256: r.Binding.StatementSHA256, CatalogSnapshotSHA256: r.Binding.CatalogSnapshotSHA256,
	}
	return r.append(EventM0Reviewed, payload, at)
}

// recordKnowledgeSearch stores exact receipt bytes and the exact matched IDs
// beside their hashes. It is intentionally private so callers cannot record a
// hash-only claim in place of a graph query.
func (r Record) recordKnowledgeSearch(result KnowledgeSearchResult, at time.Time) (Record, string, error) {
	if err := validateKnowledgeSearchResult(r.Binding, result); err != nil {
		return Record{}, "", err
	}
	querySHA256 := sha256Hex([]byte(r.Binding.ProblemID + "\x00" + r.Binding.StatementSHA256 + "\x00" + r.Binding.CatalogSnapshotSHA256))
	payload := searchPayload{
		QuerySHA256: querySHA256, GraphScope: result.GraphScope, GraphIndexSHA256: result.GraphIndexSHA256,
		ResultSetSHA256: result.ResultSetSHA256, SearchReceiptSHA256: result.SearchReceiptSHA256,
		SearchReceiptBase64: base64.StdEncoding.EncodeToString(result.SearchReceipt),
		MatchCount:          result.MatchCount, StatementHashCorrectionCount: result.StatementHashCorrectionCount,
	}
	if len(result.GraphContext) != 0 || result.GraphContextSHA256 != "" {
		payload.GraphContextSHA256 = result.GraphContextSHA256
		payload.GraphContextBase64 = base64.StdEncoding.EncodeToString(result.GraphContext)
		payload.NormalizerScriptSHA256 = result.NormalizerScriptSHA256
		payload.NormalizerBindingStatus = result.NormalizerBindingStatus
	}
	next, err := r.append(EventKnowledgeSearched, payload, at)
	if err != nil {
		return Record{}, "", err
	}
	return next, next.Events[len(next.Events)-1].EventHash, nil
}

// SearchKnowledge queries the injected graph and records its exact result
// bindings before a proof attempt can begin.
func (r Record) SearchKnowledge(ctx context.Context, graph KnowledgeGraph, at time.Time) (Record, string, error) {
	if ctx == nil || graph == nil {
		return Record{}, "", errors.New("researchctl: context and local knowledge graph are required")
	}
	if err := ctx.Err(); err != nil {
		return Record{}, "", err
	}
	if err := r.Validate(); err != nil {
		return Record{}, "", err
	}
	result, err := graph.Search(ctx, r.Binding)
	if err != nil {
		return Record{}, "", fmt.Errorf("researchctl: local knowledge-graph search: %w", err)
	}
	if err := ctx.Err(); err != nil {
		return Record{}, "", err
	}
	return r.recordKnowledgeSearch(result, at)
}

func newKnowledgeSearchResult(
	binding CaseBinding,
	graphScope, manifestSHA256, indexSHA256 string,
	matchedCaseIDs []string,
	statementHashCorrectionCount int,
	sourceBuildReportSHA256, sourceIndexSHA256, sourceAttemptsSHA256 string,
) (KnowledgeSearchResult, error) {
	matchedCaseIDs = append([]string{}, matchedCaseIDs...)
	sort.Strings(matchedCaseIDs)
	resultSetBytes, err := json.Marshal(matchedCaseIDs)
	if err != nil {
		return KnowledgeSearchResult{}, fmt.Errorf("researchctl: encode exact graph match set: %w", err)
	}
	result := KnowledgeSearchResult{
		GraphScope: graphScope, GraphManifestSHA256: manifestSHA256, GraphIndexSHA256: indexSHA256,
		ResultSetSHA256: sha256Hex(resultSetBytes), MatchedCaseIDs: matchedCaseIDs,
		MatchCount: len(matchedCaseIDs), StatementHashCorrectionCount: statementHashCorrectionCount,
		SourceBuildReportSHA256: sourceBuildReportSHA256, SourceIndexSHA256: sourceIndexSHA256,
		SourceAttemptsSHA256: sourceAttemptsSHA256,
	}
	receipt := KnowledgeSearchReceipt{
		SchemaVersion: KnowledgeSearchReceiptSchemaVersion, GraphScope: result.GraphScope,
		ProblemID: binding.ProblemID, StatementSHA256: binding.StatementSHA256,
		LeanStatementSHA256: binding.LeanStatementSHA256, CatalogSnapshotSHA256: binding.CatalogSnapshotSHA256,
		GraphManifestSHA256: result.GraphManifestSHA256, GraphIndexSHA256: result.GraphIndexSHA256,
		ResultSetSHA256: result.ResultSetSHA256, MatchedCaseIDs: result.MatchedCaseIDs,
		MatchCount: result.MatchCount, StatementHashCorrectionCount: result.StatementHashCorrectionCount,
		SourceBuildReportSHA256: result.SourceBuildReportSHA256, SourceIndexSHA256: result.SourceIndexSHA256,
		SourceAttemptsSHA256: result.SourceAttemptsSHA256,
	}
	result.SearchReceipt, err = json.Marshal(receipt)
	if err != nil {
		return KnowledgeSearchResult{}, fmt.Errorf("researchctl: encode exact graph search receipt: %w", err)
	}
	result.SearchReceiptSHA256 = sha256Hex(result.SearchReceipt)
	if err := validateKnowledgeSearchResult(binding, result); err != nil {
		return KnowledgeSearchResult{}, err
	}
	return result, nil
}

func validateKnowledgeSearchResult(binding CaseBinding, result KnowledgeSearchResult) error {
	if err := binding.Validate(); err != nil {
		return err
	}
	if !validSHA256(binding.LeanStatementSHA256) {
		return errors.New("researchctl: exact graph lookup requires the Lean statement SHA-256")
	}
	if (result.GraphScope != GraphScopePublic && result.GraphScope != GraphScopeOwnerLocal) ||
		!validSHA256(result.GraphManifestSHA256) || !validSHA256(result.GraphIndexSHA256) ||
		!validSHA256(result.ResultSetSHA256) || !validSHA256(result.SearchReceiptSHA256) ||
		len(result.SearchReceipt) == 0 || len(result.SearchReceipt) > maxKnowledgeSearchReceiptBytes ||
		sha256Hex(result.SearchReceipt) != result.SearchReceiptSHA256 ||
		result.MatchCount != len(result.MatchedCaseIDs) || result.MatchCount < 0 || result.MatchCount > maxKnowledgeSearchMatches ||
		result.StatementHashCorrectionCount < 0 {
		return errors.New("researchctl: graph result or exact search receipt is outside its bounded contract")
	}
	if result.GraphScope == GraphScopePublic {
		if result.StatementHashCorrectionCount != 0 || result.SourceBuildReportSHA256 != "" || result.SourceIndexSHA256 != "" || result.SourceAttemptsSHA256 != "" ||
			result.LongFormResultOverlayManifestSHA256 != "" || result.LongFormResultOverlayRecordsSHA256 != "" {
			return errors.New("researchctl: public graph result contains owner-only normalization metadata")
		}
	} else if !validSHA256(result.SourceBuildReportSHA256) || !validSHA256(result.SourceIndexSHA256) || !validSHA256(result.SourceAttemptsSHA256) {
		return errors.New("researchctl: owner-local graph result lacks source graph bindings")
	}
	if (result.LongFormResultOverlayManifestSHA256 == "") != (result.LongFormResultOverlayRecordsSHA256 == "") ||
		(result.LongFormResultOverlayManifestSHA256 != "" &&
			(!validSHA256(result.LongFormResultOverlayManifestSHA256) || !validSHA256(result.LongFormResultOverlayRecordsSHA256))) {
		return errors.New("researchctl: graph result has an incomplete long-form result-overlay binding")
	}
	for index, caseID := range result.MatchedCaseIDs {
		if strings.TrimSpace(caseID) == "" || len(caseID) > 512 || (index > 0 && result.MatchedCaseIDs[index-1] >= caseID) {
			return errors.New("researchctl: graph result case IDs must be bounded, unique, and sorted")
		}
	}
	resultSetBytes, err := json.Marshal(result.MatchedCaseIDs)
	if err != nil || sha256Hex(resultSetBytes) != result.ResultSetSHA256 {
		return errors.New("researchctl: exact graph result-set digest does not match its case IDs")
	}
	var receipt KnowledgeSearchReceipt
	if err := decodeKnowledgeSearchReceipt(result.SearchReceipt, &receipt); err != nil {
		return err
	}
	if receipt.SchemaVersion != KnowledgeSearchReceiptSchemaVersion || receipt.GraphScope != result.GraphScope ||
		receipt.ProblemID != binding.ProblemID || receipt.StatementSHA256 != binding.StatementSHA256 ||
		receipt.LeanStatementSHA256 != binding.LeanStatementSHA256 || receipt.CatalogSnapshotSHA256 != binding.CatalogSnapshotSHA256 ||
		receipt.GraphManifestSHA256 != result.GraphManifestSHA256 || receipt.GraphIndexSHA256 != result.GraphIndexSHA256 ||
		receipt.ResultSetSHA256 != result.ResultSetSHA256 || receipt.MatchCount != result.MatchCount ||
		receipt.StatementHashCorrectionCount != result.StatementHashCorrectionCount ||
		receipt.SourceBuildReportSHA256 != result.SourceBuildReportSHA256 ||
		receipt.SourceIndexSHA256 != result.SourceIndexSHA256 || receipt.SourceAttemptsSHA256 != result.SourceAttemptsSHA256 ||
		receipt.LongFormResultOverlayManifestSHA256 != result.LongFormResultOverlayManifestSHA256 ||
		receipt.LongFormResultOverlayRecordsSHA256 != result.LongFormResultOverlayRecordsSHA256 ||
		!equalStringSlices(receipt.MatchedCaseIDs, result.MatchedCaseIDs) {
		return errors.New("researchctl: exact graph search receipt does not bind the case, graph, corrections, and matched IDs")
	}
	return validateKnowledgeGraphContext(binding, result)
}

func decodeKnowledgeSearchReceipt(data []byte, target *KnowledgeSearchReceipt) error {
	if _, err := uniqueJSONObject(data); err != nil {
		return fmt.Errorf("researchctl: graph search receipt is ambiguous: %w", err)
	}
	if err := decodePayload(data, target); err != nil {
		return fmt.Errorf("researchctl: graph search receipt: %w", err)
	}
	canonical, err := json.Marshal(target)
	if err != nil || !bytes.Equal(data, canonical) {
		return errors.New("researchctl: graph search receipt is not canonical JSON")
	}
	return nil
}

func supportedEvidenceSchema(version string) bool {
	return version == SchemaVersion || version == legacySchemaVersionV1 || version == legacySchemaVersionV2
}

func equalStringSlices(left, right []string) bool {
	if len(left) != len(right) {
		return false
	}
	for index := range left {
		if left[index] != right[index] {
			return false
		}
	}
	return true
}

// Pause appends a safe-boundary pause event.
func (r Record) Pause(reason string, at time.Time) (Record, error) {
	return r.append(EventPaused, reasonPayload{Reason: reason}, at)
}

// Resume appends an explicit resume event after a pause.
func (r Record) Resume(reason string, at time.Time) (Record, error) {
	return r.append(EventResumed, reasonPayload{Reason: reason}, at)
}

// StartAttempt records and validates the exact separate authorization packet
// in the same immutable event as attempt start. The packet bytes remain in the
// event so later readers can revalidate the permission and its case binding.
func (r Record) StartAttempt(attemptID, searchEventSHA256 string, authorizationPacket []byte, at time.Time) (Record, error) {
	if len(authorizationPacket) == 0 || len(authorizationPacket) > maxAuthorizationPacketBytes {
		return Record{}, fmt.Errorf("researchctl: attempt authorization packet must contain 1..%d bytes", maxAuthorizationPacketBytes)
	}
	packetCopy := append([]byte(nil), authorizationPacket...)
	return r.append(EventAttemptStarted, attemptStartedPayload{
		AttemptID: attemptID, SearchEventSHA256: searchEventSHA256,
		AuthorizationPacketBase64: base64.StdEncoding.EncodeToString(packetCopy),
		AuthorizationPacketSHA256: sha256Hex(packetCopy),
	}, at)
}

// FinishAttempt appends a proof receipt on pass or a preserved failure-receipt
// digest for every other terminal outcome.
func (r Record) FinishAttempt(attemptID string, outcome AttemptOutcome, receiptSHA256, failureReceiptSHA256 string, at time.Time) (Record, error) {
	return r.append(EventAttemptFinished, attemptFinishedPayload{
		AttemptID: attemptID, Outcome: outcome, ReceiptSHA256: receiptSHA256, FailureReceiptSHA256: failureReceiptSHA256,
	}, at)
}

// AttachCandidate records a candidate-only attachment to a passed receipt.
func (r Record) AttachCandidate(attemptID, receiptSHA256, candidateSHA256 string, at time.Time) (Record, error) {
	return r.append(EventCandidateAttached, candidatePayload{
		AttemptID: attemptID, ReceiptSHA256: receiptSHA256, CandidateSHA256: candidateSHA256,
	}, at)
}

func (r Record) append(kind EventKind, payload any, at time.Time) (Record, error) {
	if err := r.Validate(); err != nil {
		return Record{}, err
	}
	if r.SchemaVersion != SchemaVersion {
		return Record{}, errors.New("researchctl: legacy evidence records are read-only")
	}
	if at.IsZero() {
		return Record{}, errors.New("researchctl: event time is required")
	}
	previous := r.Events[len(r.Events)-1]
	body, err := json.Marshal(payload)
	if err != nil {
		return Record{}, fmt.Errorf("researchctl: encode event payload: %w", err)
	}
	event, err := makeEvent(r.CaseID, uint64(len(r.Events)+1), kind, at, previous.EventHash, json.RawMessage(body))
	if err != nil {
		return Record{}, err
	}
	next := Record{SchemaVersion: r.SchemaVersion, CaseID: r.CaseID, Binding: r.Binding, Events: append(append([]Event(nil), r.Events...), event)}
	if err := next.Validate(); err != nil {
		return Record{}, err
	}
	return next, nil
}

func replay(r Record) (replayState, error) {
	if !supportedEvidenceSchema(r.SchemaVersion) {
		return replayState{}, errors.New("researchctl: unsupported record schema")
	}
	authorizationStatus := "NOT_AUTHORIZED"
	if r.SchemaVersion == legacySchemaVersionV1 {
		authorizationStatus = "LEGACY_READ_ONLY"
	} else if r.SchemaVersion == legacySchemaVersionV2 {
		authorizationStatus = "LEGACY_READ_ONLY_HASH_ONLY_SEARCH"
	}
	current := replayState{
		status:   Status{Lifecycle: "ACTIVE", M0: "UNASSESSED", AttemptAuth: authorizationStatus, ProofAttempt: "NOT_ATTEMPTED", Evidence: "NONE", M4: "UNASSESSED"},
		attempts: map[string]AttemptOutcome{}, passReceipts: map[string]string{}, searches: map[string]time.Time{},
		usedSearches: map[string]bool{}, attached: map[string]bool{},
	}
	previousHash := ""
	var previousTime time.Time
	for index, event := range r.Events {
		if event.SchemaVersion != r.SchemaVersion || event.CaseID != r.CaseID || event.Sequence != uint64(index+1) {
			return replayState{}, fmt.Errorf("researchctl: event %d identity or sequence is invalid", index+1)
		}
		if event.AtUTC.IsZero() || event.AtUTC.Location() != time.UTC || (index > 0 && event.AtUTC.Before(previousTime)) {
			return replayState{}, fmt.Errorf("researchctl: event %d timestamp is invalid", index+1)
		}
		if event.PreviousEventHash != previousHash || event.EventHash != eventDigest(event) {
			return replayState{}, fmt.Errorf("researchctl: event %d hash chain is invalid", index+1)
		}
		if err := applyEvent(&current, r.Binding, r.SchemaVersion, event, index); err != nil {
			return replayState{}, fmt.Errorf("researchctl: event %d: %w", index+1, err)
		}
		previousHash = event.EventHash
		previousTime = event.AtUTC
	}
	return current, nil
}

func applyEvent(s *replayState, binding CaseBinding, recordSchema string, event Event, index int) error {
	switch event.Kind {
	case EventCaseCreated:
		var p createdPayload
		if index != 0 || decodePayload(event.Payload, &p) != nil || p.Binding != binding || event.PreviousEventHash != "" {
			return errors.New("invalid case creation event")
		}
	case EventM0Reviewed:
		var p m0Payload
		if err := decodePayload(event.Payload, &p); err != nil {
			return err
		}
		if s.status.M0 != "UNASSESSED" || s.status.AttemptsStarted != 0 ||
			(p.Decision != ReviewYes && p.Decision != ReviewNo) ||
			state.ValidateIdentifier("M0 reviewer ID", p.ReviewerID) != nil || !validSHA256(p.ReviewPacketSHA256) ||
			p.StatementSHA256 != binding.StatementSHA256 || p.CatalogSnapshotSHA256 != binding.CatalogSnapshotSHA256 {
			return errors.New("M0 review must be unique and bind the exact statement, catalog, packet, and reviewer")
		}
		s.m0Decision = p.Decision
		s.m0ReviewedAt = event.AtUTC
		s.status.M0 = string(p.Decision)
	case EventKnowledgeSearched:
		var p searchPayload
		if err := decodePayload(event.Payload, &p); err != nil {
			return err
		}
		expectedQuery := sha256Hex([]byte(binding.ProblemID + "\x00" + binding.StatementSHA256 + "\x00" + binding.CatalogSnapshotSHA256))
		if p.QuerySHA256 != expectedQuery || !validSHA256(p.GraphIndexSHA256) || !validSHA256(p.ResultSetSHA256) || !validSHA256(p.SearchReceiptSHA256) || p.MatchCount < 0 {
			return errors.New("knowledge search must bind the exact case query, graph index, results, and receipt")
		}
		if recordSchema != SchemaVersion {
			s.searches[event.EventHash] = event.AtUTC
			break
		}
		receiptBytes, err := base64.StdEncoding.Strict().DecodeString(p.SearchReceiptBase64)
		if err != nil || len(receiptBytes) == 0 || len(receiptBytes) > maxKnowledgeSearchReceiptBytes || sha256Hex(receiptBytes) != p.SearchReceiptSHA256 {
			return errors.New("knowledge search receipt bytes do not match their bounded SHA-256 binding")
		}
		var receipt KnowledgeSearchReceipt
		if err := decodeKnowledgeSearchReceipt(receiptBytes, &receipt); err != nil {
			return err
		}
		result := KnowledgeSearchResult{
			GraphScope: p.GraphScope, GraphManifestSHA256: receipt.GraphManifestSHA256,
			GraphIndexSHA256: p.GraphIndexSHA256, ResultSetSHA256: p.ResultSetSHA256,
			SearchReceiptSHA256: p.SearchReceiptSHA256, SearchReceipt: receiptBytes,
			MatchedCaseIDs: receipt.MatchedCaseIDs, MatchCount: p.MatchCount,
			StatementHashCorrectionCount: p.StatementHashCorrectionCount,
			SourceBuildReportSHA256:      receipt.SourceBuildReportSHA256, SourceIndexSHA256: receipt.SourceIndexSHA256,
			SourceAttemptsSHA256:                receipt.SourceAttemptsSHA256,
			LongFormResultOverlayManifestSHA256: receipt.LongFormResultOverlayManifestSHA256,
			LongFormResultOverlayRecordsSHA256:  receipt.LongFormResultOverlayRecordsSHA256,
			GraphContextSHA256:                  p.GraphContextSHA256,
			NormalizerScriptSHA256:              p.NormalizerScriptSHA256,
			NormalizerBindingStatus:             p.NormalizerBindingStatus,
		}
		if p.GraphContextBase64 != "" {
			graphContextBytes, err := base64.StdEncoding.Strict().DecodeString(p.GraphContextBase64)
			if err != nil {
				return errors.New("knowledge graph context receipt is not valid base64")
			}
			result.GraphContext = graphContextBytes
		}
		if err := validateKnowledgeSearchResult(binding, result); err != nil {
			return err
		}
		s.searches[event.EventHash] = event.AtUTC
	case EventPaused:
		var p reasonPayload
		if err := decodePayload(event.Payload, &p); err != nil {
			return err
		}
		if s.status.Lifecycle != "ACTIVE" || s.activeAttempt != "" || strings.TrimSpace(p.Reason) == "" || len(p.Reason) > 512 {
			return errors.New("pause requires an active case at an attempt boundary and a bounded reason")
		}
		s.status.Lifecycle = "PAUSED"
	case EventResumed:
		var p reasonPayload
		if err := decodePayload(event.Payload, &p); err != nil {
			return err
		}
		if s.status.Lifecycle != "PAUSED" || strings.TrimSpace(p.Reason) == "" || len(p.Reason) > 512 {
			return errors.New("resume requires a paused case and a bounded reason")
		}
		s.status.Lifecycle = "ACTIVE"
	case EventAttemptStarted:
		var p attemptStartedPayload
		if err := decodePayload(event.Payload, &p); err != nil {
			return err
		}
		if recordSchema == legacySchemaVersionV1 {
			if s.status.Lifecycle != "ACTIVE" || s.m0Decision != ReviewYes || s.activeAttempt != "" ||
				state.ValidateIdentifier("attempt ID", p.AttemptID) != nil || s.searches[p.SearchEventSHA256].IsZero() || s.usedSearches[p.SearchEventSHA256] {
				return errors.New("legacy attempt requires active case, exact M0 YES, and one unused hash-bound graph search")
			}
			s.status.AttemptAuth = "LEGACY_UNBOUND"
		} else {
			searchAt := s.searches[p.SearchEventSHA256]
			if s.status.Lifecycle != "ACTIVE" || s.m0Decision != ReviewYes || s.activeAttempt != "" ||
				state.ValidateIdentifier("attempt ID", p.AttemptID) != nil || searchAt.IsZero() || s.usedSearches[p.SearchEventSHA256] ||
				!validSHA256(p.AuthorizationPacketSHA256) || p.AuthorizationPacketBase64 == "" {
				return errors.New("attempt requires active case, exact M0 YES, an unused graph search, and a hash-bound authorization packet")
			}
			authorizationBytes, err := base64.StdEncoding.Strict().DecodeString(p.AuthorizationPacketBase64)
			if err != nil || len(authorizationBytes) == 0 || len(authorizationBytes) > maxAuthorizationPacketBytes ||
				sha256Hex(authorizationBytes) != p.AuthorizationPacketSHA256 {
				return errors.New("attempt authorization packet bytes do not match their bounded SHA-256 binding")
			}
			var authorization AttemptAuthorizationPacket
			if err := decodeAttemptAuthorization(authorizationBytes, &authorization); err != nil {
				return fmt.Errorf("attempt authorization packet: %w", err)
			}
			caseID, err := binding.CaseID()
			if err != nil {
				return err
			}
			if authorization.SchemaVersion != AttemptAuthorizationSchemaVersion || authorization.Status != "AUTHORIZED_FOR_ONE_ATTEMPT" ||
				authorization.CaseID != caseID || authorization.AttemptID != p.AttemptID ||
				authorization.ProblemID != binding.ProblemID || authorization.StatementSHA256 != binding.StatementSHA256 ||
				authorization.CatalogSnapshotSHA256 != binding.CatalogSnapshotSHA256 ||
				authorization.KnowledgeSearchEventSHA256 != p.SearchEventSHA256 ||
				state.ValidateIdentifier("attempt authorizer ID", authorization.AuthorizedBy) != nil ||
				authorization.AuthorizedAtUTC.IsZero() || authorization.AuthorizedAtUTC.Location() != time.UTC ||
				!authorization.AuthorizedAtUTC.After(s.m0ReviewedAt) || !authorization.AuthorizedAtUTC.After(searchAt) || authorization.AuthorizedAtUTC.After(event.AtUTC) ||
				event.AtUTC.Sub(authorization.AuthorizedAtUTC) > maxAuthorizationAge || authorization.MaximumAttempts != 1 {
				return errors.New("attempt authorization must bind this case, exact statement, catalog, search, a fresh post-review UTC time, and one attempt")
			}
			s.status.AttemptAuth = "AUTHORIZED_AND_CONSUMED"
		}
		for existing := range s.attempts {
			if existing == p.AttemptID {
				return errors.New("attempt ID is already present in this case history")
			}
		}
		s.activeAttempt = p.AttemptID
		s.attempts[p.AttemptID] = "RUNNING"
		s.usedSearches[p.SearchEventSHA256] = true
		s.status.AttemptsStarted++
		s.status.ProofAttempt = "RUNNING"
	case EventAttemptFinished:
		var p attemptFinishedPayload
		if err := decodePayload(event.Payload, &p); err != nil {
			return err
		}
		if s.activeAttempt == "" || p.AttemptID != s.activeAttempt {
			return errors.New("attempt result does not match the active attempt")
		}
		if p.Outcome == AttemptPass {
			if !validSHA256(p.ReceiptSHA256) || p.FailureReceiptSHA256 != "" {
				return errors.New("passing attempt requires a proof receipt and cannot carry a failure receipt")
			}
			s.passReceipts[p.AttemptID] = p.ReceiptSHA256
		} else if p.Outcome == AttemptFail || p.Outcome == AttemptTimeout || p.Outcome == AttemptBlocked || p.Outcome == AttemptCancelled {
			if !validSHA256(p.FailureReceiptSHA256) || p.ReceiptSHA256 != "" {
				return errors.New("non-passing attempt requires a preserved failure receipt")
			}
			s.status.FailuresRecorded++
		} else {
			return errors.New("unknown attempt outcome")
		}
		s.attempts[p.AttemptID] = p.Outcome
		s.status.ProofAttempt = string(p.Outcome)
		s.activeAttempt = ""
	case EventCandidateAttached:
		var p candidatePayload
		if err := decodePayload(event.Payload, &p); err != nil {
			return err
		}
		if state.ValidateIdentifier("candidate attempt ID", p.AttemptID) != nil || s.passReceipts[p.AttemptID] != p.ReceiptSHA256 ||
			!validSHA256(p.CandidateSHA256) || s.attached[p.AttemptID] {
			return errors.New("candidate attachment requires a matching passed receipt and an unattached candidate")
		}
		s.attached[p.AttemptID] = true
		s.status.Evidence = "CANDIDATE_ATTACHED"
	default:
		return fmt.Errorf("unknown event kind %q", event.Kind)
	}
	// M4 has no event in this controller schema and therefore stays unassessed.
	s.status.M4 = "UNASSESSED"
	return nil
}

func makeEvent(caseID string, sequence uint64, kind EventKind, at time.Time, previous string, payload any) (Event, error) {
	if at.IsZero() {
		return Event{}, errors.New("researchctl: event time is required")
	}
	body, err := json.Marshal(payload)
	if err != nil {
		return Event{}, err
	}
	event := Event{SchemaVersion: SchemaVersion, CaseID: caseID, Sequence: sequence, Kind: kind, AtUTC: at.UTC(), PreviousEventHash: previous, Payload: body}
	event.EventHash = eventDigest(event)
	return event, nil
}

func eventDigest(event Event) string {
	event.EventHash = ""
	body, _ := json.Marshal(event)
	return sha256Hex(body)
}

func decodePayload(data []byte, target any) error {
	decoder := json.NewDecoder(bytes.NewReader(data))
	decoder.DisallowUnknownFields()
	if err := decoder.Decode(target); err != nil {
		return fmt.Errorf("invalid event payload: %w", err)
	}
	if err := decoder.Decode(new(any)); !errors.Is(err, io.EOF) {
		return errors.New("event payload has trailing JSON")
	}
	return nil
}

func decodeAttemptAuthorization(data []byte, target *AttemptAuthorizationPacket) error {
	decoder := json.NewDecoder(bytes.NewReader(data))
	token, err := decoder.Token()
	if err != nil {
		return fmt.Errorf("invalid authorization packet: %w", err)
	}
	delim, ok := token.(json.Delim)
	if !ok || delim != '{' {
		return errors.New("invalid authorization packet: expected a JSON object")
	}
	seen := make(map[string]struct{}, 12)
	fields := make(map[string]json.RawMessage, 12)
	for decoder.More() {
		token, err := decoder.Token()
		if err != nil {
			return fmt.Errorf("invalid authorization packet key: %w", err)
		}
		key, ok := token.(string)
		if !ok {
			return errors.New("invalid authorization packet: object key is not a string")
		}
		if _, exists := seen[key]; exists {
			return fmt.Errorf("invalid authorization packet: duplicate field %q", key)
		}
		seen[key] = struct{}{}
		var value json.RawMessage
		if err := decoder.Decode(&value); err != nil {
			return fmt.Errorf("invalid authorization packet field %q: %w", key, err)
		}
		fields[key] = value
	}
	if _, err := decoder.Token(); err != nil {
		return fmt.Errorf("invalid authorization packet object: %w", err)
	}
	if err := decodePayload(data, target); err != nil {
		return err
	}
	var timestamp string
	if err := json.Unmarshal(fields["authorized_at_utc"], &timestamp); err != nil ||
		timestamp != target.AuthorizedAtUTC.UTC().Format(time.RFC3339Nano) {
		return errors.New("invalid authorization packet: authorized_at_utc must use canonical UTC Z format")
	}
	return nil
}

func validSHA256(value string) bool {
	if len(value) != 64 || strings.ToLower(value) != value {
		return false
	}
	decoded, err := hex.DecodeString(value)
	return err == nil && len(decoded) == sha256.Size
}

func sha256Hex(value []byte) string {
	digest := sha256.Sum256(value)
	return hex.EncodeToString(digest[:])
}
