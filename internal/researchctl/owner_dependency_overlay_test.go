package researchctl

import (
	"context"
	"encoding/json"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

const (
	testDependencySourceID        = "mathcase:elementary:nat-le-trans"
	testDependencyTargetID        = "mathcase:reviewed-loop:10-nat-le-chain-transfer"
	testDependencySourceStatement = "theorem nat_le_trans : ∀ a b c : Nat, a ≤ b → b ≤ c → a ≤ c"
	testDependencyTargetStatement = "theorem nat_le_chain_transfer_candidate_r1 : ∀ a b c d : Nat, a ≤ b → b ≤ c → c ≤ d → a ≤ d"
)

func TestOwnerDependencyOverlayBindsGraphMetadataAndControllerPlan(t *testing.T) {
	graphRoot, graphPin, overlayRoot, overlayPin := writeOwnerDependencyOverlayFixture(t)
	graph, err := OpenOwnerJSONLGraphWithDependencyOverlay(graphRoot, graphPin, overlayRoot, overlayPin)
	if err != nil {
		t.Fatalf("OpenOwnerJSONLGraphWithDependencyOverlay() error = %v", err)
	}
	target := graph.byCaseID[testDependencyTargetID]
	binding := CaseBinding{
		ProblemID:             "nat-le-chain-transfer",
		StatementSHA256:       testDigest('1'),
		LeanStatementSHA256:   target.StatementSHA256,
		CatalogSnapshotSHA256: testDigest('2'),
	}
	result, err := graph.Search(context.Background(), binding)
	if err != nil {
		t.Fatalf("owner graph search() error = %v", err)
	}
	if result.MatchCount != 1 || !validSHA256(result.GraphContextSHA256) ||
		!validSHA256(result.SearchReceiptSHA256) || len(result.GraphContext) == 0 {
		t.Fatalf("owner graph search result lacks exact matches or graph context: %+v", result)
	}
	var contextReceipt KnowledgeGraphContextReceipt
	if err := decodeKnowledgeGraphContextReceipt(result.GraphContext, &contextReceipt); err != nil {
		t.Fatalf("decode graph context receipt: %v", err)
	}
	if len(contextReceipt.Records) != 2 || len(contextReceipt.DependencyEdges) != 1 ||
		contextReceipt.DependencyOverlayManifestSHA256 != overlayPin ||
		contextReceipt.DependencyOverlayEdgeFileSHA256 == "" ||
		strings.Contains(string(result.GraphContext), "private/") {
		t.Fatalf("graph context does not expose the two bound theorem records and one sanitized edge: %+v", contextReceipt)
	}
	edge := contextReceipt.DependencyEdges[0]
	if edge.SourceCaseID != testDependencySourceID || edge.TargetCaseID != testDependencyTargetID ||
		edge.SourceGraphReceiptSHA256 != testDigest('a') ||
		edge.SourceCompatibilityReceiptSHA256 != testDigest('8') ||
		edge.TargetM0AtAttemptBinding != "PENDING" || edge.TargetM0Current != "YES" ||
		edge.TargetM4Status != "NOT_PROMOTED" || !edge.TargetKernelPassed {
		t.Fatalf("dependency edge changed its evidence boundary: %+v", edge)
	}

	store, err := NewStore(filepath.Join(t.TempDir(), "evidence"))
	if err != nil {
		t.Fatal(err)
	}
	record, _, err := store.Create(context.Background(), binding, testTime(1))
	if err != nil {
		t.Fatal(err)
	}
	record, err = record.ReviewM0(ReviewYes, "human-test", binding.StatementSHA256, testTime(2))
	if err != nil {
		t.Fatal(err)
	}
	record, _, err = record.SearchKnowledge(context.Background(), graph, testTime(3))
	if err != nil {
		t.Fatalf("record exact owner search: %v", err)
	}
	if err := record.Validate(); err != nil {
		t.Fatalf("replay graph-context search event: %v", err)
	}
	plan, err := BuildControllerPlan(record, OfflineControllerPolicy())
	if err != nil {
		t.Fatalf("BuildControllerPlan() error = %v", err)
	}
	if plan.KnowledgeSearch == nil ||
		plan.KnowledgeSearch.GraphContextSHA256 == "" ||
		plan.KnowledgeSearch.DependencyOverlayManifestSHA256 != overlayPin ||
		len(plan.KnowledgeSearch.GraphRecords) != 2 ||
		len(plan.KnowledgeSearch.DependencyEdges) != 1 ||
		plan.CaseStatus.M4 != "UNASSESSED" ||
		plan.CanStartProofAttempt || plan.ExecutionStarted {
		t.Fatalf("controller plan did not preserve graph context and safety state: %+v", plan)
	}
}

func TestOwnerGraphRequiresExplicitLegacyNormalizerCompatibility(t *testing.T) {
	graphRoot, graphPin := writeOwnerGraphFixture(t, "theorem legacy_owner_target : True", false)
	manifestPath := filepath.Join(graphRoot, "manifest.json")
	manifestBytes, err := os.ReadFile(manifestPath)
	if err != nil {
		t.Fatal(err)
	}
	var manifest map[string]any
	if err := json.Unmarshal(manifestBytes, &manifest); err != nil {
		t.Fatal(err)
	}
	delete(manifest, "normalizer_script_sha256")
	legacyBytes, err := json.MarshalIndent(manifest, "", "  ")
	if err != nil {
		t.Fatal(err)
	}
	legacyBytes = append(legacyBytes, '\n')
	legacyPin := sha256Hex(legacyBytes)
	if err := os.WriteFile(manifestPath, legacyBytes, 0o600); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(graphRoot, "manifest.sha256"), []byte(legacyPin+"  manifest.json\n"), 0o600); err != nil {
		t.Fatal(err)
	}
	if _, err := OpenOwnerJSONLGraph(graphRoot, legacyPin); err == nil {
		t.Fatal("default owner graph reader accepted a missing normalizer-script pin")
	}
	legacyGraph, err := OpenOwnerJSONLGraphAllowLegacyNormalizerUnbound(graphRoot, legacyPin)
	if err != nil {
		t.Fatalf("explicit legacy owner graph reader error = %v", err)
	}
	if legacyGraph.normalizerBindingStatus != "LEGACY_NORMALIZER_HASH_UNBOUND" ||
		legacyGraph.normalizerScriptSHA256 != "" || graphPin == legacyPin {
		t.Fatalf("legacy normalizer gap was not recorded explicitly: %+v", legacyGraph)
	}
}

