package persistence

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"

	"github.com/DarthCeltic/MathCase/internal/catalog"
	"github.com/DarthCeltic/MathCase/internal/domain"
	"github.com/DarthCeltic/MathCase/internal/expositor"
	"github.com/DarthCeltic/MathCase/internal/testutil/m7evidence"
)

func TestExpositionPairEvidenceRequiresFrozenStudentTaskSet(t *testing.T) {
	artifact := validExpositionPairEvidenceArtifact(t)
	if _, err := artifact.Audit(context.Background()); err == nil || !strings.Contains(err.Error(), "unsupported or empty frozen task set") {
		t.Fatalf("Audit() accepted pair evidence without a frozen learner task set: %v", err)
	}
	store, err := NewExpositionPairEvidenceStore(filepath.Join(t.TempDir(), "pairs"))
	if err != nil {
		t.Fatalf("NewExpositionPairEvidenceStore() error = %v", err)
	}
	if _, err := store.Put(context.Background(), artifact); err == nil || !strings.Contains(err.Error(), "unsupported or empty frozen task set") {
		t.Fatalf("Put() persisted pair evidence without a frozen learner task set: %v", err)
	}
}

func TestExpositionPairEvidenceRejectsUnboundOrIncompleteEvidence(t *testing.T) {
	artifact := validExpositionPairEvidenceArtifact(t)
	artifact.Record.CandidateX.RoundTrip.Score -= 0.1
	if _, err := artifact.Audit(context.Background()); err == nil || !strings.Contains(err.Error(), "unsupported or empty frozen task set") {
		t.Fatalf("pair evidence without a frozen task set reached legacy score checks: %v", err)
	}
}

func TestExpositionPairEvidenceStoreRejectsTamperedContentAddress(t *testing.T) {
	artifact := validExpositionPairEvidenceArtifact(t)
	store, err := NewExpositionPairEvidenceStore(filepath.Join(t.TempDir(), "pairs"))
	if err != nil {
		t.Fatalf("NewExpositionPairEvidenceStore() error = %v", err)
	}
	if _, err := store.Put(context.Background(), artifact); err == nil || !strings.Contains(err.Error(), "unsupported or empty frozen task set") {
		t.Fatalf("store accepted legacy pair evidence without task-set-bound M7 receipts: %v", err)
	}
}

func TestExpositionPairEvidenceV2PersistsReopensAndBindsExactStudentSources(t *testing.T) {
	fixtureX, err := m7evidence.NewSyntheticV2BundleFixtureForProblem("problem-pair-test", "pair-x")
	if err != nil {
		t.Fatalf("NewSyntheticV2BundleFixtureForProblem(X) error = %v", err)
	}
	fixtureY, err := m7evidence.NewSyntheticV2BundleFixtureForProblem("problem-pair-test", "pair-y")
	if err != nil {
		t.Fatalf("NewSyntheticV2BundleFixtureForProblem(Y) error = %v", err)
	}
	artifact := pairArtifactFromV2Fixtures(t, fixtureX, fixtureY)
	if report, err := artifact.Audit(context.Background()); err != nil || !report.IntegrityVerified || report.TrainingEligible {
		t.Fatalf("Audit(synthetic V2 pair) = report %+v, error %v; want integrity-only success", report, err)
	}
	store, err := NewExpositionPairEvidenceStore(filepath.Join(t.TempDir(), "pairs"))
	if err != nil {
		t.Fatalf("NewExpositionPairEvidenceStore() error = %v", err)
	}
	receipt, err := store.Put(context.Background(), artifact)
	if err != nil {
		t.Fatalf("Put(synthetic V2 pair) error = %v", err)
	}
	reopened, reopenedReceipt, err := store.Get(context.Background(), receipt.ContentSHA256)
	if err != nil || reopenedReceipt.ContentSHA256 != receipt.ContentSHA256 || reopened.Record.RecordID != artifact.Record.RecordID {
		t.Fatalf("Get(synthetic V2 pair) = record %q, receipt %+v, error %v; want exact content-address reopen", reopened.Record.RecordID, reopenedReceipt, err)
	}
	if err := os.WriteFile(filepath.Join(store.root, filepath.FromSlash(receipt.RelativePath)), []byte("tampered"), 0o600); err != nil {
		t.Fatalf("tamper content-addressed pair file: %v", err)
	}
	if _, _, err := store.Get(context.Background(), receipt.ContentSHA256); err == nil || !strings.Contains(err.Error(), "content hash") {
		t.Fatalf("Get(tampered synthetic V2 pair) error = %v, want content-hash refusal", err)
	}

	candidate := artifact.CandidateX
	manifest := domain.M7EvidenceManifestV2{}
	if err := json.Unmarshal(candidate.EvidenceFiles[candidate.ManifestPath], &manifest); err != nil {
		t.Fatal(err)
	}
	itemSource := candidate.StudentTaskSet.Tasks[0].Items[0].SourcePath
	candidate.EvidenceFiles[itemSource] = []byte("relabeled source proposition")
	artifact.CandidateX = candidate
	if _, err := artifact.Audit(context.Background()); err == nil || !strings.Contains(err.Error(), "not bound to its exact source declaration") {
		t.Fatalf("Audit(pair with changed frozen source bytes) error = %v, want exact-source refusal", err)
	}
}

