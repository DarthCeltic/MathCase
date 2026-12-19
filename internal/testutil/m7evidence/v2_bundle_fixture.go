// Package m7evidence builds deterministic, explicitly synthetic V2 evidence
// fixtures for integrity-path tests. Its artifacts never represent learner
// observations or accepted role reviews.
package m7evidence

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"testing/fstest"
	"time"

	"github.com/DarthCeltic/MathCase/internal/budget"
	"github.com/DarthCeltic/MathCase/internal/domain"
	"github.com/DarthCeltic/MathCase/internal/expositor"
)

type V2BundleFixture struct {
	EvidenceFS     fstest.MapFS
	Bundle         expositor.Bundle
	Policy         expositor.EvaluationPolicy
	WordLimits     expositor.WordLimits
	Reviews        map[domain.AudienceTier]expositor.TierEvaluation
	ManifestPaths  map[domain.AudienceTier]string
	StudentTaskSet domain.M7StudentTaskSetV1

	principalPrefix      string
	authorProviderCallID string
}

// V2BundleOptions binds a synthetic fixture to values chosen by the caller. The zero value
// reproduces NewSyntheticV2BundleFixtureForProblem exactly.
type V2BundleOptions struct {
	// ProofSHA256, when set, replaces the fixture's stand-in proof digest so the bundle and every
	// evidence context bind to the caller's proof.
	ProofSHA256 string
	// PrincipalPrefix, when set, replaces the "principal-" prefix of the synthetic role principals.
	PrincipalPrefix string
	// AuthorProviderCallID, when set, is recorded on the author run receipt so a cost receipt for the same
	// provider call can be reconciled with it.
	AuthorProviderCallID string
	// TierSpecificExpositions gives the high-school and associate tiers a seven-section text and every tier its
	// own frozen task set and manifest task-set path, as a real five-tier run would; StudentTaskSet holds the
	// high-school set. The default shares one frozen text across all tiers.
	TierSpecificExpositions bool
}

// NewSyntheticV2BundleFixture creates five internally consistent V2 tier
// manifests using empty learner responses and synthetic run identities.
func NewSyntheticV2BundleFixture() (*V2BundleFixture, error) {
	return NewSyntheticV2BundleFixtureForProblem("source-identity", "fixture")
}

// NewSyntheticV2BundleFixtureForProblem creates a distinct synthetic fixture
// for persistence binding tests.
func NewSyntheticV2BundleFixtureForProblem(problemID, variant string) (*V2BundleFixture, error) {
	return NewSyntheticV2BundleFixtureWithOptions(problemID, variant, V2BundleOptions{})
}

