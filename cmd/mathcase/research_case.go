package main

import (
	"context"
	"encoding/base64"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"strings"
	"time"
	"unicode/utf8"

	"github.com/DarthCeltic/MathCase/internal/catalog"
	"github.com/DarthCeltic/MathCase/internal/domain"
	"github.com/DarthCeltic/MathCase/internal/researchctl"
)

const researchCaseOutputSchema = "mathcase-research-case-cli-v1"
const researchCaseExportSchema = "mathcase-research-case-export-v1"
const researchRelatedSuggestionOutputSchema = "mathcase-related-knowledge-suggestion-cli-v1"
const researchLocalControllerRunOutputSchema = "mathcase-local-controller-run-cli-v1"
const maxResearchCaseExportBytes = 8 << 20
const maxResearchCaseExportEvents = 10_000
const maxResearchRelatedSuggestionOutputBytes = 128 << 10

type researchCaseCLIOutput struct {
	SchemaVersion string                   `json:"schema_version"`
	Action        string                   `json:"action"`
	CaseID        string                   `json:"case_id"`
	Binding       researchctl.CaseBinding  `json:"binding"`
	Status        researchctl.Status       `json:"status"`
	EventSHA256   string                   `json:"event_sha256,omitempty"`
	Search        *researchSearchCLIOutput `json:"knowledge_search,omitempty"`
}

type researchCaseListCLIOutput struct {
	SchemaVersion string                    `json:"schema_version"`
	Action        string                    `json:"action"`
	Count         int                       `json:"count"`
	Cases         []researchCaseListCLIItem `json:"cases"`
}

type researchCaseListCLIItem struct {
	CaseID          string                  `json:"case_id"`
	Binding         researchctl.CaseBinding `json:"binding"`
	Status          researchctl.Status      `json:"status"`
	EventCount      int                     `json:"event_count"`
	LastEventAtUTC  time.Time               `json:"last_event_at_utc"`
	LastEventSHA256 string                  `json:"last_event_sha256"`
}

type researchCaseExportCLIOutput struct {
	SchemaVersion            string             `json:"schema_version"`
	Action                   string             `json:"action"`
	Record                   researchctl.Record `json:"record"`
	EventHashPreimagesBase64 []string           `json:"event_hash_preimages_base64"`
}

type researchSearchCLIOutput struct {
	GraphScope                      string                                `json:"graph_scope"`
	GraphManifestSHA256             string                                `json:"graph_manifest_sha256"`
	GraphIndexSHA256                string                                `json:"graph_index_sha256"`
	ResultSetSHA256                 string                                `json:"result_set_sha256"`
	SearchReceiptSHA256             string                                `json:"search_receipt_sha256"`
	MatchedCaseIDs                  []string                              `json:"matched_case_ids"`
	MatchCount                      int                                   `json:"exact_match_count"`
	StatementHashCorrectionCount    int                                   `json:"statement_hash_correction_count"`
	GraphContextSHA256              string                                `json:"graph_context_sha256,omitempty"`
	GraphRecords                    []researchctl.KnowledgeGraphRecord    `json:"graph_records,omitempty"`
	DependencyEdges                 []researchctl.KnowledgeDependencyEdge `json:"dependency_edges,omitempty"`
	DependencyOverlayManifestSHA256 string                                `json:"dependency_overlay_manifest_sha256,omitempty"`
	NormalizerScriptSHA256          string                                `json:"normalizer_script_sha256,omitempty"`
	NormalizerBindingStatus         string                                `json:"normalizer_binding_status,omitempty"`
}