func pairArtifactFromV2Fixtures(t *testing.T, x, y *m7evidence.V2BundleFixture) ExpositionPairEvidenceArtifact {
	t.Helper()
	snapshot := testExpositionPairCatalog(t)
	snapshotBytes, err := json.Marshal(snapshot)
	if err != nil {
		t.Fatalf("marshal pair M0 snapshot: %v", err)
	}
	policyDigest, err := x.Policy.Digest()
	if err != nil {
		t.Fatal(err)
	}
	artifact := ExpositionPairEvidenceArtifact{
		SchemaVersion: expositionPairEvidenceSchema, CatalogSnapshotBytes: snapshotBytes,
		Policy: x.Policy, WordLimits: x.WordLimits,
	}
	candidateX := pairCandidateFromV2Fixture(t, "candidate-x", x)
	candidateY := pairCandidateFromV2Fixture(t, "candidate-y", y)
	artifact.CandidateX, artifact.CandidateY = candidateX.Evidence, candidateY.Evidence
	artifact.Record = domain.ExpositionPairRecord{
		SchemaVersion: domain.ExpositionPairRecordSchemaVersion, RecordID: "pair-v2-synthetic",
		ProblemID: "problem-pair-test", Tier: domain.TierBachelor, CatalogSnapshotSHA256: snapshot.ContentSHA256,
		ProofSHA256: x.Bundle.ProofSHA256, CanonSnapshotSHA256: x.Bundle.CanonSnapshotSHA256,
		EvaluationPolicySHA256: policyDigest, CandidateX: candidateX.Record, CandidateY: candidateY.Record,
		PreferredCandidate: "UNRATED", RecordedAtUTC: time.Date(2026, 10, 30, 12, 0, 0, 0, time.UTC),
	}
	return artifact
}

type pairV2Candidate struct {
	Evidence ExpositionPairCandidateEvidence
	Record   domain.ExpositionPairCandidate
}