// NewSyntheticV2BundleFixtureWithOptions is NewSyntheticV2BundleFixtureForProblem with caller-chosen bindings.
func NewSyntheticV2BundleFixtureWithOptions(problemID, variant string, options V2BundleOptions) (*V2BundleFixture, error) {
	if strings.TrimSpace(problemID) == "" || strings.TrimSpace(variant) == "" {
		return nil, fmt.Errorf("m7evidence: synthetic problem and variant identifiers are required")
	}
	fixture := &V2BundleFixture{
		EvidenceFS: fstest.MapFS{}, Policy: expositor.EvaluationPolicy{
			Version: "synthetic-plumbing-policy-v1", MinimumRoundTripScore: 0.7,
			MinimumCanonScore: 0.7, MaximumNgramOverlap: 0, MaximumStructureOverlap: 0,
			TransferWeight: 0.7, ProgressWeight: 0.1, LengthExponent: 1,
		},
		WordLimits: expositor.WordLimits{
			domain.TierHighSchool: 100, domain.TierAssociate: 100, domain.TierBachelor: 100,
			domain.TierMaster: 100, domain.TierDoctorate: 100,
		},
		Reviews:         make(map[domain.AudienceTier]expositor.TierEvaluation, 5),
		ManifestPaths:   make(map[domain.AudienceTier]string, 5),
		principalPrefix: "principal-",
	}
	if options.PrincipalPrefix != "" {
		fixture.principalPrefix = options.PrincipalPrefix
	}
	fixture.authorProviderCallID = options.AuthorProviderCallID
	fixture.Bundle = syntheticBundle(problemID, variant)
	if options.TierSpecificExpositions {
		for index := range fixture.Bundle.Tiers {
			switch fixture.Bundle.Tiers[index].Tier {
			case domain.TierHighSchool:
				fixture.Bundle.Tiers[index].AssertedSteps = []string{"The inference is explicit."}
			case domain.TierAssociate:
				fixture.Bundle.Tiers[index].WorkedVariant = "The inference is explicit."
			}
		}
	}
	if options.ProofSHA256 != "" {
		fixture.Bundle.ProofSHA256 = options.ProofSHA256
	}
	set, setBytes, sourceFiles, err := syntheticTaskSet(problemID, fixture.Bundle.Tiers[0].Render())
	if err != nil {
		return nil, err
	}
	fixture.StudentTaskSet = set
	for name, data := range sourceFiles {
		fixture.put(name, data)
	}
	policySHA, err := fixture.Policy.Digest()
	if err != nil {
		return nil, err
	}
	limitsSHA, err := fixture.WordLimits.Digest()
	if err != nil {
		return nil, err
	}
	fixture.put("frozen/task-set.json", setBytes)
	for _, output := range fixture.Bundle.Tiers {
		contextValue, err := outputContext(fixture.Bundle, output, policySHA, limitsSHA, fixture.WordLimits[output.Tier])
		if err != nil {
			return nil, err
		}
		review := syntheticReview(fixture.Bundle, output, fixture.Policy, contextValue)
		suffix := strings.ToLower(string(output.Tier))
		review.RoundTrip.EvidenceID = variant + "-roundtrip-" + suffix
		review.Canon.EvidenceID = variant + "-canon-" + suffix
		review.Leakage.EvidenceID = variant + "-leakage-" + suffix
		review.Student.EvidenceID = variant + "-student-" + suffix
		roles, err := fixture.addRoles(output, contextValue, review, policySHA, limitsSHA)
		if err != nil {
			return nil, err
		}
		tierSet, tierSetPath := set, "frozen/task-set.json"
		if options.TierSpecificExpositions {
			var tierSetBytes []byte
			var tierFiles map[string][]byte
			tierSet, tierSetBytes, tierFiles, err = syntheticTaskSet(problemID, output.Render())
			if err != nil {
				return nil, err
			}
			for name, data := range tierFiles {
				fixture.put(name, data)
			}
			tierSetPath = "frozen/task-set-" + strings.ToLower(string(output.Tier)) + ".json"
			fixture.put(tierSetPath, tierSetBytes)
			if output.Tier == domain.TierHighSchool {
				fixture.StudentTaskSet = tierSet
			}
		}
		captures, err := fixture.addStudentCaptures(tierSet, contextValue, output, variant)
		if err != nil {
			return nil, err
		}
		manifestPath := "tiers/" + strings.ToLower(string(output.Tier)) + "/manifest.json"
		manifest, err := assembleManifest(fixture.EvidenceFS, tierSet, tierSetPath, contextValue, manifestPath, roles, captures)
		if err != nil {
			return nil, err
		}
		for name, data := range manifest {
			fixture.put(name, data)
		}
		var decoded domain.M7EvidenceManifestV2
		if err := json.Unmarshal(manifest[manifestPath], &decoded); err != nil {
			return nil, err
		}
		review.Student.EvidenceID = decoded.StudentEvidenceID
		fixture.Reviews[output.Tier] = review
		fixture.ManifestPaths[output.Tier] = manifestPath
	}
	return fixture, nil
}

func (f *V2BundleFixture) put(name string, data []byte) {
	f.EvidenceFS[name] = &fstest.MapFile{Data: append([]byte(nil), data...)}
}