type researchSearchEventPayload struct {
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

type researchRelatedSuggestionCLIOutput struct {
	SchemaVersion      string                  `json:"schema_version"`
	Action             string                  `json:"action"`
	CaseID             string                  `json:"case_id"`
	Binding            researchctl.CaseBinding `json:"binding"`
	Status             researchctl.Status      `json:"status"`
	ReceiptSHA256      string                  `json:"receipt_sha256"`
	Receipt            json.RawMessage         `json:"receipt"`
	EventRecorded      bool                    `json:"event_recorded"`
	ProofUseAuthorized bool                    `json:"proof_use_authorized"`
}

type researchLocalControllerRunCLIOutput struct {
	SchemaVersion string                                      `json:"schema_version"`
	Action        string                                      `json:"action"`
	StoredReceipt researchctl.LocalControllerRunStoredReceipt `json:"stored_receipt"`
}

func runResearchCase(args []string, stdout, stderr io.Writer) int {
	if len(args) == 0 {
		fmt.Fprintln(stderr, "research-case requires create, list, export, review, search, suggest-related, status, plan, run-local-roles, pause, or resume")
		return 2
	}
	action, rest := args[0], args[1:]
	switch action {
	case "create":
		return runResearchCaseCreate(rest, stdout, stderr)
	case "list":
		return runResearchCaseList(rest, stdout, stderr)
	case "export":
		return runResearchCaseExport(rest, stdout, stderr)
	case "review":
		return runResearchCaseReview(rest, stdout, stderr)
	case "search":
		return runResearchCaseSearch(rest, stdout, stderr)
	case "suggest-related":
		return runResearchCaseSuggestRelated(rest, stdout, stderr)
	case "status":
		return runResearchCaseStatus(rest, stdout, stderr)
	case "plan":
		return runResearchCasePlan(rest, stdout, stderr)
	case "run-local-roles":
		return runResearchCaseLocalRoles(rest, stdout, stderr)
	case "pause":
		return runResearchCaseTransition("pause", rest, stdout, stderr)
	case "resume":
		return runResearchCaseTransition("resume", rest, stdout, stderr)
	case "attempt":
		fmt.Fprintln(stderr, "research-case does not start proof attempts; attempt authorization and the bounded proof worker remain separate")
		return 2
	default:
		fmt.Fprintln(stderr, "research-case action must be create, list, export, review, search, suggest-related, status, plan, run-local-roles, pause, or resume")
		return 2
	}
}

// runResearchCaseExport writes one already-validated immutable case chain.
// It does not append or change evidence and refuses oversized browser exports.
func runResearchCaseExport(args []string, stdout, stderr io.Writer) int {
	flags := flag.NewFlagSet("research-case export", flag.ContinueOnError)
	flags.SetOutput(stderr)
	evidenceRoot := flags.String("evidence-root", "", "private append-only controller evidence directory")
	caseID := flags.String("case-id", "", "stable case ID returned by research-case create")
	if err := flags.Parse(args); err != nil {
		return researchCaseFlagError(err)
	}
	if flags.NArg() != 0 || strings.TrimSpace(*evidenceRoot) == "" || strings.TrimSpace(*caseID) == "" {
		fmt.Fprintln(stderr, "research-case export requires --evidence-root and --case-id")
		return 2
	}

	_, record, err := loadResearchCase(*evidenceRoot, *caseID)
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: load and verify research case for export: %v\n", err)
		return 1
	}
	if len(record.Events) > maxResearchCaseExportEvents {
		fmt.Fprintf(stderr, "mathcase: research case has %d events, over the %d-event browser limit\n", len(record.Events), maxResearchCaseExportEvents)
		return 1
	}
	preimages := make([]string, 0, len(record.Events))
	estimatedBytes := 1024
	for index, event := range record.Events {
		expectedHash := event.EventHash
		event.EventHash = ""
		preimage, err := json.Marshal(event)
		if err != nil {
			fmt.Fprintf(stderr, "mathcase: encode research case event %d hash preimage: %v\n", index+1, err)
			return 1
		}
		if digestBytes(preimage) != expectedHash {
			fmt.Fprintf(stderr, "mathcase: research case event %d changed after store verification\n", index+1)
			return 1
		}
		estimatedBytes += len(preimage) + base64.StdEncoding.EncodedLen(len(preimage)) + 512
		if estimatedBytes > maxResearchCaseExportBytes {
			fmt.Fprintf(stderr, "mathcase: research case export exceeds the %d-byte browser limit\n", maxResearchCaseExportBytes)
			return 1
		}
		preimages = append(preimages, base64.StdEncoding.EncodeToString(preimage))
	}

	output := researchCaseExportCLIOutput{
		SchemaVersion:            researchCaseExportSchema,
		Action:                   "EXPORT",
		Record:                   record,
		EventHashPreimagesBase64: preimages,
	}
	encoded, err := json.MarshalIndent(output, "", "  ")
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: encode research case export: %v\n", err)
		return 1
	}
	if len(encoded) > maxResearchCaseExportBytes {
		fmt.Fprintf(stderr, "mathcase: research case export is %d bytes, over the %d-byte browser limit\n", len(encoded), maxResearchCaseExportBytes)
		return 1
	}
	if _, err := fmt.Fprintln(stdout, string(encoded)); err != nil {
		return 1
	}
	return 0
}