func pairCandidateFromV2Fixture(t *testing.T, id string, fixture *m7evidence.V2BundleFixture) pairV2Candidate {
	t.Helper()
	manifestPath := fixture.ManifestPaths[domain.TierBachelor]
	manifestBytes := fixture.EvidenceFS[manifestPath].Data
	var manifest domain.M7EvidenceManifestV2
	if err := json.Unmarshal(manifestBytes, &manifest); err != nil {
		t.Fatalf("decode %s M7 manifest: %v", id, err)
	}
	review := fixture.Reviews[domain.TierBachelor]
	review.EvidenceManifestPath = manifestPath
	review.EvidenceManifestSHA256 = digestPairBytes(manifestBytes)
	var authorReceipt, roundTripReceipt, canonReceipt domain.M7RunReceiptV2
	for _, pair := range []struct {
		path string
		to   *domain.M7RunReceiptV2
	}{{manifest.Author.RunReceiptPath, &authorReceipt}, {manifest.RoundTrip.RunReceiptPath, &roundTripReceipt}, {manifest.Canon.RunReceiptPath, &canonReceipt}} {
		if err := json.Unmarshal(fixture.EvidenceFS[pair.path].Data, pair.to); err != nil {
			t.Fatalf("decode %s M7 run receipt: %v", id, err)
		}
	}
	output, found := expositionTierOutput(fixture.Bundle, domain.TierBachelor)
	if !found {
		t.Fatalf("%s synthetic bundle lacks Bachelor output", id)
	}
	expositionSHA, err := domain.ExpositionDigest(domain.Exposition{
		Tier: output.Tier, Text: output.Render(), CoreInsightID: output.CoreInsightID,
		CoreInsight: output.CoreInsightSentence, ProofRef: fixture.Bundle.ProofSHA256,
	})
	if err != nil {
		t.Fatal(err)
	}
	canonScores := make([]domain.ExpositionMoveScore, len(review.Canon.Scores))
	for index, score := range review.Canon.Scores {
		canonScores[index] = domain.ExpositionMoveScore{Move: score.Move, Score: score.Score}
	}
	files := pairV2EvidenceFiles(t, fixture, manifestPath, manifest)
	return pairV2Candidate{
		Evidence: ExpositionPairCandidateEvidence{
			Bundle: fixture.Bundle, Review: review, StudentTaskSet: fixture.StudentTaskSet,
			ManifestPath: manifestPath, EvidenceFiles: files,
		},
		Record: domain.ExpositionPairCandidate{
			CandidateID: id, ExpositionSHA256: expositionSHA, AuthorRunReceiptID: authorReceipt.RunID,
			AuthorModelID: fixture.Bundle.ExpositorModelID, AuthorModelVersion: fixture.Bundle.ExpositorVersion,
			RoundTrip: domain.ExpositionPairRoundTrip{
				Score: review.RoundTrip.Score, RequiredFacts: review.RoundTrip.RequiredFacts, RecoveredFacts: review.RoundTrip.RecoveredFacts,
				ModelID: review.RoundTrip.ModelID, ModelVersion: review.RoundTrip.ModelVersion, Frozen: true,
				EvidenceID: review.RoundTrip.EvidenceID, EvidenceSHA256: manifest.RoundTrip.OutputSHA256, RunReceiptID: roundTripReceipt.RunID,
			},
			Canon: domain.ExpositionPairCanon{
				Scores: canonScores, ModelID: review.Canon.ModelID, ModelVersion: review.Canon.ModelVersion,
				Frozen: true, EvidenceID: review.Canon.EvidenceID, EvidenceSHA256: manifest.Canon.OutputSHA256, RunReceiptID: canonReceipt.RunID,
			},
		},
	}
}