func TestLegacyOwnerGraphCannotQualifyAZeroMatchAsHeldOut(t *testing.T) {
	graphRoot, _ := writeOwnerGraphFixture(t, "theorem legacy_owner_target : True", false)
	manifestPath := filepath.Join(graphRoot, "manifest.json")
	manifestBytes, err := os.ReadFile(manifestPath)
	if err != nil {
		t.Fatal(err)
	}
	var manifest map[string]any
	if err := json.Unmarshal(manifestBytes, &manifest); err != nil {
		t.Fatal(err)
	}
	delete(manifest, "normalizer_script_sha256")
	legacyBytes, err := json.MarshalIndent(manifest, "", "  ")
	if err != nil {
		t.Fatal(err)
	}
	legacyBytes = append(legacyBytes, '\n')
	legacyPin := sha256Hex(legacyBytes)
	if err := os.WriteFile(manifestPath, legacyBytes, 0o600); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(graphRoot, "manifest.sha256"), []byte(legacyPin+"  manifest.json\n"), 0o600); err != nil {
		t.Fatal(err)
	}
	graph, err := OpenOwnerJSONLGraphAllowLegacyNormalizerUnbound(graphRoot, legacyPin)
	if err != nil {
		t.Fatalf("open explicitly allowed historical graph: %v", err)
	}

	record := controllerPlanTestRecord(t, true, false)
	record, _, err = record.SearchKnowledge(context.Background(), graph, testTime(3))
	if err != nil {
		t.Fatalf("record graph search: %v", err)
	}
	plan, err := BuildControllerPlan(record, OfflineControllerPolicy())
	if err != nil {
		t.Fatalf("BuildControllerPlan() error = %v", err)
	}
	if plan.KnowledgeSearch == nil || plan.KnowledgeSearch.NormalizerBindingStatus != "LEGACY_NORMALIZER_HASH_UNBOUND" ||
		plan.TransferExperiment.ExactGraphMatchCount != 0 || plan.TransferExperiment.HeldOutTargetCandidate ||
		plan.TransferExperiment.Status != "BLOCKED_TARGET_PREREQUISITES" ||
		!hasDesignBlocker(plan.TransferExperiment, "OWNER_GRAPH_NORMALIZER_BINDING_REQUIRED_FOR_HOLDOUT") ||
		!hasStageBlocker(plan.Stages[2], "OWNER_GRAPH_NORMALIZER_BINDING_REQUIRED_FOR_HOLDOUT") ||
		plan.CanStartProofAttempt || plan.ExecutionStarted || plan.CaseStatus.M4 != "UNASSESSED" {
		t.Fatalf("legacy unbound owner graph was treated as a held-out target: plan=%+v", plan)
	}
}

