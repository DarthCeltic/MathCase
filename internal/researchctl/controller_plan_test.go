package researchctl

import (
	"context"
	"encoding/json"
	"path/filepath"
	"testing"
)

func TestBuildControllerPlanBindsGraphAndFailsClosedUnderOfflinePolicy(t *testing.T) {
	record := controllerPlanTestRecord(t, true, true)
	plan, err := BuildControllerPlan(record, OfflineControllerPolicy())
	if err != nil {
		t.Fatalf("BuildControllerPlan() error = %v", err)
	}
	if plan.SchemaVersion != ControllerPlanSchemaVersion || plan.Mode != "READ_ONLY_PLAN" ||
		plan.CaseID != record.CaseID || plan.CaseStatus.M0 != string(ReviewYes) || plan.CaseStatus.M4 != "UNASSESSED" ||
		plan.CanStartProofAttempt || plan.ExecutionStarted {
		t.Fatalf("controller plan identity or safety state = %+v", plan)
	}
	if plan.KnowledgeSearch == nil || plan.KnowledgeSearch.GraphScope != GraphScopePublic ||
		plan.KnowledgeSearch.MatchedCaseIDs == nil || len(plan.KnowledgeSearch.MatchedCaseIDs) != 3 ||
		plan.KnowledgeSearch.MatchedCaseIDs[0] != "prior:a" ||
		plan.KnowledgeSearch.EventSHA256 != record.Events[2].EventHash {
		t.Fatalf("controller graph binding = %+v", plan.KnowledgeSearch)
	}
	if len(plan.Stages) != 5 || plan.Stages[0].Role != RoleProposer ||
		plan.Stages[1].Role != RoleAdversarialChecker || plan.Stages[2].Role != RoleExperimentDesigner ||
		plan.Stages[3].Role != RoleFormalizationWorker || plan.Stages[4].Role != RoleEvidenceAuditor {
		t.Fatalf("controller role order = %+v", plan.Stages)
	}
	for _, stage := range plan.Stages[:4] {
		if stage.State != ControllerStageBlocked || len(stage.Blockers) == 0 {
			t.Fatalf("offline stage is not blocked: %+v", stage)
		}
	}
	if plan.Stages[0].Blockers[0] != "LOCAL_MODEL_CALLS_DISABLED" ||
		plan.Stages[1].Blockers[0] != "LOCAL_MODEL_CALLS_DISABLED" ||
		plan.Stages[3].Blockers[0] != "LEAN_RUNS_DISABLED" {
		t.Fatalf("unexpected offline role blockers = %+v", plan.Stages)
	}
	if plan.Stages[2].Evidence != "LOCAL_GRAPH_BOUND_TRANSFER_PROTOCOL_DRAFT_GENERATED; EXECUTION_NOT_STARTED" ||
		!hasStageBlocker(plan.Stages[2], "EXACT_GRAPH_MATCH_TARGET_NOT_HELD_OUT") ||
		!hasStageBlocker(plan.Stages[2], "RELATED_LEMMA_RETRIEVAL_NOT_WIRED_EXACT_LOOKUP_ONLY") ||
		!hasStageBlocker(plan.Stages[2], "POLICY_WALL_TIME_BELOW_TRANSFER_REQUIREMENT") ||
		!hasStageBlocker(plan.Stages[2], "POLICY_CANDIDATE_CAP_BELOW_TRANSFER_REQUIREMENT") ||
		!hasStageBlocker(plan.Stages[2], "POLICY_LEAN_ATTEMPT_CAP_BELOW_TRANSFER_REQUIREMENT") {
		t.Fatalf("experiment designer did not expose the expected readiness blockers: %+v", plan.Stages[2])
	}
	if plan.TransferExperiment.SchemaVersion != ControllerTransferExperimentSchemaVersion ||
		plan.TransferExperiment.ExactGraphMatchCount != 3 || plan.TransferExperiment.HeldOutTargetCandidate ||
		plan.TransferExperiment.ExecutionAuthorized || plan.TransferExperiment.CanStartProofAttempt ||
		plan.TransferExperiment.M0ReviewEventSHA256 != record.Events[1].EventHash ||
		plan.TransferExperiment.M0PacketSHA256 != testDigest('5') ||
		len(plan.TransferExperiment.Arms) != 2 ||
		plan.TransferExperiment.EqualWallTimeBudgetSeconds != 600 ||
		plan.TransferExperiment.EqualCandidateCapPerArm != 64 ||
		plan.TransferExperiment.EqualLeanAttemptCapPerArm != 1 {
		t.Fatalf("transfer design is not correctly bound or remains executable: %+v", plan.TransferExperiment)
	}
	designPreimage := plan.TransferExperiment
	designID := designPreimage.DesignID
	designPreimage.DesignID = ""
	preimage, err := json.Marshal(designPreimage)
	if err != nil || designID != "tx-"+sha256Hex(preimage) {
		t.Fatalf("transfer design ID does not bind its complete preimage: id=%q err=%v", designID, err)
	}
	if plan.Stages[4].State != ControllerStagePassed ||
		plan.Stages[4].Evidence != "PASS_RECORD_VALIDATION_AND_STATUS_REPLAY" {
		t.Fatalf("local evidence audit stage = %+v", plan.Stages[4])
	}
}