func syntheticBundle(problemID, variant string) expositor.Bundle {
	common := expositor.TierOutput{
		AssumedBackground: []string{"natural number arithmetic"},
		CoreInsightID:     "prime-divisibility", Motivation: "A square carries repeated factors.",
		WhyNotObvious:       "The factorization is hidden in the square.",
		CoreInsightSentence: "Primality exposes the repeated factor.",
		ProofNarrative:      "Apply the prime divisibility lemma to the square.",
		Example:             "The same inference applies at two in " + variant + ".", StoppingPoint: "This is a known result.",
	}
	outputs := make([]expositor.TierOutput, 0, 5)
	for _, tier := range []domain.AudienceTier{domain.TierHighSchool, domain.TierAssociate, domain.TierBachelor, domain.TierMaster, domain.TierDoctorate} {
		output := common
		output.Tier = tier
		switch tier {
		case domain.TierHighSchool:
			output.AssertedSteps = []string{"The inference is explicit.\n\nThe proof is known."}
		case domain.TierAssociate:
			output.WorkedVariant = "The inference is explicit.\n\nThe proof is known."
		case domain.TierBachelor:
			output.BoundaryCase, output.MissingHypothesis = "The inference is explicit.", "The proof is known."
		case domain.TierMaster:
			output.PreciseLemmas, output.TextbookComparison = []string{"The inference is explicit."}, "The proof is known."
		case domain.TierDoctorate:
			output.AlternativesRejected, output.TransferTargets = []string{"The inference is explicit."}, []string{"The proof is known."}
		}
		outputs = append(outputs, output)
	}
	return expositor.Bundle{
		AuthorCallID: "synthetic-author-call-" + variant, ProblemID: problemID,
		ProofSHA256:         digest([]byte("synthetic-prime-to-sqrt2-proof")),
		CanonSnapshotSHA256: digest([]byte("synthetic-canon-snapshot")),
		ExpositorModelID:    "synthetic-author-model", ExpositorVersion: "fixture-v1", Tiers: outputs,
	}
}

func syntheticTaskSet(problemID, exposition string) (domain.M7StudentTaskSetV1, []byte, map[string][]byte, error) {
	files := make(map[string][]byte)
	statement := "Every natural number equals itself."
	leanStatement := "∀ n : Nat, n = n"
	statementSHA, err := domain.ProblemStatementDigest(problemID, statement, leanStatement)
	if err != nil {
		return domain.M7StudentTaskSetV1{}, nil, nil, err
	}
	source := []byte("theorem identity : ∀ n : Nat, n = n := by intro n; rfl\n")
	keyProof := "by intro n; rfl"
	keys := domain.M7StudentAnswerKeySetV1{SchemaVersion: "mathcase-m7-student-answer-keys-v1"}
	checks := domain.M7StudentAnswerKeyCheckSetV1{
		SchemaVersion: "mathcase-m7-calibration-answer-key-check-v1",
		Status:        "ALL_FROZEN_KEYS_PASSED_QUALIFIED_WARM_LEAN", Checks: []domain.M7StudentAnswerKeyCheckV1{},
	}
	items := make([]domain.M7StudentTaskItemV1, 0, 2)
	tasks := make([]domain.M7StudentTaskV1, 0, 2)
	for index, row := range []struct {
		id    string
		class domain.M7StudentTaskClass
	}{{"target-task", domain.M7StudentTarget}, {"transfer-task", domain.M7StudentTransfer}} {
		decl := "theorem " + row.id
		taskSource := []byte(fmt.Sprintf("%s : ∀ n : Nat, n = n := by intro n; rfl\n", decl))
		files["source/"+row.id+".lean"] = taskSource
		itemProblemID := row.id
		itemStatement := "Prove the identity statement for every natural number."
		itemLean := fmt.Sprintf("%s : ∀ n : Nat, n = n", decl)
		itemStatementSHA, err := domain.ProblemStatementDigest(itemProblemID, itemStatement, itemLean)
		if err != nil {
			return domain.M7StudentTaskSetV1{}, nil, nil, err
		}
		item := domain.M7StudentTaskItemV1{
			ID: "proof", Prompt: itemLean, ProblemID: itemProblemID, Statement: itemStatement,
			LeanStatement: itemLean, SourcePath: "source/" + row.id + ".lean", SourceSHA256: digest(taskSource),
			SourceDecl: decl, StatementSHA256: itemStatementSHA, Points: 1,
		}
		items = append(items, item)
		tasks = append(tasks, domain.M7StudentTaskV1{
			ID: row.id, TaskClass: row.class, SourceDeclaration: decl,
			Prompt: "Return only a Lean proof term.", Items: []domain.M7StudentTaskItemV1{item},
		})
		keys.Keys = append(keys.Keys, domain.M7StudentAnswerKeyV1{TaskID: row.id, ItemID: "proof", Proof: keyProof})
		receipt := []byte(fmt.Sprintf(`{"evidence_id":"key-%d","problem_id":%q,"input_proof":%q,"kernel_passed":true,"axioms_passed":true}`, index, itemProblemID, keyProof))
		receiptPath := "checks/" + row.id + ".json"
		files[receiptPath] = receipt
		checks.Checks = append(checks.Checks, domain.M7StudentAnswerKeyCheckV1{
			TaskID: row.id, ItemID: "proof", EvidenceID: fmt.Sprintf("key-%d", index),
			ReceiptPath: receiptPath, ReceiptSHA256: digest(receipt), KernelPassed: true, AxiomsPassed: true,
		})
	}
	files["source/identity.lean"] = source
	keyBytes, err := json.Marshal(keys)
	if err != nil {
		return domain.M7StudentTaskSetV1{}, nil, nil, err
	}
	checkBytes, err := json.Marshal(checks)
	if err != nil {
		return domain.M7StudentTaskSetV1{}, nil, nil, err
	}
	files["answer-keys.json"], files["answer-key-checks.json"] = keyBytes, checkBytes
	set := domain.M7StudentTaskSetV1{
		SchemaVersion: domain.M7StudentTaskSetSchemaV1,
		Source: domain.M7StudentSourceV1{
			ProblemID: problemID, Statement: statement, LeanStatement: leanStatement,
			SourcePath: "source/identity.lean", SourceSHA256: digest(source), Declaration: "theorem identity",
			StatementSHA256: statementSHA,
		},
		AnswerKeyPath: "answer-keys.json", AnswerKeySHA256: digest(keyBytes),
		AnswerKeyCheckPath: "answer-key-checks.json", AnswerKeyCheckSHA256: digest(checkBytes),
		ProviderID: "synthetic-student-provider", Endpoint: "https://synthetic.invalid/v1/chat/completions",
		ModelID: "synthetic-student-model", ModelVersion: "fixture-v1",
		ExpositionText: exposition, ExpositionSHA256: digest([]byte(exposition)),
		SystemPrompt: "Return a JSON envelope.", MaxTokens: 64, Temperature: 0,
		RandomizationSeed: "synthetic-seed",
		TrialPlan: []domain.M7StudentTrialPlanV1{
			{TrialID: "target-trial", TaskID: "target-task", BaselineSequence: 1, ExpositionSequence: 2},
			{TrialID: "transfer-trial", TaskID: "transfer-task", BaselineSequence: 3, ExpositionSequence: 4},
		},
		Tasks: tasks,
	}
	setBytes, err := json.Marshal(set)
	return set, setBytes, files, err
}