func runResearchCaseList(args []string, stdout, stderr io.Writer) int {
	flags := flag.NewFlagSet("research-case list", flag.ContinueOnError)
	flags.SetOutput(stderr)
	evidenceRoot := flags.String("evidence-root", "", "private append-only controller evidence directory")
	if err := flags.Parse(args); err != nil {
		return researchCaseFlagError(err)
	}
	if flags.NArg() != 0 || strings.TrimSpace(*evidenceRoot) == "" {
		fmt.Fprintln(stderr, "research-case list requires --evidence-root")
		return 2
	}
	store, err := researchctl.NewStore(*evidenceRoot)
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: open research evidence store: %v\n", err)
		return 2
	}
	records, err := store.List(context.Background())
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: verify research case listing: %v\n", err)
		return 1
	}
	output := researchCaseListCLIOutput{
		SchemaVersion: researchCaseOutputSchema,
		Action:        "LIST",
		Count:         len(records),
		Cases:         make([]researchCaseListCLIItem, 0, len(records)),
	}
	for _, record := range records {
		status, err := record.Status()
		if err != nil {
			fmt.Fprintf(stderr, "mathcase: compute status for research case %s: %v\n", record.CaseID, err)
			return 1
		}
		lastEvent := record.Events[len(record.Events)-1]
		output.Cases = append(output.Cases, researchCaseListCLIItem{
			CaseID: record.CaseID, Binding: record.Binding, Status: status,
			EventCount: len(record.Events), LastEventAtUTC: lastEvent.AtUTC,
			LastEventSHA256: lastEvent.EventHash,
		})
	}
	encoded, err := json.MarshalIndent(output, "", "  ")
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: encode research case listing: %v\n", err)
		return 1
	}
	if _, err := fmt.Fprintln(stdout, string(encoded)); err != nil {
		return 1
	}
	return 0
}

func runResearchCaseCreate(args []string, stdout, stderr io.Writer) int {
	flags := flag.NewFlagSet("research-case create", flag.ContinueOnError)
	flags.SetOutput(stderr)
	problemPath := flags.String("problem", "", "exact MathProblem JSON with the reviewed informal and Lean statements")
	catalogPath := flags.String("catalog-snapshot", "", "validated catalog snapshot that contains this exact problem statement")
	evidenceRoot := flags.String("evidence-root", "", "private append-only controller evidence directory")
	if err := flags.Parse(args); err != nil {
		return researchCaseFlagError(err)
	}
	if flags.NArg() != 0 || strings.TrimSpace(*problemPath) == "" || strings.TrimSpace(*catalogPath) == "" || strings.TrimSpace(*evidenceRoot) == "" {
		fmt.Fprintln(stderr, "research-case create requires --problem, --catalog-snapshot, and --evidence-root")
		return 2
	}
	_, problem, err := loadImportedProofProblem(*problemPath)
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: load research problem: %v\n", err)
		return 2
	}
	snapshot, err := loadCatalogSnapshot(*catalogPath)
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: load research catalog snapshot: %v\n", err)
		return 2
	}
	if !catalogContainsExactProblem(snapshot, problem) {
		fmt.Fprintln(stderr, "research-case create requires the exact problem ID, informal statement, and Lean statement in the validated catalog snapshot")
		return 2
	}
	statementSHA256, err := domain.ProblemStatementDigest(problem.ID, problem.Statement, problem.LeanStatement)
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: bind research statement: %v\n", err)
		return 2
	}
	binding := researchctl.CaseBinding{
		ProblemID: problem.ID, StatementSHA256: statementSHA256,
		LeanStatementSHA256: digestBytes([]byte(problem.LeanStatement)), CatalogSnapshotSHA256: snapshot.ContentSHA256,
	}
	store, err := researchctl.NewStore(*evidenceRoot)
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: open research evidence store: %v\n", err)
		return 2
	}
	record, receipt, err := store.Create(context.Background(), binding, time.Now().UTC())
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: create research case: %v\n", err)
		return 1
	}
	status, err := record.Status()
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: read new research case status: %v\n", err)
		return 1
	}
	return writeResearchCaseOutput(stdout, stderr, researchCaseCLIOutput{
		SchemaVersion: researchCaseOutputSchema, Action: "CREATE", CaseID: record.CaseID,
		Binding: binding, Status: status, EventSHA256: receipt.EventSHA256,
	})
}