func TestBuildControllerPlanDraftsHeldOutProtocolButBlocksExactOnlyRetrieval(t *testing.T) {
	record := controllerPlanTestRecord(t, true, false)
	record, _, err := record.SearchKnowledge(context.Background(), noMatchControllerGraph{t: t}, testTime(3))
	if err != nil {
		t.Fatalf("SearchKnowledge() error = %v", err)
	}
	plan, err := BuildControllerPlan(record, OfflineControllerPolicy())
	if err != nil {
		t.Fatalf("BuildControllerPlan() error = %v", err)
	}
	design := plan.TransferExperiment
	if !design.HeldOutTargetCandidate || design.ExactGraphMatchCount != 0 ||
		design.Status != "BLOCKED_RETRIEVAL_OR_WORKERS" || design.ExecutionAuthorized ||
		!hasDesignBlocker(design, "RELATED_LEMMA_RETRIEVAL_NOT_WIRED_EXACT_LOOKUP_ONLY") ||
		!hasDesignBlocker(design, "LOCAL_MODEL_CALLS_DISABLED") ||
		!hasDesignBlocker(design, "LEAN_RUNS_DISABLED") ||
		!hasDesignBlocker(design, "POLICY_WALL_TIME_BELOW_TRANSFER_REQUIREMENT") ||
		!hasDesignBlocker(design, "POLICY_CANDIDATE_CAP_BELOW_TRANSFER_REQUIREMENT") ||
		!hasDesignBlocker(design, "POLICY_LEAN_ATTEMPT_CAP_BELOW_TRANSFER_REQUIREMENT") ||
		!hasDesignBlocker(design, "LEAN_SNAPSHOT_SHA256_REQUIRED") {
		t.Fatalf("held-out protocol readiness = %+v", design)
	}
	if plan.Stages[2].State != ControllerStageBlocked || plan.ExecutionStarted ||
		plan.CanStartProofAttempt || plan.CaseStatus.M4 != "UNASSESSED" {
		t.Fatalf("read-only protocol draft started work or changed M4: %+v", plan)
	}
}