func outputContext(bundle expositor.Bundle, output expositor.TierOutput, policySHA, wordLimitsSHA string, wordLimit int) (domain.M7OutputContext, error) {
	expositionSHA, err := domain.ExpositionDigest(domain.Exposition{
		Tier: output.Tier, Text: output.Render(), CoreInsightID: output.CoreInsightID,
		CoreInsight: output.CoreInsightSentence, ProofRef: bundle.ProofSHA256,
	})
	if err != nil {
		return domain.M7OutputContext{}, err
	}
	contextValue := domain.M7OutputContext{
		ProblemID: bundle.ProblemID, Tier: output.Tier, ProofSHA256: bundle.ProofSHA256,
		ExpositionSHA256: expositionSHA, CanonSnapshotSHA256: bundle.CanonSnapshotSHA256,
		PolicySHA256: policySHA, WordLimit: wordLimit, WordLimitsSHA256: wordLimitsSHA,
	}
	return contextValue, contextValue.Validate()
}

func syntheticReview(bundle expositor.Bundle, output expositor.TierOutput, policy expositor.EvaluationPolicy, ctx domain.M7OutputContext) expositor.TierEvaluation {
	policySHA, _ := policy.Digest()
	suffix := strings.ToLower(string(output.Tier))
	return expositor.TierEvaluation{
		Tier: output.Tier, ProblemID: bundle.ProblemID, ProofSHA256: bundle.ProofSHA256,
		ExpositionSHA256: ctx.ExpositionSHA256, CanonSnapshotSHA256: bundle.CanonSnapshotSHA256,
		PolicySHA256: policySHA, AuthorModelID: bundle.ExpositorModelID,
		RoundTrip: expositor.RoundTripReview{
			ModelID: "synthetic-roundtrip", ModelVersion: "fixture-v1", ExpositionSHA256: ctx.ExpositionSHA256,
			Frozen: true, Score: 0.9, RequiredFacts: []string{"statement", "central move"},
			RecoveredFacts: []string{"statement", "central move"}, EvidenceID: "roundtrip-" + suffix,
		},
		Canon: expositor.CanonReview{
			ModelID: "synthetic-canon", ModelVersion: "fixture-v1", Frozen: true,
			ExpositionSHA256: ctx.ExpositionSHA256, CanonSnapshotSHA256: bundle.CanonSnapshotSHA256,
			Scores: []expositor.MoveScore{
				{Move: "motivation_before_statement", Score: 0.8}, {Move: "example_before_generality", Score: 0.8},
				{Move: "naming_the_invariant", Score: 0.8}, {Move: "point_is_compression", Score: 0.8},
				{Move: "naive_approach_failure", Score: 0.8}, {Move: "closing_moral", Score: 0.8},
			}, EvidenceID: "canon-" + suffix,
		},
		Leakage: expositor.LeakageAudit{
			ProofSHA256: bundle.ProofSHA256, ExpositionSHA256: ctx.ExpositionSHA256,
			Method: "synthetic-overlap-fixture-v1", Passed: true, EvidenceID: "leakage-" + suffix,
		},
		Student: expositor.StudentLift{
			ModelID: "synthetic-student-model", ModelVersion: "fixture-v1", Frozen: true,
			ExpositionSHA256: ctx.ExpositionSHA256, AttemptBudget: 1, EvidenceID: "student-" + suffix,
		},
	}
}