func runResearchCaseReview(args []string, stdout, stderr io.Writer) int {
	flags := flag.NewFlagSet("research-case review", flag.ContinueOnError)
	flags.SetOutput(stderr)
	evidenceRoot := flags.String("evidence-root", "", "private append-only controller evidence directory")
	caseID := flags.String("case-id", "", "stable case ID returned by research-case create")
	problemPath := flags.String("problem", "", "exact problem JSON already bound to this case")
	catalogPath := flags.String("catalog-snapshot", "", "validated catalog snapshot already bound to this case")
	decision := flags.String("decision", "", "human statement review decision: YES or NO")
	reviewerID := flags.String("reviewer-id", "", "reviewer identifier recorded in the local evidence event")
	packetPath := flags.String("m0-packet", "", "exact M0 review packet containing the case's informal and Lean statements")
	if err := flags.Parse(args); err != nil {
		return researchCaseFlagError(err)
	}
	if flags.NArg() != 0 || strings.TrimSpace(*evidenceRoot) == "" || strings.TrimSpace(*caseID) == "" ||
		strings.TrimSpace(*problemPath) == "" || strings.TrimSpace(*catalogPath) == "" ||
		strings.TrimSpace(*reviewerID) == "" || strings.TrimSpace(*packetPath) == "" {
		fmt.Fprintln(stderr, "research-case review requires --evidence-root, --case-id, --problem, --catalog-snapshot, --reviewer-id, --m0-packet, and --decision YES|NO")
		return 2
	}
	var reviewedDecision researchctl.ReviewDecision
	switch strings.ToUpper(strings.TrimSpace(*decision)) {
	case string(researchctl.ReviewYes):
		reviewedDecision = researchctl.ReviewYes
	case string(researchctl.ReviewNo):
		reviewedDecision = researchctl.ReviewNo
	default:
		fmt.Fprintln(stderr, "research-case review decision must be YES or NO")
		return 2
	}
	packetBytes, err := readRegularInput(*packetPath, "M0 review packet", 4<<20)
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: load exact M0 review packet: %v\n", err)
		return 2
	}
	store, record, err := loadResearchCase(*evidenceRoot, *caseID)
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: load research case: %v\n", err)
		return 2
	}
	_, problem, err := loadImportedProofProblem(*problemPath)
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: load reviewed problem: %v\n", err)
		return 2
	}
	snapshot, err := loadCatalogSnapshot(*catalogPath)
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: load reviewed catalog snapshot: %v\n", err)
		return 2
	}
	if !catalogContainsExactProblem(snapshot, problem) {
		fmt.Fprintln(stderr, "research-case review requires the exact problem in its validated catalog snapshot")
		return 2
	}
	if err := validateResearchCaseReviewPacket(record.Binding, problem, snapshot, packetBytes); err != nil {
		fmt.Fprintf(stderr, "mathcase: validate exact M0 review binding: %v\n", err)
		return 2
	}
	updated, err := record.ReviewM0(reviewedDecision, *reviewerID, digestBytes(packetBytes), time.Now().UTC())
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: record M0 review: %v\n", err)
		return 1
	}
	return appendResearchCase(stdout, stderr, store, "REVIEW", updated)
}

func validateResearchCaseReviewPacket(binding researchctl.CaseBinding, problem domain.MathProblem, snapshot catalog.Snapshot, packet []byte) error {
	statementSHA256, err := domain.ProblemStatementDigest(problem.ID, problem.Statement, problem.LeanStatement)
	if err != nil {
		return fmt.Errorf("bind reviewed statement: %w", err)
	}
	if problem.ID != binding.ProblemID || statementSHA256 != binding.StatementSHA256 ||
		digestBytes([]byte(problem.LeanStatement)) != binding.LeanStatementSHA256 ||
		snapshot.ContentSHA256 != binding.CatalogSnapshotSHA256 {
		return errors.New("reviewed problem or catalog snapshot differs from the case binding")
	}
	if !utf8.Valid(packet) {
		return errors.New("M0 review packet must be valid UTF-8")
	}
	packetText := string(packet)
	if !strings.Contains(packetText, problem.Statement) || !strings.Contains(packetText, problem.LeanStatement) {
		return errors.New("M0 review packet must contain the exact informal and Lean statements bound to the case")
	}
	return nil
}