func TestTransferDesignBlocksPolicyBelowPerArmBudgetsAndAcceptsExactLimits(t *testing.T) {
	record := controllerPlanTestRecord(t, true, false)
	record, _, err := record.SearchKnowledge(context.Background(), noMatchControllerGraph{t: t}, testTime(3))
	if err != nil {
		t.Fatalf("SearchKnowledge() error = %v", err)
	}

	for _, tc := range []struct {
		name                 string
		maxWallTime          int
		maxCandidates        int
		maxLeanAttempts      int
		wantWallBlocker      bool
		wantCandidateBlocker bool
		wantLeanBlocker      bool
	}{
		{name: "one second short", maxWallTime: 599, maxCandidates: 64, maxLeanAttempts: 1, wantWallBlocker: true},
		{name: "exact wall time", maxWallTime: 600, maxCandidates: 64, maxLeanAttempts: 1},
		{name: "one candidate short", maxWallTime: 600, maxCandidates: 63, maxLeanAttempts: 1, wantCandidateBlocker: true},
		{name: "no attempt allowance", maxWallTime: 600, maxCandidates: 64, maxLeanAttempts: 0, wantLeanBlocker: true},
	} {
		t.Run(tc.name, func(t *testing.T) {
			policy := OfflineControllerPolicy()
			policy.Mode = "LOCAL_WORKERS_PENDING"
			policy.AllowLeanRuns = true
			policy.MaxLeanAttempts = tc.maxLeanAttempts
			policy.MaxCandidates = tc.maxCandidates
			policy.MaxWallTimeSeconds = tc.maxWallTime
			plan, err := BuildControllerPlan(record, policy)
			if err != nil {
				t.Fatalf("BuildControllerPlan() error = %v", err)
			}
			design := plan.TransferExperiment
			if hasDesignBlocker(design, "POLICY_WALL_TIME_BELOW_TRANSFER_REQUIREMENT") != tc.wantWallBlocker ||
				hasDesignBlocker(design, "POLICY_CANDIDATE_CAP_BELOW_TRANSFER_REQUIREMENT") != tc.wantCandidateBlocker ||
				hasDesignBlocker(design, "POLICY_LEAN_ATTEMPT_CAP_BELOW_TRANSFER_REQUIREMENT") != tc.wantLeanBlocker {
				t.Fatalf("transfer design policy blockers = %v", design.Blockers)
			}
			if design.EqualWallTimeBudgetSeconds != 600 || design.EqualCandidateCapPerArm != 64 ||
				design.EqualLeanAttemptCapPerArm != 1 || design.ExecutionAuthorized ||
				plan.ExecutionStarted || plan.CanStartProofAttempt || plan.CaseStatus.M4 != "UNASSESSED" {
				t.Fatalf("design altered its preregistered budget or crossed an execution/gate boundary: %+v", design)
			}
		})
	}
}

type noMatchControllerGraph struct{ t *testing.T }

func (g noMatchControllerGraph) Search(_ context.Context, binding CaseBinding) (KnowledgeSearchResult, error) {
	return testKnowledgeSearch(g.t, binding, testDigest('4'), testDigest('6'), nil), nil
}

func hasStageBlocker(stage ControllerStage, wanted string) bool {
	for _, blocker := range stage.Blockers {
		if blocker == wanted {
			return true
		}
	}
	return false
}

func hasDesignBlocker(design ControllerTransferExperiment, wanted string) bool {
	for _, blocker := range design.Blockers {
		if blocker == wanted {
			return true
		}
	}
	return false
}

func TestBuildControllerPlanReportsMissingReviewOrGraphWithoutStartingWork(t *testing.T) {
	for _, tc := range []struct {
		name        string
		reviewed    bool
		searched    bool
		wantBlocker string
	}{
		{name: "missing review", reviewed: false, searched: false, wantBlocker: "M0_REVIEW_YES_REQUIRED"},
		{name: "missing graph search", reviewed: true, searched: false, wantBlocker: "EXACT_KNOWLEDGE_GRAPH_SEARCH_REQUIRED"},
	} {
		t.Run(tc.name, func(t *testing.T) {
			record := controllerPlanTestRecord(t, tc.reviewed, tc.searched)
			plan, err := BuildControllerPlan(record, OfflineControllerPolicy())
			if err != nil {
				t.Fatalf("BuildControllerPlan() error = %v", err)
			}
			if plan.CanStartProofAttempt || plan.ExecutionStarted || plan.CaseStatus.M4 != "UNASSESSED" {
				t.Fatalf("blocked plan crossed an execution or dossier boundary: %+v", plan)
			}
			for _, stage := range plan.Stages[:4] {
				if stage.State != ControllerStageBlocked || !containsString(stage.Blockers, tc.wantBlocker) {
					t.Fatalf("role %s blockers = %v, want %s", stage.Role, stage.Blockers, tc.wantBlocker)
				}
			}
		})
	}
}