func pairV2EvidenceFiles(t *testing.T, fixture *m7evidence.V2BundleFixture, manifestPath string, manifest domain.M7EvidenceManifestV2) map[string][]byte {
	t.Helper()
	files := map[string][]byte{}
	add := func(path string) {
		data, ok := fixture.EvidenceFS[path]
		if !ok {
			t.Fatalf("synthetic evidence is missing referenced path %q", path)
		}
		files[path] = append([]byte(nil), data.Data...)
	}
	add(manifestPath)
	add(manifest.StudentTaskSetPath)
	add(fixture.StudentTaskSet.Source.SourcePath)
	add(fixture.StudentTaskSet.AnswerKeyPath)
	add(fixture.StudentTaskSet.AnswerKeyCheckPath)
	var checks domain.M7StudentAnswerKeyCheckSetV1
	if err := json.Unmarshal(fixture.EvidenceFS[fixture.StudentTaskSet.AnswerKeyCheckPath].Data, &checks); err != nil {
		t.Fatal(err)
	}
	for _, check := range checks.Checks {
		add(check.ReceiptPath)
	}
	for _, task := range fixture.StudentTaskSet.Tasks {
		for _, item := range task.Items {
			add(item.SourcePath)
		}
	}
	bindings := []domain.M7ArtifactBinding{manifest.Author, manifest.RoundTrip, manifest.Canon, manifest.Leakage}
	bindings = append(bindings, manifest.StudentTrials...)
	for _, binding := range bindings {
		add(binding.RunReceiptPath)
		add(binding.OutputPath)
		var receipt domain.M7RunReceiptV2
		if err := json.Unmarshal(fixture.EvidenceFS[binding.RunReceiptPath].Data, &receipt); err != nil {
			t.Fatal(err)
		}
		add(receipt.InputPath)
		if receipt.ProviderResponsePath != "" {
			add(receipt.ProviderResponsePath)
			add(receipt.ProviderContentPath)
			add(receipt.ProviderCostReceiptPath)
			add(receipt.ProviderCostLedgerPath)
		}
	}
	return files
}

func validExpositionPairEvidenceArtifact(t *testing.T) ExpositionPairEvidenceArtifact {
	t.Helper()
	policy := expositor.EvaluationPolicy{
		Version: "m7-policy-test-v1", MinimumRoundTripScore: 0.5, MinimumCanonScore: 0.5,
		MaximumNgramOverlap: 0.8, MaximumStructureOverlap: 0.8, TransferWeight: 0.5,
		ProgressWeight: 0.5, LengthExponent: 1,
	}
	wordLimits := expositor.WordLimits{
		domain.TierHighSchool: 200, domain.TierAssociate: 200, domain.TierBachelor: 200,
		domain.TierMaster: 200, domain.TierDoctorate: 200,
	}
	policyDigest, err := policy.Digest()
	if err != nil {
		t.Fatalf("policy.Digest() error = %v", err)
	}
	snapshot := testExpositionPairCatalog(t)
	snapshotBytes, err := json.Marshal(snapshot)
	if err != nil {
		t.Fatalf("encode M0 snapshot: %v", err)
	}
	proofSHA := strings.Repeat("b", 64)
	canonSHA := strings.Repeat("c", 64)
	common := ExpositionPairEvidenceArtifact{
		SchemaVersion: expositionPairEvidenceSchema, CatalogSnapshotBytes: snapshotBytes,
		Policy: policy, WordLimits: wordLimits,
	}
	x, candidateX := syntheticExpositionPairCandidate(t, "x", "first version", proofSHA, canonSHA, policy, wordLimits)
	y, candidateY := syntheticExpositionPairCandidate(t, "y", "second version", proofSHA, canonSHA, policy, wordLimits)
	common.CandidateX, common.CandidateY = x, y
	common.Record = domain.ExpositionPairRecord{
		SchemaVersion: domain.ExpositionPairRecordSchemaVersion,
		RecordID:      "pair-record-test-01", ProblemID: "problem-pair-test", Tier: domain.TierBachelor,
		CatalogSnapshotSHA256: snapshot.ContentSHA256, ProofSHA256: proofSHA, CanonSnapshotSHA256: canonSHA,
		EvaluationPolicySHA256: policyDigest, CandidateX: candidateX, CandidateY: candidateY,
		PreferredCandidate: "UNRATED", RecordedAtUTC: time.Date(2026, 10, 21, 4, 0, 0, 0, time.UTC),
	}
	return common
}