func TestOwnerDependencyOverlayRejectsEdgeFileDrift(t *testing.T) {
	graphRoot, graphPin, overlayRoot, overlayPin := writeOwnerDependencyOverlayFixture(t)
	edgePath := filepath.Join(overlayRoot, "dependency-edges.jsonl")
	edgeBytes, err := os.ReadFile(edgePath)
	if err != nil {
		t.Fatal(err)
	}
	edgeBytes = append(edgeBytes, []byte(" ")...)
	if err := os.WriteFile(edgePath, edgeBytes, 0o600); err != nil {
		t.Fatal(err)
	}
	if _, err := OpenOwnerJSONLGraphWithDependencyOverlay(graphRoot, graphPin, overlayRoot, overlayPin); err == nil {
		t.Fatal("dependency overlay opened after its edge file changed")
	}
}

func TestOpenOwnerDependencyOverlayStagedCandidateWhenConfigured(t *testing.T) {
	graphRoot := os.Getenv("MATHCASE_OWNER_DEPENDENCY_GRAPH_DIR")
	graphPin := os.Getenv("MATHCASE_OWNER_DEPENDENCY_GRAPH_MANIFEST_SHA256")
	overlayRoot := os.Getenv("MATHCASE_OWNER_DEPENDENCY_OVERLAY_DIR")
	overlayPin := os.Getenv("MATHCASE_OWNER_DEPENDENCY_OVERLAY_MANIFEST_SHA256")
	if graphRoot == "" || graphPin == "" || overlayRoot == "" || overlayPin == "" {
		t.Skip("set owner dependency graph and overlay pins to smoke-test the staged owner-local dependency context")
	}
	graph, err := OpenOwnerJSONLGraphWithDependencyOverlayAllowLegacyNormalizerUnbound(graphRoot, graphPin, overlayRoot, overlayPin)
	if err != nil {
		t.Fatalf("open staged owner graph and dependency overlay: %v", err)
	}
	target, ok := graph.byCaseID[testDependencyTargetID]
	if !ok {
		t.Fatalf("staged owner graph is missing %q", testDependencyTargetID)
	}
	result, err := graph.Search(context.Background(), CaseBinding{
		ProblemID:             "staged-owner-dependency-overlay-smoke",
		StatementSHA256:       testDigest('e'),
		LeanStatementSHA256:   target.StatementSHA256,
		CatalogSnapshotSHA256: testDigest('f'),
	})
	if err != nil || result.MatchCount != 1 || !validSHA256(result.GraphContextSHA256) {
		t.Fatalf("staged graph search = (%+v, %v), want one exact target and a hash-bound context", result, err)
	}
	var contextReceipt KnowledgeGraphContextReceipt
	if err := decodeKnowledgeGraphContextReceipt(result.GraphContext, &contextReceipt); err != nil {
		t.Fatalf("decode staged graph context: %v", err)
	}
	if len(contextReceipt.Records) != 2 || len(contextReceipt.DependencyEdges) != 1 ||
		contextReceipt.DependencyEdges[0].SourceCaseID != testDependencySourceID ||
		contextReceipt.NormalizerBindingStatus != "LEGACY_NORMALIZER_HASH_UNBOUND" ||
		contextReceipt.NormalizerScriptSHA256 != "" {
		t.Fatalf("staged dependency metadata = %+v", contextReceipt)
	}
}