func (f *V2BundleFixture) addRoles(output expositor.TierOutput, ctx domain.M7OutputContext, review expositor.TierEvaluation, policySHA, wordLimitsSHA string) ([]domain.M7ArtifactBinding, error) {
	authorContext := domain.M7BundleOutputContext{
		ProblemID: f.Bundle.ProblemID, ProofSHA256: f.Bundle.ProofSHA256,
		CanonSnapshotSHA256: f.Bundle.CanonSnapshotSHA256, PolicySHA256: policySHA,
		WordLimitsSHA256: wordLimitsSHA,
	}
	authorTiers := make([]domain.M7AuthorTierOutputV1, 0, len(f.Bundle.Tiers))
	for _, tier := range f.Bundle.Tiers {
		authorTiers = append(authorTiers, domain.M7AuthorTierOutputV1{
			Tier: tier.Tier, Text: tier.Render(), CoreInsightID: tier.CoreInsightID, CoreInsight: tier.CoreInsightSentence,
		})
	}
	roles := []struct {
		id     string
		role   domain.M7RunRole
		model  domain.M7ModelIdentity
		output any
	}{
		{f.Bundle.AuthorCallID, domain.M7RunAuthor, model(f.Bundle.ExpositorModelID, f.principalPrefix+"author"), domain.M7AuthorOutputV1{SchemaVersion: domain.M7ObservationOutputSchemaV1, Context: authorContext, Tiers: authorTiers}},
		{review.RoundTrip.EvidenceID, domain.M7RunRoundTrip, model(review.RoundTrip.ModelID, f.principalPrefix+"roundtrip"), domain.M7RoundTripOutputV1{SchemaVersion: domain.M7ObservationOutputSchemaV1, Context: ctx, Score: review.RoundTrip.Score, RequiredFacts: review.RoundTrip.RequiredFacts, RecoveredFacts: review.RoundTrip.RecoveredFacts}},
		{review.Canon.EvidenceID, domain.M7RunCanon, model(review.Canon.ModelID, f.principalPrefix+"canon"), domain.M7CanonOutputV1{SchemaVersion: domain.M7ObservationOutputSchemaV1, Context: ctx, Scores: convertScores(review.Canon.Scores)}},
		{review.Leakage.EvidenceID, domain.M7RunLeakage, model("synthetic-leakage", f.principalPrefix+"leakage"), domain.M7LeakageOutputV1{SchemaVersion: domain.M7ObservationOutputSchemaV1, Context: ctx, Method: review.Leakage.Method, NgramOverlap: review.Leakage.NgramOverlap, StructureOverlap: review.Leakage.StructureOverlap, Passed: review.Leakage.Passed}},
	}
	bindings := make([]domain.M7ArtifactBinding, 0, len(roles))
	for _, role := range roles {
		id := role.id
		if role.role == domain.M7RunAuthor {
			id += "-" + strings.ToLower(string(output.Tier))
		}
		var roleContext domain.M7OutputContext
		if role.role == domain.M7RunAuthor {
			roleContext = ctx
		} else {
			roleContext = ctx
		}
		binding, err := f.addRole(id, role.role, roleContext, role.model, role.output)
		if err != nil {
			return nil, err
		}
		bindings = append(bindings, binding)
	}
	return bindings, nil
}