func runResearchCaseSearch(args []string, stdout, stderr io.Writer) int {
	flags := flag.NewFlagSet("research-case search", flag.ContinueOnError)
	flags.SetOutput(stderr)
	evidenceRoot := flags.String("evidence-root", "", "private append-only controller evidence directory")
	caseID := flags.String("case-id", "", "stable case ID returned by research-case create")
	graphScope := flags.String("graph-scope", "", "graph source: public or owner-local")
	graphDir := flags.String("graph-dir", "", "verified JSONL graph directory selected by --graph-scope")
	manifestSHA := flags.String("manifest-sha256", "", "independently reviewed SHA-256 of the graph manifest.json")
	dependencyOverlayDir := flags.String("dependency-overlay-dir", "", "optional owner-local checked dependency overlay directory")
	dependencyOverlayManifestSHA := flags.String("dependency-overlay-manifest-sha256", "", "independently reviewed SHA-256 of the owner dependency-overlay manifest.json")
	allowLegacyNormalizerUnbound := flags.Bool("allow-legacy-normalizer-unbound", false, "explicitly accept a pinned archived owner graph that omits the normalizer script hash")
	if err := flags.Parse(args); err != nil {
		return researchCaseFlagError(err)
	}
	if flags.NArg() != 0 || strings.TrimSpace(*evidenceRoot) == "" || strings.TrimSpace(*caseID) == "" || strings.TrimSpace(*graphDir) == "" || strings.TrimSpace(*manifestSHA) == "" || strings.TrimSpace(*graphScope) == "" {
		fmt.Fprintln(stderr, "research-case search requires --evidence-root, --case-id, --graph-scope public|owner-local, --graph-dir, and independently reviewed --manifest-sha256")
		return 2
	}
	overlayDirSet := strings.TrimSpace(*dependencyOverlayDir) != ""
	overlayPinSet := strings.TrimSpace(*dependencyOverlayManifestSHA) != ""
	if overlayDirSet != overlayPinSet {
		fmt.Fprintln(stderr, "research-case search requires both --dependency-overlay-dir and --dependency-overlay-manifest-sha256 when using a dependency overlay")
		return 2
	}
	if overlayDirSet && *graphScope != "owner-local" {
		fmt.Fprintln(stderr, "research-case search dependency overlays are available only with --graph-scope owner-local")
		return 2
	}
	if *allowLegacyNormalizerUnbound && *graphScope != "owner-local" {
		fmt.Fprintln(stderr, "research-case search legacy normalizer compatibility is available only with --graph-scope owner-local")
		return 2
	}
	var graph researchctl.KnowledgeGraph
	var err error
	switch *graphScope {
	case "public":
		graph, err = researchctl.OpenPublicJSONLGraph(*graphDir, *manifestSHA)
	case "owner-local":
		switch {
		case overlayDirSet && *allowLegacyNormalizerUnbound:
			graph, err = researchctl.OpenOwnerJSONLGraphWithDependencyOverlayAllowLegacyNormalizerUnbound(
				*graphDir, *manifestSHA, *dependencyOverlayDir, *dependencyOverlayManifestSHA,
			)
		case overlayDirSet:
			graph, err = researchctl.OpenOwnerJSONLGraphWithDependencyOverlay(
				*graphDir, *manifestSHA, *dependencyOverlayDir, *dependencyOverlayManifestSHA,
			)
		case *allowLegacyNormalizerUnbound:
			graph, err = researchctl.OpenOwnerJSONLGraphAllowLegacyNormalizerUnbound(*graphDir, *manifestSHA)
		default:
			graph, err = researchctl.OpenOwnerJSONLGraph(*graphDir, *manifestSHA)
		}
	default:
		fmt.Fprintln(stderr, "research-case search --graph-scope must be public or owner-local")
		return 2
	}
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: open checked-results graph: %v\n", err)
		return 2
	}
	store, record, err := loadResearchCase(*evidenceRoot, *caseID)
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: load research case: %v\n", err)
		return 2
	}
	updated, _, err := record.SearchKnowledge(context.Background(), graph, time.Now().UTC())
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: record exact graph search: %v\n", err)
		return 1
	}
	return appendResearchCase(stdout, stderr, store, "SEARCH", updated)
}

// runResearchCaseSuggestRelated emits a hash-bound, owner-local lexical
// suggestion receipt. It is read-only, is not appended to the case event
// chain, and cannot satisfy the exact-search or attempt-authorization gates.
func runResearchCaseSuggestRelated(args []string, stdout, stderr io.Writer) int {
	flags := flag.NewFlagSet("research-case suggest-related", flag.ContinueOnError)
	flags.SetOutput(stderr)
	evidenceRoot := flags.String("evidence-root", "", "private append-only controller evidence directory")
	caseID := flags.String("case-id", "", "stable case ID returned by research-case create")
	problemPath := flags.String("problem", "", "exact MathProblem JSON already bound to this case")
	catalogPath := flags.String("catalog-snapshot", "", "validated catalog snapshot already bound to this case")
	graphDir := flags.String("graph-dir", "", "hash-pinned owner-local normalized graph directory")
	manifestSHA := flags.String("manifest-sha256", "", "independently reviewed SHA-256 of the owner graph manifest.json")
	limit := flags.Int("limit", 5, "maximum number of lexical suggestions (1..20)")
	if err := flags.Parse(args); err != nil {
		return researchCaseFlagError(err)
	}
	if flags.NArg() != 0 || strings.TrimSpace(*evidenceRoot) == "" || strings.TrimSpace(*caseID) == "" ||
		strings.TrimSpace(*problemPath) == "" || strings.TrimSpace(*catalogPath) == "" ||
		strings.TrimSpace(*graphDir) == "" || strings.TrimSpace(*manifestSHA) == "" {
		fmt.Fprintln(stderr, "research-case suggest-related requires --evidence-root, --case-id, --problem, --catalog-snapshot, --graph-dir, and independently reviewed --manifest-sha256")
		return 2
	}
	if *limit < 1 || *limit > 20 {
		fmt.Fprintln(stderr, "research-case suggest-related --limit must be between 1 and 20")
		return 2
	}
	_, record, err := loadResearchCase(*evidenceRoot, *caseID)
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: load research case: %v\n", err)
		return 2
	}
	status, err := record.Status()
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: compute research case status: %v\n", err)
		return 1
	}
	if status.M0 != string(researchctl.ReviewYes) {
		fmt.Fprintln(stderr, "research-case suggest-related requires the exact case's M0 YES review")
		return 2
	}
	if status.Lifecycle == "PAUSED" || status.AttemptsStarted != 0 {
		fmt.Fprintln(stderr, "research-case suggest-related is available only before a proof attempt on an active case")
		return 2
	}
	_, problem, err := loadImportedProofProblem(*problemPath)
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: load bound research problem: %v\n", err)
		return 2
	}
	snapshot, err := loadCatalogSnapshot(*catalogPath)
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: load bound catalog snapshot: %v\n", err)
		return 2
	}
	statementSHA256, err := domain.ProblemStatementDigest(problem.ID, problem.Statement, problem.LeanStatement)
	if err != nil || problem.ID != record.Binding.ProblemID || statementSHA256 != record.Binding.StatementSHA256 ||
		digestBytes([]byte(problem.LeanStatement)) != record.Binding.LeanStatementSHA256 ||
		snapshot.ContentSHA256 != record.Binding.CatalogSnapshotSHA256 || !catalogContainsExactProblem(snapshot, problem) {
		fmt.Fprintln(stderr, "research-case suggest-related requires the exact problem and catalog snapshot bound to the reviewed case")
		return 2
	}
	graph, err := researchctl.OpenOwnerJSONLGraph(*graphDir, *manifestSHA)
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: open pinned owner-local graph: %v\n", err)
		return 2
	}
	result, err := graph.SuggestRelated(context.Background(), record.Binding, problem.LeanStatement, *limit)
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: produce related-knowledge suggestions: %v\n", err)
		return 1
	}
	output := researchRelatedSuggestionCLIOutput{
		SchemaVersion: researchRelatedSuggestionOutputSchema, Action: "SUGGEST_RELATED",
		CaseID: record.CaseID, Binding: record.Binding, Status: status,
		ReceiptSHA256: result.ReceiptSHA256, Receipt: json.RawMessage(result.Receipt),
		EventRecorded: false, ProofUseAuthorized: false,
	}
	// Compact outer JSON preserves the receipt's exact canonical bytes so its
	// SHA-256 can be recomputed directly from the embedded `receipt` value.
	encoded, err := json.Marshal(output)
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: encode related-knowledge suggestion output: %v\n", err)
		return 1
	}
	if _, err := fmt.Fprintln(stdout, string(encoded)); err != nil {
		return 1
	}
	return 0
}