func TestBuildControllerPlanRejectsUnboundedOrContradictoryPolicy(t *testing.T) {
	record := controllerPlanTestRecord(t, true, true)
	for _, policy := range []ControllerPolicy{
		{Mode: "test", AllowProviderCalls: false, MaxProviderCalls: 1},
		{Mode: "test", AllowLeanRuns: false, MaxLeanAttempts: 1},
		{Mode: "test", MaxLeanAttempts: 2},
		{Mode: "test", AllowLocalModelCalls: true, MaxLocalModelCalls: MaxControllerRoleCalls + 1},
		{Mode: "test", AllowProviderCalls: true, AllowNetwork: true, MaxProviderCalls: MaxControllerRoleCalls + 1},
		{Mode: "test", AllowProviderCalls: true, AllowNetwork: true, MaxProviderSpendMicros: MaxControllerPlanSpendMicros + 1},
		{Mode: "test", MaxCandidates: 65},
		{Mode: "test", MaxWallTimeSeconds: 3601},
	} {
		if _, err := BuildControllerPlan(record, policy); err == nil {
			t.Fatalf("BuildControllerPlan(%+v) succeeded with invalid policy", policy)
		}
	}
}

func TestBuildControllerPlanNeverRunsModelOrLeanWorkersWhenPolicyAllowsThem(t *testing.T) {
	record := controllerPlanTestRecord(t, true, true)
	policy := OfflineControllerPolicy()
	policy.Mode = "LOCAL_WORKERS_PENDING"
	policy.AllowLocalModelCalls = true
	policy.MaxLocalModelCalls = 2
	policy.AllowLeanRuns = true
	policy.MaxLeanAttempts = 1
	plan, err := BuildControllerPlan(record, policy)
	if err != nil {
		t.Fatalf("BuildControllerPlan() error = %v", err)
	}
	if plan.ExecutionStarted || plan.CanStartProofAttempt {
		t.Fatalf("read-only plan invoked a worker: %+v", plan)
	}
	if plan.Stages[0].Blockers[0] != "MODEL_ROLE_WORKER_NOT_WIRED" ||
		plan.Stages[1].Blockers[0] != "MODEL_ROLE_WORKER_NOT_WIRED" ||
		plan.Stages[3].Blockers[0] != "SEPARATE_ATTEMPT_AUTHORIZATION_REQUIRED" {
		t.Fatalf("capability plan failed closed: %+v", plan.Stages)
	}
}

func controllerPlanTestRecord(t *testing.T, reviewed, searched bool) Record {
	t.Helper()
	store, err := NewStore(filepath.Join(t.TempDir(), "evidence"))
	if err != nil {
		t.Fatal(err)
	}
	record, _, err := store.Create(context.Background(), testBinding(), testTime(1))
	if err != nil {
		t.Fatal(err)
	}
	if reviewed {
		record, err = record.ReviewM0(ReviewYes, "human-test", testDigest('5'), testTime(2))
		if err != nil {
			t.Fatal(err)
		}
		record = appendStored(t, store, record)
	}
	if searched {
		var eventHash string
		record, eventHash, err = record.SearchKnowledge(context.Background(), &fixedGraph{}, testTime(3))
		if err != nil {
			t.Fatal(err)
		}
		if eventHash == "" {
			t.Fatal("SearchKnowledge() returned an empty event hash")
		}
		record = appendStored(t, store, record)
	}
	return record
}

func containsString(values []string, want string) bool {
	for _, value := range values {
		if value == want {
			return true
		}
	}
	return false
}