func (f *V2BundleFixture) addRole(id string, role domain.M7RunRole, ctx domain.M7OutputContext, identity domain.M7ModelIdentity, value any) (domain.M7ArtifactBinding, error) {
	outputBytes, err := json.Marshal(value)
	if err != nil {
		return domain.M7ArtifactBinding{}, err
	}
	inputBytes, _ := json.Marshal(map[string]string{"synthetic_input_for": id})
	callID, runID := id, id+"-run"
	inputPath, outputPath := "roles/"+id+"-input.json", "roles/"+id+"-output.json"
	if role == domain.M7RunAuthor {
		variant := strings.TrimPrefix(f.Bundle.AuthorCallID, "synthetic-author-call-")
		callID, runID = f.Bundle.AuthorCallID, "synthetic-author-run-"+variant
		inputPath, outputPath = "roles/author-input.json", "roles/author-output.json"
		inputBytes = []byte(`{"author_call_id":"synthetic-author-call"}`)
	}
	providerCallID := ""
	if role == domain.M7RunAuthor {
		providerCallID = f.authorProviderCallID
	}
	receiptPath := "roles/" + id + "-receipt.json"
	f.put(inputPath, inputBytes)
	f.put(outputPath, outputBytes)
	receipt := domain.M7RunReceiptV2{
		SchemaVersion: domain.M7RunReceiptSchemaV2, CallID: callID, RunID: runID,
		ProviderCallID: providerCallID, Role: role, Context: ctx, InputPath: inputPath, InputSHA256: digest(inputBytes),
		OutputSHA256: digest(outputBytes), Model: identity,
	}
	receiptBytes, err := json.Marshal(receipt)
	if err != nil {
		return domain.M7ArtifactBinding{}, err
	}
	f.put(receiptPath, receiptBytes)
	return domain.M7ArtifactBinding{
		ID: callID, Role: role, RunReceiptPath: receiptPath, RunReceiptSHA256: digest(receiptBytes),
		OutputPath: outputPath, OutputSHA256: digest(outputBytes),
	}, nil
}