func runResearchCaseStatus(args []string, stdout, stderr io.Writer) int {
	flags := flag.NewFlagSet("research-case status", flag.ContinueOnError)
	flags.SetOutput(stderr)
	evidenceRoot := flags.String("evidence-root", "", "private append-only controller evidence directory")
	caseID := flags.String("case-id", "", "stable case ID returned by research-case create")
	if err := flags.Parse(args); err != nil {
		return researchCaseFlagError(err)
	}
	if flags.NArg() != 0 || strings.TrimSpace(*evidenceRoot) == "" || strings.TrimSpace(*caseID) == "" {
		fmt.Fprintln(stderr, "research-case status requires --evidence-root and --case-id")
		return 2
	}
	_, record, err := loadResearchCase(*evidenceRoot, *caseID)
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: load research case: %v\n", err)
		return 2
	}
	status, err := record.Status()
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: compute research case status: %v\n", err)
		return 1
	}
	return writeResearchCaseOutput(stdout, stderr, researchCaseCLIOutput{
		SchemaVersion: researchCaseOutputSchema, Action: "STATUS", CaseID: record.CaseID,
		Binding: record.Binding, Status: status,
	})
}

// runResearchCasePlan prints a read-only local role plan for one verified case.
// It never invokes a model, provider, network service, Lean, or Docker.
func runResearchCasePlan(args []string, stdout, stderr io.Writer) int {
	flags := flag.NewFlagSet("research-case plan", flag.ContinueOnError)
	flags.SetOutput(stderr)
	evidenceRoot := flags.String("evidence-root", "", "private append-only controller evidence directory")
	caseID := flags.String("case-id", "", "stable case ID returned by research-case create")
	relatedSuggestionsPath := flags.String("related-suggestions", "", "saved output from research-case suggest-related for this exact case and owner graph")
	if err := flags.Parse(args); err != nil {
		return researchCaseFlagError(err)
	}
	if flags.NArg() != 0 || strings.TrimSpace(*evidenceRoot) == "" || strings.TrimSpace(*caseID) == "" {
		fmt.Fprintln(stderr, "research-case plan requires --evidence-root and --case-id")
		return 2
	}
	_, record, err := loadResearchCase(*evidenceRoot, *caseID)
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: load research case: %v\n", err)
		return 2
	}
	var plan researchctl.ControllerPlan
	if strings.TrimSpace(*relatedSuggestionsPath) == "" {
		plan, err = researchctl.BuildControllerPlan(record, researchctl.OfflineControllerPolicy())
	} else {
		suggestions, loadErr := loadRelatedSuggestionsForControllerPlan(*relatedSuggestionsPath, record)
		if loadErr != nil {
			fmt.Fprintf(stderr, "mathcase: load related suggestions for controller plan: %v\n", loadErr)
			return 2
		}
		plan, err = researchctl.BuildControllerPlanWithRelatedSuggestions(record, researchctl.OfflineControllerPolicy(), suggestions)
	}
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: build offline controller plan: %v\n", err)
		return 1
	}
	if err := json.NewEncoder(stdout).Encode(plan); err != nil {
		fmt.Fprintf(stderr, "mathcase: encode offline controller plan: %v\n", err)
		return 1
	}
	return 0
}