func testExpositionPairCatalog(t *testing.T) catalog.Snapshot {
	t.Helper()
	now := time.Date(2026, 10, 21, 4, 0, 0, 0, time.UTC)
	source := catalog.SourceVersion{
		ID: "source-pair-test", URL: "https://example.test/source", Revision: "revision-pair-test",
		RetrievedAt: now, ContentSHA256: strings.Repeat("a", 64), Rights: catalog.RightsUnknown,
	}
	snapshot, err := catalog.NewSnapshot(now, []catalog.SourceVersion{source}, []catalog.Problem{{
		ID: "problem-pair-test", Title: "Test theorem", InformalStatement: "A fixed test statement.",
		Status: catalog.StatusProven, SourceIDs: []string{source.ID},
	}})
	if err != nil {
		t.Fatalf("catalog.NewSnapshot() error = %v", err)
	}
	return snapshot
}

func syntheticExpositionPairCandidate(
	t *testing.T,
	shortID string,
	variant string,
	proofSHA string,
	canonSHA string,
	policy expositor.EvaluationPolicy,
	wordLimits expositor.WordLimits,
) (ExpositionPairCandidateEvidence, domain.ExpositionPairCandidate) {
	t.Helper()
	bundle := syntheticExpositionBundle(shortID, variant, proofSHA, canonSHA)
	output, found := expositionTierOutput(bundle, domain.TierBachelor)
	if !found {
		t.Fatal("synthetic M7 bundle has no bachelor tier")
	}
	expositionSHA, err := domain.ExpositionDigest(domain.Exposition{
		Tier: output.Tier, Text: output.Render(), CoreInsightID: output.CoreInsightID,
		CoreInsight: output.CoreInsightSentence, ProofRef: proofSHA,
	})
	if err != nil {
		t.Fatalf("domain.ExpositionDigest() error = %v", err)
	}
	policySHA, err := policy.Digest()
	if err != nil {
		t.Fatalf("policy.Digest() error = %v", err)
	}
	wordLimitsSHA, err := wordLimits.Digest()
	if err != nil {
		t.Fatalf("wordLimits.Digest() error = %v", err)
	}
	context := domain.M7OutputContext{
		ProblemID: bundle.ProblemID, Tier: output.Tier, ProofSHA256: proofSHA,
		ExpositionSHA256: expositionSHA, CanonSnapshotSHA256: canonSHA,
		PolicySHA256: policySHA, WordLimit: wordLimits[output.Tier], WordLimitsSHA256: wordLimitsSHA,
	}
	review := syntheticExpositionTierReview(bundle, output, context, policySHA)
	files := make(map[string][]byte)
	manifest := domain.M7EvidenceManifestV1{SchemaVersion: domain.M7EvidenceManifestSchemaV1, Context: context}
	addRun := func(id string, role domain.M7RunRole, modelID, version string, result any) domain.M7ArtifactBinding {
		t.Helper()
		outputBytes, err := json.Marshal(result)
		if err != nil {
			t.Fatalf("marshal synthetic M7 %s output: %v", role, err)
		}
		prefix := shortID + "/"
		inputPath := prefix + "inputs/" + id + ".json"
		outputPath := prefix + "outputs/" + id + ".json"
		receiptPath := prefix + "receipts/" + id + ".json"
		inputBytes, err := json.Marshal(map[string]string{"request_id": id})
		if err != nil {
			t.Fatalf("marshal synthetic M7 input: %v", err)
		}
		files[inputPath] = inputBytes
		files[outputPath] = outputBytes
		receipt := domain.M7RunReceiptV2{
			SchemaVersion: domain.M7RunReceiptSchemaV2, CallID: id, RunID: "provider-run-" + id,
			Role: role, Context: context, InputPath: inputPath,
			InputSHA256: digestPairBytes(inputBytes), OutputSHA256: digestPairBytes(outputBytes),
			Model: domain.M7ModelIdentity{Provider: "synthetic", Surface: "test", ModelID: modelID, ModelVersion: version},
		}
		receiptBytes, err := json.Marshal(receipt)
		if err != nil {
			t.Fatalf("marshal synthetic M7 receipt: %v", err)
		}
		files[receiptPath] = receiptBytes
		return domain.M7ArtifactBinding{
			ID: id, Role: role, RunReceiptPath: receiptPath, RunReceiptSHA256: digestPairBytes(receiptBytes),
			OutputPath: outputPath, OutputSHA256: digestPairBytes(outputBytes),
		}
	}

	authorTiers := make([]domain.M7AuthorTierOutputV1, 0, len(bundle.Tiers))
	for _, tier := range bundle.Tiers {
		authorTiers = append(authorTiers, domain.M7AuthorTierOutputV1{
			Tier: tier.Tier, Text: tier.Render(), CoreInsightID: tier.CoreInsightID, CoreInsight: tier.CoreInsightSentence,
		})
	}
	authorOutput := domain.M7AuthorOutputV1{
		SchemaVersion: domain.M7ObservationOutputSchemaV1,
		Context: domain.M7BundleOutputContext{
			ProblemID: bundle.ProblemID, ProofSHA256: bundle.ProofSHA256,
			CanonSnapshotSHA256: bundle.CanonSnapshotSHA256, PolicySHA256: policySHA,
			WordLimitsSHA256: wordLimitsSHA,
		},
		Tiers: authorTiers,
	}
	manifest.Author = addRun(bundle.AuthorCallID, domain.M7RunAuthor, bundle.ExpositorModelID, bundle.ExpositorVersion, authorOutput)
	manifest.RoundTrip = addRun(review.RoundTrip.EvidenceID, domain.M7RunRoundTrip, review.RoundTrip.ModelID, review.RoundTrip.ModelVersion,
		domain.M7RoundTripOutputV1{
			SchemaVersion: domain.M7ObservationOutputSchemaV1, Context: context, Score: review.RoundTrip.Score,
			RequiredFacts: review.RoundTrip.RequiredFacts, RecoveredFacts: review.RoundTrip.RecoveredFacts,
		})
	canonScores := make([]domain.ExpositionMoveScore, 0, len(review.Canon.Scores))
	for _, score := range review.Canon.Scores {
		canonScores = append(canonScores, domain.ExpositionMoveScore{Move: score.Move, Score: score.Score})
	}
	manifest.Canon = addRun(review.Canon.EvidenceID, domain.M7RunCanon, review.Canon.ModelID, review.Canon.ModelVersion,
		domain.M7CanonOutputV1{SchemaVersion: domain.M7ObservationOutputSchemaV1, Context: context, Scores: canonScores})
	manifest.Leakage = addRun(review.Leakage.EvidenceID, domain.M7RunLeakage, "leakage-reviewer", "v1",
		domain.M7LeakageOutputV1{
			SchemaVersion: domain.M7ObservationOutputSchemaV1, Context: context, Method: review.Leakage.Method,
			NgramOverlap: review.Leakage.NgramOverlap, StructureOverlap: review.Leakage.StructureOverlap, Passed: review.Leakage.Passed,
		})
	manifest.StudentEvidenceID = review.Student.EvidenceID
	studentRows := []domain.M7StudentAttemptOutputV1{
		{TrialID: "target-" + shortID, TaskClass: domain.M7StudentTarget, Arm: domain.M7ArmBaseline, OutcomeScore: review.Student.TargetBaseline, ProgressScore: 0.1, AttemptCount: 1},
		{TrialID: "target-" + shortID, TaskClass: domain.M7StudentTarget, Arm: domain.M7ArmExposition, OutcomeScore: review.Student.TargetWithExposition, ProgressScore: 0.3, AttemptCount: 1},
		{TrialID: "transfer-" + shortID, TaskClass: domain.M7StudentTransfer, Arm: domain.M7ArmBaseline, OutcomeScore: review.Student.TransferBaseline, ProgressScore: 0.2, AttemptCount: 1},
		{TrialID: "transfer-" + shortID, TaskClass: domain.M7StudentTransfer, Arm: domain.M7ArmExposition, OutcomeScore: review.Student.TransferWithExposition, ProgressScore: 0.4, AttemptCount: 1},
	}
	for _, row := range studentRows {
		row.SchemaVersion = domain.M7ObservationOutputSchemaV1
		row.Context = context
		bindingID := row.TrialID + "-" + string(row.Arm)
		manifest.StudentTrials = append(manifest.StudentTrials, addRun(bindingID, domain.M7RunStudentAttempt,
			review.Student.ModelID, review.Student.ModelVersion, row))
	}
	manifestPath := shortID + "/manifest.json"
	manifestBytes, err := json.Marshal(manifest)
	if err != nil {
		t.Fatalf("marshal synthetic M7 manifest: %v", err)
	}
	files[manifestPath] = manifestBytes
	review.EvidenceManifestPath = manifestPath
	review.EvidenceManifestSHA256 = digestPairBytes(manifestBytes)

	var authorReceipt, rtReceipt, canonReceipt domain.M7RunReceiptV2
	if err := json.Unmarshal(files[manifest.Author.RunReceiptPath], &authorReceipt); err != nil {
		t.Fatal(err)
	}
	if err := json.Unmarshal(files[manifest.RoundTrip.RunReceiptPath], &rtReceipt); err != nil {
		t.Fatal(err)
	}
	if err := json.Unmarshal(files[manifest.Canon.RunReceiptPath], &canonReceipt); err != nil {
		t.Fatal(err)
	}
	pairCandidate := domain.ExpositionPairCandidate{
		CandidateID: shortID, ExpositionSHA256: expositionSHA, AuthorRunReceiptID: authorReceipt.RunID,
		AuthorModelID: bundle.ExpositorModelID, AuthorModelVersion: bundle.ExpositorVersion,
		RoundTrip: domain.ExpositionPairRoundTrip{
			Score: review.RoundTrip.Score, RequiredFacts: append([]string(nil), review.RoundTrip.RequiredFacts...),
			RecoveredFacts: append([]string(nil), review.RoundTrip.RecoveredFacts...), ModelID: review.RoundTrip.ModelID,
			ModelVersion: review.RoundTrip.ModelVersion, Frozen: review.RoundTrip.Frozen,
			EvidenceID: review.RoundTrip.EvidenceID, EvidenceSHA256: manifest.RoundTrip.OutputSHA256, RunReceiptID: rtReceipt.RunID,
		},
		Canon: domain.ExpositionPairCanon{
			ModelID: review.Canon.ModelID, ModelVersion: review.Canon.ModelVersion, Frozen: review.Canon.Frozen,
			EvidenceID: review.Canon.EvidenceID, EvidenceSHA256: manifest.Canon.OutputSHA256, RunReceiptID: canonReceipt.RunID,
		},
	}
	for _, score := range review.Canon.Scores {
		pairCandidate.Canon.Scores = append(pairCandidate.Canon.Scores, domain.ExpositionMoveScore{Move: score.Move, Score: score.Score})
	}
	return ExpositionPairCandidateEvidence{Bundle: bundle, Review: review, ManifestPath: manifestPath, EvidenceFiles: files}, pairCandidate
}