func writeOwnerDependencyOverlayFixture(t *testing.T) (string, string, string, string) {
	t.Helper()
	sourceReceipt := testDigest('a')
	targetReceipt := testDigest('b')
	sourceArtifact := testDigest('c')
	sourceStatementSHA := sha256Hex([]byte(testDependencySourceStatement))
	targetStatementSHA := sha256Hex([]byte(testDependencyTargetStatement))
	rows := []map[string]any{
		{
			"case_id":              testDependencySourceID,
			"lean_statement_exact": testDependencySourceStatement,
			"statement_sha256":     sourceStatementSHA,
			"statement_hash_basis": ownerGraphHashBasis,
			"lean_status":          "PASSED_LOCAL_SEALED_CHECK",
			"axioms":               []string{},
			"receipt":              map[string]any{"path": "private/source-receipt.json", "sha256": sourceReceipt},
			"source":               map[string]any{"proof_source_sha256": testDigest('d')},
			"dependencies":         map[string]any{"compiled_artifact_sha256": sourceArtifact},
			"m0_status":            "YES",
			"m4_status":            "CANDIDATE_ONLY_UNCHANGED",
			"novelty_status":       "NOT_CLAIMED",
		},
		{
			"case_id":              testDependencyTargetID,
			"lean_statement_exact": testDependencyTargetStatement,
			"statement_sha256":     targetStatementSHA,
			"statement_hash_basis": ownerGraphHashBasis,
			"lean_status":          "PASSED_CANDIDATE_ONLY",
			"axioms":               []string{},
			"receipt":              map[string]any{"path": "private/target-receipt.json", "sha256": targetReceipt},
			"source":               map[string]any{"proof_candidate_sha256": testDigest('e')},
			"dependencies":         map[string]any{"required_imports": []string{"MathCaseCandidate"}},
			"m0_status":            "YES",
			"m4_status":            "NOT_PROMOTED",
			"novelty_status":       "NOT_CLAIMED",
		},
	}
	var indexBytes []byte
	graphRowHashes := make(map[string]string, len(rows))
	for _, row := range rows {
		encoded, err := json.Marshal(row)
		if err != nil {
			t.Fatal(err)
		}
		line := append(append([]byte{}, encoded...), '\n')
		caseID, ok := row["case_id"].(string)
		if !ok {
			t.Fatal("fixture owner graph row has no string case ID")
		}
		graphRowHashes[caseID] = sha256Hex(encoded)
		indexBytes = append(indexBytes, line...)
	}
	attempts := []byte("{\"attempt_id\":\"failed-1\",\"status\":\"FAILED_NOT_A_PROOF\"}\n")
	graphRoot := t.TempDir()
	graphManifest := validOwnerGraphManifest(indexBytes, attempts, nil)
	graphManifest.RecordCount = len(rows)
	writeOwnerGraphFiles(t, graphRoot, indexBytes, attempts, graphManifest)
	graphManifestBytes, err := os.ReadFile(filepath.Join(graphRoot, "manifest.json"))
	if err != nil {
		t.Fatal(err)
	}
	graphPin := sha256Hex(graphManifestBytes)

	sourceCompatibilityReceipt := testDigest('8')
	evidenceFile := func(path, digest string) ownerDependencyEvidenceFile {
		return ownerDependencyEvidenceFile{Path: path, SHA256: digest}
	}
	evidence, err := json.Marshal(ownerDependencyEdgeEvidence{
		BaseGraphIndex:             evidenceFile("owner/index.jsonl", graphManifest.IndexSHA256),
		BaseGraphManifest:          evidenceFile("owner/manifest.json", graphPin),
		LocatorReconciliation:      evidenceFile("owner/locator.json", testDigest('7')),
		SourceCompatibilityReceipt: evidenceFile("owner/source-compat.json", sourceCompatibilityReceipt),
		SourceGraphReceipt:         evidenceFile("owner/source-graph-receipt.json", sourceReceipt),
		SourceGraphRowSHA256:       graphRowHashes[testDependencySourceID],
		SourceImportPacket:         evidenceFile("owner/source-import.json", testDigest('6')),
		TargetAttemptBinding:       evidenceFile("owner/target-binding.json", testDigest('5')),
		TargetGraphRowSHA256:       graphRowHashes[testDependencyTargetID],
		TargetImportPacket:         evidenceFile("owner/target-import.json", testDigest('4')),
		TargetM0Packet:             evidenceFile("owner/target-m0.md", testDigest('3')),
		TargetProofCandidate:       evidenceFile("owner/target-proof.lean", testDigest('2')),
		TargetReceipt:              evidenceFile("owner/target-receipt.json", targetReceipt),
	})
	if err != nil {
		t.Fatal(err)
	}
	edge := ownerDependencyEdgeRecord{
		Schema:                   ownerDependencyEdgeSchema,
		ClaimBoundary:            "One checked imported-lemma reuse instance; no transfer or novelty claim.",
		EdgeID:                   "mathcase:dependency:nat-le-trans-to-nat-le-chain-transfer:r1",
		EdgeKind:                 "CHECKED_IMPORTED_LEMMA_USED_BY_CHECKED_CONSUMER",
		Evidence:                 evidence,
		ImportedDeclaration:      "mathcase_candidate",
		ImportedModule:           "MathCaseCandidate",
		NoveltyStatus:            "NOT_CLAIMED",
		Relation:                 "The consumer imports the compiled Nat.le_trans compatibility lemma and uses it twice.",
		SourceArtifactSHA256:     sourceArtifact,
		SourceCaseID:             testDependencySourceID,
		SourceLeanReceiptSHA256:  sourceCompatibilityReceipt,
		SourceM4Status:           "CANDIDATE_ONLY_UNCHANGED",
		SourceStatementExact:     testDependencySourceStatement,
		SourceStatementSHA256:    sourceStatementSHA,
		TargetCaseID:             testDependencyTargetID,
		TargetKernelPassed:       true,
		TargetLeanReceiptSHA256:  targetReceipt,
		TargetM0AtAttemptBinding: "PENDING",
		TargetM0Current:          "YES",
		TargetM4Status:           "NOT_PROMOTED",
		TargetObservedAxioms:     []string{},
		TargetStatementExact:     testDependencyTargetStatement,
		TargetStatementSHA256:    targetStatementSHA,
	}
	edgeBytes, err := json.Marshal(edge)
	if err != nil {
		t.Fatal(err)
	}
	edgeBytes = append(edgeBytes, '\n')
	summary := map[string]any{
		"schema":                     ownerDependencyAuditSchema,
		"status":                     ownerDependencyOverlayStatus,
		"base_graph_manifest_sha256": graphPin,
		"base_graph_index_sha256":    graphManifest.IndexSHA256,
		"base_graph_unchanged":       true,
		"base_graph_explicit_dependency_edge_count": 0,
		"validated_overlay_edge_count":              1,
		"edge_file_sha256":                          sha256Hex(edgeBytes),
		"source_case_id":                            testDependencySourceID,
		"target_case_id":                            testDependencyTargetID,
		"m0_at_attempt_binding":                     "PENDING",
		"m0_current":                                "YES",
		"m4_promotions":                             0,
		"external_calls":                            0,
		"cost_usd":                                  0,
		"public_export":                             false,
		"limitation":                                "One checked-lemma reuse instance only.",
	}
	summaryBytes, err := json.MarshalIndent(summary, "", "  ")
	if err != nil {
		t.Fatal(err)
	}
	summaryBytes = append(summaryBytes, '\n')
	overlayManifest := ownerDependencyOverlayManifest{
		Schema:                  ownerDependencyOverlaySchema,
		Status:                  ownerDependencyOverlayStatus,
		CreatedAtLocal:          "2026-11-14T21:23:53-05:00",
		BuilderScriptSHA256:     testDigest('9'),
		BaseGraphManifestSHA256: graphPin,
		BaseGraphIndexSHA256:    graphManifest.IndexSHA256,
		EdgeCount:               1,
		EdgeFileSHA256:          sha256Hex(edgeBytes),
		SummarySHA256:           sha256Hex(summaryBytes),
		M4Promotions:            0,
		ExternalCalls:           0,
		CostUSD:                 0,
		PublicExport:            false,
	}
	overlayManifestBytes, err := json.MarshalIndent(overlayManifest, "", "  ")
	if err != nil {
		t.Fatal(err)
	}
	overlayManifestBytes = append(overlayManifestBytes, '\n')
	overlayRoot := t.TempDir()
	for name, data := range map[string][]byte{
		"manifest.json":          overlayManifestBytes,
		"dependency-edges.jsonl": edgeBytes,
		"summary.json":           summaryBytes,
	} {
		if err := os.WriteFile(filepath.Join(overlayRoot, name), data, 0o600); err != nil {
			t.Fatal(err)
		}
	}
	return graphRoot, graphPin, overlayRoot, sha256Hex(overlayManifestBytes)
}