func (f *V2BundleFixture) addStudentCaptures(set domain.M7StudentTaskSetV1, ctx domain.M7OutputContext, output expositor.TierOutput, variant string) ([]syntheticCapture, error) {
	root, err := os.MkdirTemp("", "mathcase-m7-v2-fixture-")
	if err != nil {
		return nil, err
	}
	defer os.RemoveAll(root)
	journalPath := filepath.Join(root, "costs.jsonl")
	limits := budget.Limits{MaxRunMicros: 100_000, MaxSessionMicros: 100_000, MaxCandidateMicros: 100_000}
	costs, err := budget.OpenCostSession(journalPath, limits)
	if err != nil {
		return nil, err
	}
	runID := "synthetic-student-run-" + variant + "-" + strings.ToLower(string(output.Tier))
	budgetRun, err := costs.RunBudgetFor(runID)
	if err != nil {
		_ = costs.Close()
		return nil, err
	}
	captures := make([]syntheticCapture, 0, 2*len(set.TrialPlan))
	callIndex := 0
	for _, plan := range set.TrialPlan {
		for _, arm := range []domain.M7StudentArm{domain.M7ArmBaseline, domain.M7ArmExposition} {
			callIndex++
			sequence := plan.BaselineSequence
			exposition := ""
			if arm == domain.M7ArmExposition {
				sequence, exposition = plan.ExpositionSequence, output.Render()
			}
			input, err := expositor.BuildM7StudentRunInputV1(ctx, plan.TrialID, plan.TaskID, arm, set, exposition)
			if err != nil {
				_ = costs.Close()
				return nil, err
			}
			inputBytes, err := expositor.EncodeM7StudentProviderRequest(input)
			if err != nil {
				_ = costs.Close()
				return nil, err
			}
			content := []byte(`{"status":"COMPLETE","proofs":[]}`)
			callID := fmt.Sprintf("synthetic-%s-%s-student-call-%02d", variant, strings.ToLower(string(output.Tier)), callIndex)
			providerCallID := fmt.Sprintf("synthetic-provider-%s-call-%02d", variant, callIndex)
			envelope, err := json.Marshal(map[string]any{
				"id": providerCallID, "model": set.ModelID,
				"choices": []any{map[string]any{"message": map[string]any{"role": "assistant", "content": string(content)}, "finish_reason": "stop"}},
			})
			if err != nil {
				_ = costs.Close()
				return nil, err
			}
			reservation, err := budgetRun.Reserve(1_000)
			if err != nil {
				_ = costs.Close()
				return nil, err
			}
			started := time.Date(2026, time.October, 30, 12, 0, callIndex, 0, time.UTC)
			start := budget.CostRecord{
				ID: callID, CallState: budget.CallStarted, RunID: runID, ProviderID: set.ProviderID,
				AccountProfile: "synthetic-test-account", Model: set.ModelID, ModelVersion: set.ModelVersion,
				TaskID: "m7-student", CandidateID: plan.TaskID, StartedAt: started,
				CostCeilingMicros: 1_000, EstimatedCostMicros: 1_000,
			}
			if err := costs.Journal().BeginCall(start); err != nil {
				_ = reservation.Release()
				_ = costs.Close()
				return nil, err
			}
			finish := start
			finish.CallState, finish.FinishedAt, finish.Latency = budget.CallFinished, started.Add(time.Millisecond), time.Millisecond
			finish.ProviderCallID, finish.HTTPStatusCode = providerCallID, 200
			finish.TransportOutcome, finish.ProviderOutcome = "returned", "returned"
			finish.GenerationOutcome, finish.DecoderOutcome = "complete", "accepted"
			finish.CostKnown, finish.EstimatedCostMicros = true, 1
			if err := costs.Journal().FinishCall(finish); err != nil {
				_ = reservation.Commit(1_000)
				_ = costs.Close()
				return nil, err
			}
			if err := reservation.Commit(1); err != nil {
				_ = costs.Close()
				return nil, err
			}
			costReceipt, err := costs.CallReceipt(callID)
			if err != nil {
				_ = costs.Close()
				return nil, err
			}
			ledger, err := os.ReadFile(journalPath)
			if err != nil {
				_ = costs.Close()
				return nil, err
			}
			prefix := append([]byte(nil), ledger[:costReceipt.JournalPrefixBytes]...)
			task := set.Tasks[0]
			for _, candidate := range set.Tasks {
				if candidate.ID == plan.TaskID {
					task = candidate
					break
				}
			}
			response, err := expositor.CheckM7StudentResponse(context.Background(), task, 1, domain.M7StudentResponseComplete, content, "", expositor.LeanM7StudentProofChecker{})
			if err != nil {
				_ = costs.Close()
				return nil, err
			}
			attempt, err := expositor.BuildM7StudentAttemptOutputV2(ctx, plan.TrialID, plan.TaskID, arm, set, []domain.M7StudentResponseRecordV1{response}, sequence)
			if err != nil {
				_ = costs.Close()
				return nil, err
			}
			outputBytes, err := json.Marshal(attempt)
			if err != nil {
				_ = costs.Close()
				return nil, err
			}
			receiptPath := "student/" + callID + "/cost-receipt.json"
			ledgerPath := "student/" + callID + "/cost-prefix.jsonl"
			costReceiptBytes, _ := json.Marshal(costReceipt)
			receipt, err := expositor.BuildM7StudentRunReceiptV2(
				callID, "synthetic-student-run-"+variant+"-"+strings.ToLower(string(output.Tier))+"-"+fmt.Sprintf("%02d", callIndex),
				providerCallID, ctx, "student/"+callID+"/request.bin", inputBytes,
				"student/"+callID+"/response.bin", envelope,
				"student/"+callID+"/content.bin", content,
				receiptPath, costReceiptBytes, runID, ledgerPath, prefix, 200, "returned", false,
				"student/"+callID+"/attempt.json", outputBytes,
				domain.M7ModelIdentity{Provider: set.ProviderID, Surface: set.Endpoint, ModelID: set.ModelID, ModelVersion: set.ModelVersion, PrincipalID: f.principalPrefix + "student"},
			)
			if err != nil {
				_ = costs.Close()
				return nil, err
			}
			receiptBytes, _ := json.Marshal(receipt)
			binding := domain.M7ArtifactBinding{
				ID: plan.TrialID + "-" + string(arm), Role: domain.M7RunStudentAttempt,
				RunReceiptPath: "student/" + callID + "/run-receipt.json", RunReceiptSHA256: digest(receiptBytes),
				OutputPath: "student/" + callID + "/attempt.json", OutputSHA256: digest(outputBytes),
			}
			files := map[string][]byte{
				"student/" + callID + "/request.bin":       inputBytes,
				"student/" + callID + "/response.bin":      envelope,
				"student/" + callID + "/content.bin":       content,
				"student/" + callID + "/cost-receipt.json": costReceiptBytes,
				"student/" + callID + "/cost-prefix.jsonl": prefix,
				"student/" + callID + "/attempt.json":      outputBytes,
				"student/" + callID + "/run-receipt.json":  receiptBytes,
			}
			captures = append(captures, syntheticCapture{Attempt: attempt, Binding: binding, Files: files})
		}
	}
	if err := costs.Close(); err != nil {
		return nil, err
	}
	return captures, nil
}