func loadRelatedSuggestionsForControllerPlan(path string, record researchctl.Record) (*researchctl.RelatedKnowledgeSuggestionResult, error) {
	data, err := readRegularInput(path, "saved related-suggestion output", maxResearchRelatedSuggestionOutputBytes)
	if err != nil {
		return nil, err
	}
	var output researchRelatedSuggestionCLIOutput
	if err := decodeStrictJSON(data, &output, "saved related-suggestion output"); err != nil {
		return nil, err
	}
	status, err := record.Status()
	if err != nil {
		return nil, fmt.Errorf("derive current case status: %w", err)
	}
	if output.SchemaVersion != researchRelatedSuggestionOutputSchema || output.Action != "SUGGEST_RELATED" ||
		output.CaseID != record.CaseID || output.Binding != record.Binding || output.Status != status ||
		output.EventRecorded || output.ProofUseAuthorized {
		return nil, errors.New("saved suggestions are not a read-only result for this exact current case")
	}
	var receipt researchctl.RelatedKnowledgeSuggestionReceipt
	if err := decodeStrictJSON(output.Receipt, &receipt, "saved related-suggestion receipt"); err != nil {
		return nil, err
	}
	caseIDs := make([]string, 0, len(receipt.Candidates))
	for _, candidate := range receipt.Candidates {
		caseIDs = append(caseIDs, candidate.CaseID)
	}
	return &researchctl.RelatedKnowledgeSuggestionResult{
		ReceiptSHA256: output.ReceiptSHA256, Receipt: append([]byte(nil), output.Receipt...),
		CandidateCaseIDs: caseIDs, MatchCount: len(caseIDs),
	}, nil
}

// runResearchCaseLocalRoles runs only deterministic local controller roles and
// stores a unique hash-bound receipt without changing the case event history.
func runResearchCaseLocalRoles(args []string, stdout, stderr io.Writer) int {
	flags := flag.NewFlagSet("research-case run-local-roles", flag.ContinueOnError)
	flags.SetOutput(stderr)
	evidenceRoot := flags.String("evidence-root", "", "private append-only controller evidence directory")
	caseID := flags.String("case-id", "", "stable case ID returned by research-case create")
	receiptRoot := flags.String("receipt-root", "", "directory for immutable local role-run receipts")
	if err := flags.Parse(args); err != nil {
		return researchCaseFlagError(err)
	}
	if flags.NArg() != 0 || strings.TrimSpace(*evidenceRoot) == "" ||
		strings.TrimSpace(*caseID) == "" || strings.TrimSpace(*receiptRoot) == "" {
		fmt.Fprintln(stderr, "research-case run-local-roles requires --evidence-root, --case-id, and --receipt-root")
		return 2
	}
	_, record, err := loadResearchCase(*evidenceRoot, *caseID)
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: load research case: %v\n", err)
		return 2
	}
	receipt, err := researchctl.RunLocalController(record, time.Now().UTC())
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: run local controller roles: %v\n", err)
		return 1
	}
	store, err := researchctl.NewLocalControllerRunStore(*receiptRoot)
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: initialize local controller receipt store: %v\n", err)
		return 1
	}
	stored, err := store.Append(record, receipt)
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: store local controller run receipt: %v\n", err)
		return 1
	}
	output := researchLocalControllerRunCLIOutput{
		SchemaVersion: researchLocalControllerRunOutputSchema,
		Action:        "RUN_LOCAL_ROLES",
		StoredReceipt: stored,
	}
	if err := json.NewEncoder(stdout).Encode(output); err != nil {
		fmt.Fprintf(stderr, "mathcase: encode local controller run receipt result: %v\n", err)
		return 1
	}
	return 0
}

func runResearchCaseTransition(action string, args []string, stdout, stderr io.Writer) int {
	flags := flag.NewFlagSet("research-case "+action, flag.ContinueOnError)
	flags.SetOutput(stderr)
	evidenceRoot := flags.String("evidence-root", "", "private append-only controller evidence directory")
	caseID := flags.String("case-id", "", "stable case ID returned by research-case create")
	reason := flags.String("reason", "", "owner-entered pause or resume reason")
	if err := flags.Parse(args); err != nil {
		return researchCaseFlagError(err)
	}
	if flags.NArg() != 0 || strings.TrimSpace(*evidenceRoot) == "" || strings.TrimSpace(*caseID) == "" || strings.TrimSpace(*reason) == "" {
		fmt.Fprintf(stderr, "research-case %s requires --evidence-root, --case-id, and --reason\n", action)
		return 2
	}
	store, record, err := loadResearchCase(*evidenceRoot, *caseID)
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: load research case: %v\n", err)
		return 2
	}
	var updated researchctl.Record
	switch action {
	case "pause":
		updated, err = record.Pause(*reason, time.Now().UTC())
	case "resume":
		updated, err = record.Resume(*reason, time.Now().UTC())
	default:
		err = errors.New("unsupported research case transition")
	}
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: record research case %s: %v\n", action, err)
		return 1
	}
	return appendResearchCase(stdout, stderr, store, strings.ToUpper(action), updated)
}