func syntheticExpositionBundle(shortID, variant, proofSHA, canonSHA string) expositor.Bundle {
	makeTier := func(tier domain.AudienceTier) expositor.TierOutput {
		output := expositor.TierOutput{
			Tier: tier, AssumedBackground: []string{"basic definitions"}, CoreInsightID: "shared-core-insight",
			Motivation: "Motivation " + variant, WhyNotObvious: "A direct guess hides the invariant.",
			CoreInsightSentence: "The invariant makes the move visible.", ProofNarrative: "Track the same invariant through the proof.",
			Example: "Example " + variant + " for " + string(tier), StoppingPoint: "This argument stops at the stated result.",
		}
		switch tier {
		case domain.TierHighSchool:
			output.AssertedSteps = []string{"The algebraic step is asserted."}
		case domain.TierAssociate:
			output.WorkedVariant = "Try the same move on a nearby input."
		case domain.TierBachelor:
			output.BoundaryCase = "At the boundary, the invariant still holds."
			output.MissingHypothesis = "The hypothesis keeps the operation defined."
		case domain.TierMaster:
			output.PreciseLemmas = []string{"List.mem_cons", "List.mem_singleton"}
			output.TextbookComparison = "This proof makes the invariant explicit."
		case domain.TierDoctorate:
			output.AlternativesRejected = []string{"A direct induction obscures the structure."}
			output.TransferTargets = []string{"The invariant applies to a nearby family."}
		}
		return output
	}
	return expositor.Bundle{
		AuthorCallID: "author-call-" + shortID, ProblemID: "problem-pair-test", ProofSHA256: proofSHA,
		CanonSnapshotSHA256: canonSHA, ExpositorModelID: "author-model-" + shortID, ExpositorVersion: "v1",
		Tiers: []expositor.TierOutput{
			makeTier(domain.TierHighSchool), makeTier(domain.TierAssociate), makeTier(domain.TierBachelor),
			makeTier(domain.TierMaster), makeTier(domain.TierDoctorate),
		},
	}
}