type syntheticCapture struct {
	Attempt domain.M7StudentAttemptOutputV2
	Binding domain.M7ArtifactBinding
	Files   map[string][]byte
}

func assembleManifest(fsys fstest.MapFS, set domain.M7StudentTaskSetV1, taskSetPath string, ctx domain.M7OutputContext, manifestPath string, roles []domain.M7ArtifactBinding, captures []syntheticCapture) (map[string][]byte, error) {
	files := map[string][]byte{}
	for name, file := range fsys {
		files[name] = append([]byte(nil), file.Data...)
	}
	manifest := domain.M7EvidenceManifestV2{
		SchemaVersion: domain.M7EvidenceManifestSchemaV2, Context: ctx,
		Author: roles[0], RoundTrip: roles[1], Canon: roles[2], Leakage: roles[3],
		StudentTaskSetSHA256: mustDigest(set), StudentTaskSetPath: taskSetPath,
		StudentTrials: make([]domain.M7ArtifactBinding, 0, len(captures)),
	}
	identities := make([]struct {
		RunID         string `json:"run_id"`
		ReceiptSHA256 string `json:"receipt_sha256"`
		OutputSHA256  string `json:"output_sha256"`
		Sequence      int    `json:"sequence"`
	}, 0, len(captures))
	for _, capture := range captures {
		for name, data := range capture.Files {
			files[name] = append([]byte(nil), data...)
		}
		manifest.StudentTrials = append(manifest.StudentTrials, capture.Binding)
		var receipt domain.M7RunReceiptV2
		_ = json.Unmarshal(capture.Files[capture.Binding.RunReceiptPath], &receipt)
		identities = append(identities, struct {
			RunID         string `json:"run_id"`
			ReceiptSHA256 string `json:"receipt_sha256"`
			OutputSHA256  string `json:"output_sha256"`
			Sequence      int    `json:"sequence"`
		}{receipt.RunID, capture.Binding.RunReceiptSHA256, capture.Binding.OutputSHA256, capture.Attempt.Sequence})
	}
	identityBytes, err := json.Marshal(struct {
		TaskSetSHA256 string `json:"task_set_sha256"`
		Receipts      any    `json:"receipts"`
	}{mustDigest(set), identities})
	if err != nil {
		return nil, err
	}
	manifest.StudentEvidenceID = "student-" + digest(identityBytes)[:32]
	manifestBytes, err := json.Marshal(manifest)
	if err != nil {
		return nil, err
	}
	files[manifestPath] = manifestBytes
	return files, nil
}

func model(id, principal string) domain.M7ModelIdentity {
	return domain.M7ModelIdentity{Provider: "synthetic-review-provider", Surface: "synthetic-review-surface", ModelID: id, ModelVersion: "fixture-v1", PrincipalID: principal}
}

func convertScores(scores []expositor.MoveScore) []domain.ExpositionMoveScore {
	result := make([]domain.ExpositionMoveScore, len(scores))
	for index, score := range scores {
		result[index] = domain.ExpositionMoveScore{Move: score.Move, Score: score.Score}
	}
	return result
}

func digest(data []byte) string {
	hash := sha256.Sum256(data)
	return hex.EncodeToString(hash[:])
}

func mustDigest(set domain.M7StudentTaskSetV1) string {
	digest, _ := set.Digest()
	return digest
}
