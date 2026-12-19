package researchctl

import (
	"context"
	"encoding/base64"
	"encoding/json"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

func testBinding() CaseBinding {
	return CaseBinding{ProblemID: "problem-prime-square", StatementSHA256: testDigest('1'), LeanStatementSHA256: testDigest('3'), CatalogSnapshotSHA256: testDigest('2')}
}

func testDigest(char byte) string { return strings.Repeat(string(char), 64) }

func testTime(second int) time.Time { return time.Date(2026, 11, 14, 16, 0, second, 0, time.UTC) }

func testKnowledgeSearch(t *testing.T, binding CaseBinding, graphIndexSHA256, graphManifestSHA256 string, matches []string) KnowledgeSearchResult {
	t.Helper()
	result, err := newKnowledgeSearchResult(binding, GraphScopePublic, graphManifestSHA256, graphIndexSHA256, matches, 0, "", "", "")
	if err != nil {
		t.Fatal(err)
	}
	return result
}

func testAuthorizationPacket(t *testing.T, record Record, attemptID, searchEventSHA256 string, authorizedAt time.Time) []byte {
	t.Helper()
	packet := AttemptAuthorizationPacket{
		SchemaVersion: AttemptAuthorizationSchemaVersion, Status: "AUTHORIZED_FOR_ONE_ATTEMPT",
		CaseID: record.CaseID, AttemptID: attemptID, ProblemID: record.Binding.ProblemID,
		StatementSHA256: record.Binding.StatementSHA256, CatalogSnapshotSHA256: record.Binding.CatalogSnapshotSHA256,
		KnowledgeSearchEventSHA256: searchEventSHA256, AuthorizedBy: "human-reviewer",
		AuthorizedAtUTC: authorizedAt, MaximumAttempts: 1,
	}
	encoded, err := json.MarshalIndent(packet, "", "  ")
	if err != nil {
		t.Fatal(err)
	}
	return append(encoded, '\n')
}

type fixedGraph struct{ got CaseBinding }

func (g *fixedGraph) Search(_ context.Context, binding CaseBinding) (KnowledgeSearchResult, error) {
	g.got = binding
	return newKnowledgeSearchResult(binding, GraphScopePublic, testDigest('6'), testDigest('4'), []string{"prior:a", "prior:b", "prior:c"}, 0, "", "", "")
}

func appendStored(t *testing.T, store *Store, record Record) Record {
	t.Helper()
	updated, receipt, err := store.Append(context.Background(), record)
	if err != nil {
		t.Fatalf("append event: %v", err)
	}
	if receipt.EventSHA256 != updated.Events[len(updated.Events)-1].EventHash || receipt.Size == 0 {
		t.Fatal("append receipt does not bind the committed event")
	}
	reopened, err := store.Get(context.Background(), updated.CaseID)
	if err != nil {
		t.Fatalf("reopen event history: %v", err)
	}
	if len(reopened.Events) != len(updated.Events) {
		t.Fatalf("reopened %d events, want %d", len(reopened.Events), len(updated.Events))
	}
	return reopened
}

func TestEvidenceLedgerRequiresReviewAndExactLibrarySearchThenPreservesFailure(t *testing.T) {
	store, err := NewStore(filepath.Join(t.TempDir(), "evidence"))
	if err != nil {
		t.Fatal(err)
	}
	record, _, err := store.Create(context.Background(), testBinding(), testTime(0))
	if err != nil {
		t.Fatal(err)
	}
	if _, err := record.StartAttempt("attempt-1", testDigest('a'), nil, testTime(1)); err == nil {
		t.Fatal("attempt started without M0 and a knowledge search")
	}
	reviewed, err := record.ReviewM0(ReviewYes, "human-reviewer", testDigest('3'), testTime(1))
	if err != nil {
		t.Fatal(err)
	}
	record = appendStored(t, store, reviewed)
	searched, searchHash, err := record.recordKnowledgeSearch(testKnowledgeSearch(t, record.Binding, testDigest('4'), testDigest('6'), []string{"prior:known-a", "prior:known-b"}), testTime(2))
	if err != nil {
		t.Fatal(err)
	}
	record = appendStored(t, store, searched)
	var searchEvent searchPayload
	if err := json.Unmarshal(record.Events[len(record.Events)-1].Payload, &searchEvent); err != nil {
		t.Fatal(err)
	}
	searchReceiptBytes, err := base64.StdEncoding.Strict().DecodeString(searchEvent.SearchReceiptBase64)
	if err != nil || sha256Hex(searchReceiptBytes) != searchEvent.SearchReceiptSHA256 {
		t.Fatalf("search receipt bytes were not preserved exactly: err=%v", err)
	}
	var storedSearchReceipt KnowledgeSearchReceipt
	if err := decodeKnowledgeSearchReceipt(searchReceiptBytes, &storedSearchReceipt); err != nil ||
		!equalStringSlices(storedSearchReceipt.MatchedCaseIDs, []string{"prior:known-a", "prior:known-b"}) {
		t.Fatalf("stored search receipt = %+v, err=%v; want exact matched case IDs", storedSearchReceipt, err)
	}
	if _, err := record.StartAttempt("attempt-1", searchHash, nil, testTime(3)); err == nil {
		t.Fatal("attempt started without a separate authorization packet")
	}
	authorization := testAuthorizationPacket(t, record, "attempt-1", searchHash, testTime(2).Add(time.Second))
	started, err := record.StartAttempt("attempt-1", searchHash, authorization, testTime(3))
	if err != nil {
		t.Fatal(err)
	}
	record = appendStored(t, store, started)
	failed, err := record.FinishAttempt("attempt-1", AttemptFail, "", testDigest('7'), testTime(4))
	if err != nil {
		t.Fatal(err)
	}
	record = appendStored(t, store, failed)
	status, err := record.Status()
	if err != nil || status.FailuresRecorded != 1 || status.ProofAttempt != string(AttemptFail) {
		t.Fatalf("failure was not preserved separately: status=%+v err=%v", status, err)
	}
	searched2, searchHash2, err := record.recordKnowledgeSearch(testKnowledgeSearch(t, record.Binding, testDigest('8'), testDigest('a'), []string{"prior:known-next"}), testTime(5))
	if err != nil {
		t.Fatal(err)
	}
	record = appendStored(t, store, searched2)
	authorization2 := testAuthorizationPacket(t, record, "attempt-2", searchHash2, testTime(5).Add(time.Second))
	started2, err := record.StartAttempt("attempt-2", searchHash2, authorization2, testTime(6))
	if err != nil {
		t.Fatal(err)
	}
	record = appendStored(t, store, started2)
	passed, err := record.FinishAttempt("attempt-2", AttemptPass, testDigest('b'), "", testTime(7))
	if err != nil {
		t.Fatal(err)
	}
	record = appendStored(t, store, passed)
	attached, err := record.AttachCandidate("attempt-2", testDigest('b'), testDigest('c'), testTime(8))
	if err != nil {
		t.Fatal(err)
	}
	record = appendStored(t, store, attached)
	status, err = record.Status()
	if err != nil {
		t.Fatal(err)
	}
	if status.M0 != "YES" || status.ProofAttempt != "PASS" || status.Evidence != "CANDIDATE_ATTACHED" ||
		status.M4 != "UNASSESSED" || status.AttemptAuth != "AUTHORIZED_AND_CONSUMED" || status.AttemptsStarted != 2 || status.FailuresRecorded != 1 {
		t.Fatalf("status fields crossed or failed history disappeared: %+v", status)
	}
	eventsDir := filepath.Join(store.root, "cases", record.CaseID, "events")
	entries, err := os.ReadDir(eventsDir)
	if err != nil || len(entries) != 9 {
		t.Fatalf("event files=%d, err=%v; want all nine events", len(entries), err)
	}
}

func TestEvidenceLedgerPauseResumeAndM0NoBlockAttempts(t *testing.T) {
	record, err := NewRecord(testBinding(), testTime(0))
	if err != nil {
		t.Fatal(err)
	}
	paused, err := record.Pause("owner requested pause", testTime(1))
	if err != nil {
		t.Fatal(err)
	}
	resumed, err := paused.Resume("resume authorized", testTime(2))
	if err != nil {
		t.Fatal(err)
	}
	noReview, err := resumed.ReviewM0(ReviewNo, "human-reviewer", testDigest('3'), testTime(3))
	if err != nil {
		t.Fatal(err)
	}
	searched, searchHash, err := noReview.recordKnowledgeSearch(testKnowledgeSearch(t, noReview.Binding, testDigest('4'), testDigest('6'), nil), testTime(4))
	if err != nil {
		t.Fatal(err)
	}
	if _, err := searched.StartAttempt("attempt-1", searchHash, testAuthorizationPacket(t, searched, "attempt-1", searchHash, testTime(4)), testTime(5)); err == nil {
		t.Fatal("attempt started after M0 NO")
	}
}

func TestAttemptStartRejectsMismatchedStaleOrMultiAttemptAuthorization(t *testing.T) {
	record, err := NewRecord(testBinding(), testTime(0))
	if err != nil {
		t.Fatal(err)
	}
	reviewed, err := record.ReviewM0(ReviewYes, "human-reviewer", testDigest('3'), testTime(1))
	if err != nil {
		t.Fatal(err)
	}
	searched, searchHash, err := reviewed.recordKnowledgeSearch(testKnowledgeSearch(t, reviewed.Binding, testDigest('4'), testDigest('6'), nil), testTime(2))
	if err != nil {
		t.Fatal(err)
	}
	validAuthorizedAt := testTime(2).Add(time.Second)
	validBytes := testAuthorizationPacket(t, searched, "attempt-1", searchHash, validAuthorizedAt)
	var valid AttemptAuthorizationPacket
	if err := json.Unmarshal(validBytes, &valid); err != nil {
		t.Fatal(err)
	}
	cases := []struct {
		name   string
		mutate func(*AttemptAuthorizationPacket)
	}{
		{name: "different case", mutate: func(p *AttemptAuthorizationPacket) { p.CaseID = "mc-other" }},
		{name: "different attempt ID", mutate: func(p *AttemptAuthorizationPacket) { p.AttemptID = "attempt-other" }},
		{name: "different problem", mutate: func(p *AttemptAuthorizationPacket) { p.ProblemID = "problem-other" }},
		{name: "different statement", mutate: func(p *AttemptAuthorizationPacket) { p.StatementSHA256 = testDigest('a') }},
		{name: "different catalog", mutate: func(p *AttemptAuthorizationPacket) { p.CatalogSnapshotSHA256 = testDigest('b') }},
		{name: "different graph search", mutate: func(p *AttemptAuthorizationPacket) { p.KnowledgeSearchEventSHA256 = testDigest('c') }},
		{name: "missing authorizer", mutate: func(p *AttemptAuthorizationPacket) { p.AuthorizedBy = "" }},
		{name: "stale before M0", mutate: func(p *AttemptAuthorizationPacket) { p.AuthorizedAtUTC = testTime(0) }},
		{name: "same timestamp as M0", mutate: func(p *AttemptAuthorizationPacket) { p.AuthorizedAtUTC = testTime(1) }},
		{name: "same timestamp as graph search", mutate: func(p *AttemptAuthorizationPacket) { p.AuthorizedAtUTC = testTime(2) }},
		{name: "multiple attempts", mutate: func(p *AttemptAuthorizationPacket) { p.MaximumAttempts = 2 }},
		{name: "wrong schema", mutate: func(p *AttemptAuthorizationPacket) { p.SchemaVersion = "other" }},
	}
	for _, test := range cases {
		t.Run(test.name, func(t *testing.T) {
			packet := valid
			test.mutate(&packet)
			encoded, err := json.Marshal(packet)
			if err != nil {
				t.Fatal(err)
			}
			if _, err := searched.StartAttempt("attempt-1", searchHash, encoded, testTime(3)); err == nil {
				t.Fatal("attempt started with invalid authorization packet")
			}
		})
	}
	if _, err := searched.StartAttempt("attempt-1", searchHash, append(validBytes, []byte(` {}`)...), testTime(3)); err == nil {
		t.Fatal("attempt started with trailing authorization JSON")
	}
	unknownField := strings.TrimSuffix(strings.TrimSuffix(string(validBytes), "\n"), "}") + `,"unexpected":true}`
	if _, err := searched.StartAttempt("attempt-1", searchHash, []byte(unknownField), testTime(3)); err == nil {
		t.Fatal("attempt started with an authorization packet containing an unknown field")
	}
	duplicateField := []byte(strings.Replace(string(validBytes), "{", `{"schema_version":"mathcase-attempt-authorization-v1",`, 1))
	if _, err := searched.StartAttempt("attempt-1", searchHash, duplicateField, testTime(3)); err == nil {
		t.Fatal("attempt started with an authorization packet containing a duplicate field")
	}
	canonicalTimestamp := validAuthorizedAt.Format(time.RFC3339Nano)
	offsetTimestamp := strings.TrimSuffix(canonicalTimestamp, "Z") + "+00:00"
	offsetPacket := []byte(strings.Replace(string(validBytes), canonicalTimestamp, offsetTimestamp, 1))
	if string(offsetPacket) == string(validBytes) {
		t.Fatal("test fixture did not replace the canonical UTC timestamp")
	}
	if _, err := searched.StartAttempt("attempt-1", searchHash, offsetPacket, testTime(3)); err == nil {
		t.Fatal("attempt started with a noncanonical +00:00 authorization timestamp")
	}
}

func TestEvidenceLedgerPauseRequiresAttemptBoundary(t *testing.T) {
	record, err := NewRecord(testBinding(), testTime(0))
	if err != nil {
		t.Fatal(err)
	}
	reviewed, err := record.ReviewM0(ReviewYes, "human-reviewer", testDigest('3'), testTime(1))
	if err != nil {
		t.Fatal(err)
	}
	searched, searchHash, err := reviewed.recordKnowledgeSearch(testKnowledgeSearch(t, reviewed.Binding, testDigest('4'), testDigest('6'), nil), testTime(2))
	if err != nil {
		t.Fatal(err)
	}
	started, err := searched.StartAttempt("attempt-1", searchHash, testAuthorizationPacket(t, searched, "attempt-1", searchHash, testTime(2).Add(time.Second)), testTime(3))
	if err != nil {
		t.Fatal(err)
	}
	if _, err := started.Pause("pause while worker is in flight", testTime(4)); err == nil {
		t.Fatal("pause was accepted during an active attempt")
	}
}

func TestSearchKnowledgeUsesInjectedGraphAndBindsItsReceipt(t *testing.T) {
	record, err := NewRecord(testBinding(), testTime(0))
	if err != nil {
		t.Fatal(err)
	}
	graph := &fixedGraph{}
	searched, eventHash, err := record.SearchKnowledge(context.Background(), graph, testTime(1))
	if err != nil {
		t.Fatal(err)
	}
	if graph.got != record.Binding || eventHash != searched.Events[len(searched.Events)-1].EventHash {
		t.Fatal("graph query or search event was not bound to the exact case")
	}
	if _, _, err := record.SearchKnowledge(nil, graph, testTime(1)); err == nil {
		t.Fatal("missing context was accepted")
	}
}

func TestEvidenceStoreRejectsRewrittenHistoryAndTampering(t *testing.T) {
	store, err := NewStore(filepath.Join(t.TempDir(), "evidence"))
	if err != nil {
		t.Fatal(err)
	}
	record, first, err := store.Create(context.Background(), testBinding(), testTime(0))
	if err != nil {
		t.Fatal(err)
	}
	updated, err := record.ReviewM0(ReviewYes, "human-reviewer", testDigest('3'), testTime(1))
	if err != nil {
		t.Fatal(err)
	}
	if _, _, err := store.Append(context.Background(), updated); err != nil {
		t.Fatal(err)
	}
	rewritten := updated
	rewritten.Events = append([]Event(nil), updated.Events...)
	rewritten.Events[0].Payload = []byte(`{"binding":{"problem_id":"changed"}}`)
	if _, _, err := store.Append(context.Background(), rewritten); err == nil {
		t.Fatal("store accepted a rewritten event history")
	}
	path := filepath.Join(store.root, filepath.FromSlash(first.RelativePath))
	original, err := os.ReadFile(path)
	if err != nil {
		t.Fatal(err)
	}
	noncanonical := append([]byte(" "), original...)
	if err := os.WriteFile(path, noncanonical, 0o600); err != nil {
		t.Fatal(err)
	}
	if _, err := store.Get(context.Background(), record.CaseID); err == nil {
		t.Fatal("store accepted event bytes changed by leading whitespace")
	}
}

func TestEvidenceStoreListSortsAndFailsClosedOnInvalidCase(t *testing.T) {
	store, err := NewStore(filepath.Join(t.TempDir(), "evidence"))
	if err != nil {
		t.Fatal(err)
	}
	firstBinding := testBinding()
	secondBinding := testBinding()
	secondBinding.ProblemID = "research-case-list-second"
	first, _, err := store.Create(context.Background(), firstBinding, testTime(0))
	if err != nil {
		t.Fatal(err)
	}
	second, _, err := store.Create(context.Background(), secondBinding, testTime(1))
	if err != nil {
		t.Fatal(err)
	}
	listed, err := store.List(context.Background())
	if err != nil {
		t.Fatalf("list valid cases: %v", err)
	}
	if len(listed) != 2 {
		t.Fatalf("listed %d cases, want both verified cases", len(listed))
	}
	if listed[0].CaseID > listed[1].CaseID {
		t.Fatalf("listed cases are not in stable case-ID order: %q then %q", listed[0].CaseID, listed[1].CaseID)
	}
	if (listed[0].CaseID != first.CaseID && listed[0].CaseID != second.CaseID) ||
		(listed[1].CaseID != first.CaseID && listed[1].CaseID != second.CaseID) {
		t.Fatalf("listed case IDs are not the created cases: %q, %q", listed[0].CaseID, listed[1].CaseID)
	}
	if err := os.Mkdir(filepath.Join(store.root, "cases", "mc-invalid-empty"), 0o700); err != nil {
		t.Fatal(err)
	}
	if _, err := store.List(context.Background()); err == nil {
		t.Fatal("listing silently omitted an invalid case directory")
	}
	cancelled, cancel := context.WithCancel(context.Background())
	cancel()
	if _, err := store.List(cancelled); err == nil {
		t.Fatal("listing ignored context cancellation")
	}
}

func TestLegacyEvidenceRemainsReadableButCannotStartNewAttempts(t *testing.T) {
	store, err := NewStore(filepath.Join(t.TempDir(), "evidence"))
	if err != nil {
		t.Fatal(err)
	}
	record, err := NewRecord(testBinding(), testTime(0))
	if err != nil {
		t.Fatal(err)
	}
	reviewed, err := record.ReviewM0(ReviewYes, "human-reviewer", testDigest('3'), testTime(1))
	if err != nil {
		t.Fatal(err)
	}
	searched, searchHash, err := reviewed.recordKnowledgeSearch(testKnowledgeSearch(t, reviewed.Binding, testDigest('4'), testDigest('6'), []string{"prior:legacy"}), testTime(2))
	if err != nil {
		t.Fatal(err)
	}
	started, err := searched.StartAttempt("legacy-attempt", searchHash, testAuthorizationPacket(t, searched, "legacy-attempt", searchHash, testTime(2).Add(time.Second)), testTime(3))
	if err != nil {
		t.Fatal(err)
	}
	failed, err := started.FinishAttempt("legacy-attempt", AttemptFail, "", testDigest('7'), testTime(4))
	if err != nil {
		t.Fatal(err)
	}
	legacy := convertToLegacyEvidenceForTest(t, failed)
	caseDir, err := store.ensureCaseDirectory(legacy.CaseID)
	if err != nil {
		t.Fatal(err)
	}
	eventsDir := filepath.Join(caseDir, "events")
	if err := os.Mkdir(eventsDir, 0o700); err != nil {
		t.Fatal(err)
	}
	for _, event := range legacy.Events {
		data, err := json.Marshal(event)
		if err != nil {
			t.Fatal(err)
		}
		path := filepath.Join(eventsDir, eventFilename(event.Sequence, event.EventHash))
		if err := os.WriteFile(path, data, 0o600); err != nil {
			t.Fatal(err)
		}
	}
	reopened, err := store.Get(context.Background(), legacy.CaseID)
	if err != nil {
		t.Fatalf("read legacy evidence: %v", err)
	}
	status, err := reopened.Status()
	if err != nil || status.AttemptsStarted != 1 || status.FailuresRecorded != 1 || status.AttemptAuth != "LEGACY_UNBOUND" || status.M4 != "UNASSESSED" {
		t.Fatalf("legacy status = %+v, err=%v; want preserved attempt/failure and explicitly unbound authorization", status, err)
	}
	if _, err := reopened.StartAttempt("new-attempt", searchHash, nil, testTime(5)); err == nil {
		t.Fatal("legacy evidence accepted a new attempt instead of remaining read-only")
	}
	if _, _, err := store.Append(context.Background(), reopened); err == nil {
		t.Fatal("store accepted an append to a legacy evidence history")
	}
}

func TestEvidenceV2SearchHistoryRemainsReadableButReadOnly(t *testing.T) {
	record, err := NewRecord(testBinding(), testTime(0))
	if err != nil {
		t.Fatal(err)
	}
	reviewed, err := record.ReviewM0(ReviewYes, "human-reviewer", testDigest('3'), testTime(1))
	if err != nil {
		t.Fatal(err)
	}
	searched, _, err := reviewed.recordKnowledgeSearch(testKnowledgeSearch(t, reviewed.Binding, testDigest('4'), testDigest('6'), nil), testTime(2))
	if err != nil {
		t.Fatal(err)
	}
	v2 := Record{SchemaVersion: legacySchemaVersionV2, CaseID: searched.CaseID, Binding: searched.Binding, Events: append([]Event(nil), searched.Events...)}
	previous := ""
	for index := range v2.Events {
		event := &v2.Events[index]
		event.SchemaVersion = legacySchemaVersionV2
		event.PreviousEventHash = previous
		if event.Kind == EventKnowledgeSearched {
			var payload map[string]json.RawMessage
			if err := json.Unmarshal(event.Payload, &payload); err != nil {
				t.Fatal(err)
			}
			delete(payload, "graph_scope")
			delete(payload, "search_receipt_base64")
			delete(payload, "statement_hash_correction_count")
			updatedPayload, err := json.Marshal(payload)
			if err != nil {
				t.Fatal(err)
			}
			event.Payload = updatedPayload
		}
		event.EventHash = ""
		event.EventHash = eventDigest(*event)
		previous = event.EventHash
	}
	if err := v2.Validate(); err != nil {
		t.Fatalf("read version 2 evidence: %v", err)
	}
	status, err := v2.Status()
	if err != nil || status.M0 != "YES" || status.AttemptsStarted != 0 || status.AttemptAuth != "LEGACY_READ_ONLY_HASH_ONLY_SEARCH" || status.M4 != "UNASSESSED" {
		t.Fatalf("version 2 status = %+v, err=%v", status, err)
	}
	if _, err := v2.Pause("cannot append to old schema", testTime(3)); err == nil {
		t.Fatal("version 2 evidence accepted a new event")
	}
}

func convertToLegacyEvidenceForTest(t *testing.T, record Record) Record {
	t.Helper()
	legacy := Record{
		SchemaVersion: legacySchemaVersionV1,
		CaseID:        record.CaseID,
		Binding:       record.Binding,
		Events:        append([]Event(nil), record.Events...),
	}
	previous := ""
	oldToNewEventHash := make(map[string]string, len(legacy.Events))
	for index := range legacy.Events {
		event := &legacy.Events[index]
		oldHash := event.EventHash
		event.SchemaVersion = legacySchemaVersionV1
		event.PreviousEventHash = previous
		if event.Kind == EventAttemptStarted {
			var payload map[string]json.RawMessage
			if err := json.Unmarshal(event.Payload, &payload); err != nil {
				t.Fatal(err)
			}
			var oldSearchHash string
			if err := json.Unmarshal(payload["search_event_sha256"], &oldSearchHash); err != nil {
				t.Fatal(err)
			}
			newSearchHash, exists := oldToNewEventHash[oldSearchHash]
			if !exists {
				t.Fatalf("legacy attempt references unmapped search event %q", oldSearchHash)
			}
			updatedSearchHash, err := json.Marshal(newSearchHash)
			if err != nil {
				t.Fatal(err)
			}
			payload["search_event_sha256"] = updatedSearchHash
			delete(payload, "authorization_packet_base64")
			delete(payload, "authorization_packet_sha256")
			updatedPayload, err := json.Marshal(payload)
			if err != nil {
				t.Fatal(err)
			}
			event.Payload = updatedPayload
		}
		if event.Kind == EventKnowledgeSearched {
			var payload map[string]json.RawMessage
			if err := json.Unmarshal(event.Payload, &payload); err != nil {
				t.Fatal(err)
			}
			delete(payload, "graph_scope")
			delete(payload, "search_receipt_base64")
			delete(payload, "statement_hash_correction_count")
			updatedPayload, err := json.Marshal(payload)
			if err != nil {
				t.Fatal(err)
			}
			event.Payload = updatedPayload
		}
		event.EventHash = ""
		event.EventHash = eventDigest(*event)
		oldToNewEventHash[oldHash] = event.EventHash
		previous = event.EventHash
	}
	if err := legacy.Validate(); err != nil {
		t.Fatalf("validate converted legacy evidence: %v", err)
	}
	return legacy
}