func syntheticExpositionTierReview(bundle expositor.Bundle, output expositor.TierOutput, context domain.M7OutputContext, policySHA string) expositor.TierEvaluation {
	scores := make([]expositor.MoveScore, 0, len(domain.RequiredExpositionCanonMoves()))
	for _, move := range domain.RequiredExpositionCanonMoves() {
		scores = append(scores, expositor.MoveScore{Move: move, Score: 0.8})
	}
	return expositor.TierEvaluation{
		Tier: output.Tier, ProblemID: bundle.ProblemID, ProofSHA256: bundle.ProofSHA256,
		ExpositionSHA256: context.ExpositionSHA256, CanonSnapshotSHA256: bundle.CanonSnapshotSHA256, PolicySHA256: policySHA,
		AuthorModelID: bundle.ExpositorModelID,
		RoundTrip: expositor.RoundTripReview{
			ModelID: "roundtrip-reviewer", ModelVersion: "v1", ExpositionSHA256: context.ExpositionSHA256,
			Frozen: true, Score: 0.9, RequiredFacts: []string{"statement", "central move"}, RecoveredFacts: []string{"statement", "central move"},
			EvidenceID: "roundtrip-" + bundle.AuthorCallID,
		},
		Canon: expositor.CanonReview{
			ModelID: "canon-reviewer", ModelVersion: "v1", Frozen: true, ExpositionSHA256: context.ExpositionSHA256,
			CanonSnapshotSHA256: bundle.CanonSnapshotSHA256, Scores: scores, EvidenceID: "canon-" + bundle.AuthorCallID,
		},
		Leakage: expositor.LeakageAudit{
			ProofSHA256: bundle.ProofSHA256, ExpositionSHA256: context.ExpositionSHA256, Method: "synthetic-test-v1",
			NgramOverlap: 0.1, StructureOverlap: 0.1, Passed: true, EvidenceID: "leakage-" + bundle.AuthorCallID,
		},
		Student: expositor.StudentLift{
			ModelID: "student-reviewer", ModelVersion: "v1", Frozen: true, ExpositionSHA256: context.ExpositionSHA256,
			AttemptBudget: 5, TargetBaseline: 0.2, TargetWithExposition: 0.6,
			TransferBaseline: 0.3, TransferWithExposition: 0.7, ProgressLift: 0.2,
			EvidenceID: "student-" + bundle.AuthorCallID,
		},
	}
}

func digestPairBytes(data []byte) string {
	digest := sha256.Sum256(data)
	return hex.EncodeToString(digest[:])
}