func loadResearchCase(root, caseID string) (*researchctl.Store, researchctl.Record, error) {
	store, err := researchctl.NewStore(root)
	if err != nil {
		return nil, researchctl.Record{}, err
	}
	record, err := store.Get(context.Background(), caseID)
	if err != nil {
		return nil, researchctl.Record{}, err
	}
	return store, record, nil
}

func appendResearchCase(stdout, stderr io.Writer, store *researchctl.Store, action string, updated researchctl.Record) int {
	record, receipt, err := store.Append(context.Background(), updated)
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: append research case event: %v\n", err)
		return 1
	}
	status, err := record.Status()
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: compute research case status: %v\n", err)
		return 1
	}
	output := researchCaseCLIOutput{
		SchemaVersion: researchCaseOutputSchema, Action: action, CaseID: record.CaseID,
		Binding: record.Binding, Status: status, EventSHA256: receipt.EventSHA256,
	}
	if action == "SEARCH" && len(record.Events) > 0 {
		var payload researchSearchEventPayload
		if err := json.Unmarshal(record.Events[len(record.Events)-1].Payload, &payload); err != nil {
			fmt.Fprintf(stderr, "mathcase: decode recorded graph search event: %v\n", err)
			return 1
		}
		receiptBytes, err := base64.StdEncoding.Strict().DecodeString(payload.SearchReceiptBase64)
		if err != nil {
			fmt.Fprintf(stderr, "mathcase: decode exact graph search receipt: %v\n", err)
			return 1
		}
		var receipt researchctl.KnowledgeSearchReceipt
		if err := json.Unmarshal(receiptBytes, &receipt); err != nil {
			fmt.Fprintf(stderr, "mathcase: read exact graph search receipt: %v\n", err)
			return 1
		}
		output.Search = &researchSearchCLIOutput{
			GraphScope: payload.GraphScope, GraphManifestSHA256: receipt.GraphManifestSHA256,
			GraphIndexSHA256: payload.GraphIndexSHA256, ResultSetSHA256: payload.ResultSetSHA256,
			SearchReceiptSHA256: payload.SearchReceiptSHA256, MatchedCaseIDs: receipt.MatchedCaseIDs,
			MatchCount: payload.MatchCount, StatementHashCorrectionCount: payload.StatementHashCorrectionCount,
			GraphContextSHA256: payload.GraphContextSHA256,
		}
		if payload.GraphContextBase64 != "" {
			contextBytes, err := base64.StdEncoding.Strict().DecodeString(payload.GraphContextBase64)
			if err != nil {
				fmt.Fprintf(stderr, "mathcase: decode graph context receipt: %v\n", err)
				return 1
			}
			var graphContext researchctl.KnowledgeGraphContextReceipt
			if err := json.Unmarshal(contextBytes, &graphContext); err != nil {
				fmt.Fprintf(stderr, "mathcase: read graph context receipt: %v\n", err)
				return 1
			}
			output.Search.GraphRecords = graphContext.Records
			output.Search.DependencyEdges = graphContext.DependencyEdges
			output.Search.DependencyOverlayManifestSHA256 = graphContext.DependencyOverlayManifestSHA256
			output.Search.NormalizerScriptSHA256 = graphContext.NormalizerScriptSHA256
			output.Search.NormalizerBindingStatus = graphContext.NormalizerBindingStatus
		}
	}
	return writeResearchCaseOutput(stdout, stderr, output)
}

func catalogContainsExactProblem(snapshot catalog.Snapshot, problem domain.MathProblem) bool {
	for _, item := range snapshot.Problems {
		if item.ID == problem.ID && item.InformalStatement == problem.Statement && item.LeanStatement == problem.LeanStatement {
			return true
		}
	}
	return false
}

func writeResearchCaseOutput(stdout, stderr io.Writer, output researchCaseCLIOutput) int {
	encoded, err := json.MarshalIndent(output, "", "  ")
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: encode research case output: %v\n", err)
		return 1
	}
	if _, err := fmt.Fprintln(stdout, string(encoded)); err != nil {
		return 1
	}
	return 0
}

func researchCaseFlagError(err error) int {
	if errors.Is(err, flag.ErrHelp) {
		return 0
	}
	return 2
}
