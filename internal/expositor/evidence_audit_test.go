package expositor

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"strings"
	"testing"
	"testing/fstest"
	"time"

	"github.com/DarthCeltic/MathCase/internal/domain"
)

func TestAuditM7EvidenceReopensOutputsRecomputesStudentLiftAndRemainsBlocked(t *testing.T) {
	bundle := testBundle()
	output := bundle.Tiers[0]
	policy := testPolicy()
	review := testEvaluation(bundle, output, policy)
	files, manifestPath := syntheticM7Evidence(t, bundle, output, review, policy, true, "")

	if _, err := AuditM7Evidence(files, manifestPath, bundle, output, review, policy, testWordLimits()); err == nil ||
		!strings.Contains(err.Error(), "canonical encoding") {
		t.Fatalf("AuditM7Evidence() accepted legacy numeric-score rows: %v", err)
	}
}

func TestM7IdentityTrustDoesNotAcceptOrPersistOneTierOutsideBundle(t *testing.T) {
	bundle := testBundle()
	output := bundle.Tiers[0]
	policy := testPolicy()
	review := testEvaluation(bundle, output, policy)
	files, manifestPath := syntheticM7Evidence(t, bundle, output, review, policy, false, "")
	if _, err := AuditM7Evidence(files, manifestPath, bundle, output, review, policy, testWordLimits()); err == nil ||
		!strings.Contains(err.Error(), "canonical encoding") {
		t.Fatalf("single-tier audit accepted legacy numeric-score rows: %v", err)
	}
}

func TestAuditM7EvidenceRejectsTamperedRawOutputAndSummaryMismatch(t *testing.T) {
	bundle := testBundle()
	output := bundle.Tiers[0]
	policy := testPolicy()
	review := testEvaluation(bundle, output, policy)
	files, manifestPath := syntheticM7Evidence(t, bundle, output, review, policy, false, "")
	files["outputs/roundtrip-evidence.json"] = &fstest.MapFile{Data: []byte(fmt.Sprintf("{%q:%t}", "tampered", true))}
	if _, err := AuditM7Evidence(files, manifestPath, bundle, output, review, policy, testWordLimits()); err == nil ||
		!strings.Contains(err.Error(), "canonical encoding") {
		t.Fatalf("legacy numeric-score evidence was not refused: %v", err)
	}
}

func TestAuditM7EvidenceUnequalModelAliasesNeverProveIndependence(t *testing.T) {
	bundle := testBundle()
	output := bundle.Tiers[0]
	policy := testPolicy()
	review := testEvaluation(bundle, output, policy)
	files, manifestPath := syntheticM7Evidence(t, bundle, output, review, policy, true, "")

	if _, err := AuditM7Evidence(files, manifestPath, bundle, output, review, policy, testWordLimits()); err == nil ||
		!strings.Contains(err.Error(), "canonical encoding") {
		t.Fatalf("legacy numeric-score evidence was not refused: %v", err)
	}
}

func TestAuditM7BundleEvidenceBindsAllTiersToCallerLimitsAndSharedAuthor(t *testing.T) {
	bundle := testBundle()
	policy := testPolicy()
	wordLimits := testWordLimits()
	files := fstest.MapFS{}
	manifestPaths := make(map[domain.AudienceTier]string, 5)
	reviews := make(map[domain.AudienceTier]TierEvaluation, 5)
	for _, tier := range m7AudienceTiers {
		output, ok := bundleOutputForTier(bundle, tier)
		if !ok {
			t.Fatalf("testBundle() is missing %s", tier)
		}
		review := testEvaluation(bundle, output, policy)
		review.Tier = tier
		review.RoundTrip.EvidenceID = "roundtrip-" + strings.ToLower(string(tier))
		review.Canon.EvidenceID = "canon-" + strings.ToLower(string(tier))
		review.Leakage.EvidenceID = "leakage-" + strings.ToLower(string(tier))
		review.Student.EvidenceID = "student-" + strings.ToLower(string(tier))
		prefix := "tiers/" + strings.ToLower(string(tier)) + "/"
		tierFiles, manifestPath := syntheticM7Evidence(t, bundle, output, review, policy, false, prefix)
		for name, file := range tierFiles {
			files[name] = file
		}
		manifestPaths[tier] = manifestPath
		reviews[tier] = review
	}
	_, err := AuditM7BundleEvidence(M7BundleEvidenceAuditRequest{
		EvidenceFS: files, ManifestPaths: manifestPaths, Bundle: bundle,
		Reviews: reviews, Policy: policy, WordLimits: wordLimits,
	})
	if err == nil || !strings.Contains(err.Error(), "canonical encoding") {
		t.Fatalf("five-tier audit accepted V1 numeric-score manifests: %v", err)
	}
}

func TestAuditM7BundleEvidenceRejectsMissingTierManifest(t *testing.T) {
	if _, err := AuditM7BundleEvidence(M7BundleEvidenceAuditRequest{
		EvidenceFS: fstest.MapFS{}, ManifestPaths: map[domain.AudienceTier]string{},
		Bundle: testBundle(), Reviews: map[domain.AudienceTier]TierEvaluation{},
		Policy: testPolicy(), WordLimits: testWordLimits(),
	}); err == nil || !strings.Contains(err.Error(), "exactly five manifest paths") {
		t.Fatalf("AuditM7BundleEvidence() with missing tier manifests error = %v, want exact-five refusal", err)
	}
}

func syntheticM7Evidence(
	t *testing.T,
	bundle Bundle,
	output TierOutput,
	review TierEvaluation,
	policy EvaluationPolicy,
	withFakeAttestation bool,
	pathPrefix string,
) (fstest.MapFS, string) {
	t.Helper()
	context, err := expectedM7Context(bundle, output, review, policy, testWordLimits())
	if err != nil {
		t.Fatal(err)
	}
	files := fstest.MapFS{}
	addRun := func(id string, role domain.M7RunRole, ctx domain.M7OutputContext, model domain.M7ModelIdentity, value any) domain.M7ArtifactBinding {
		t.Helper()
		outputBytes, err := json.Marshal(value)
		if err != nil {
			t.Fatal(err)
		}
		inputPath := pathPrefix + "inputs/" + id + ".json"
		if role == domain.M7RunAuthor {
			inputPath = "shared/author-input.json"
		}
		inputBytes := []byte(fmt.Sprintf("{%q:%q}", "request_id", id))
		outputPath := pathPrefix + "outputs/" + id + ".json"
		if role == domain.M7RunAuthor {
			outputPath = "shared/author-output.json"
		}
		files[inputPath] = &fstest.MapFile{Data: inputBytes}
		files[outputPath] = &fstest.MapFile{Data: outputBytes}
		runID := "provider-run-" + id
		receipt := domain.M7RunReceiptV2{
			SchemaVersion: domain.M7RunReceiptSchemaV2,
			CallID:        id,
			RunID:         runID,
			Role:          role,
			Context:       ctx,
			InputPath:     inputPath,
			InputSHA256:   digestHex(inputBytes),
			OutputSHA256:  digestHex(outputBytes),
			Model:         model,
		}
		receiptBytes, err := json.Marshal(receipt)
		if err != nil {
			t.Fatal(err)
		}
		receiptPath := pathPrefix + "receipts/" + id + ".json"
		files[receiptPath] = &fstest.MapFile{Data: receiptBytes}
		return domain.M7ArtifactBinding{
			ID: id, Role: role, RunReceiptPath: receiptPath, RunReceiptSHA256: digestHex(receiptBytes),
			OutputPath: outputPath, OutputSHA256: digestHex(outputBytes),
		}
	}
	identity := func(modelID, version string) domain.M7ModelIdentity {
		model := domain.M7ModelIdentity{
			Provider: "synthetic-provider", Surface: "synthetic-agent-surface", ModelID: modelID,
			ModelVersion: version, PrincipalID: "principal-" + modelID,
		}
		if withFakeAttestation {
			model.Attestation = &domain.M7IdentityAttestation{
				Issuer: "untrusted-test-issuer", KeyID: "not-a-trust-root", Algorithm: "test-only",
				PayloadSHA256: fmt.Sprintf("%064x", 1), Signature: "synthetic-unsigned-placeholder",
			}
		}
		return model
	}

	manifest := domain.M7EvidenceManifestV1{SchemaVersion: domain.M7EvidenceManifestSchemaV1, Context: context}
	authorTiers := make([]domain.M7AuthorTierOutputV1, 0, len(bundle.Tiers))
	for _, tierOutput := range bundle.Tiers {
		authorTiers = append(authorTiers, domain.M7AuthorTierOutputV1{
			Tier: tierOutput.Tier, Text: tierOutput.Render(), CoreInsightID: tierOutput.CoreInsightID, CoreInsight: tierOutput.CoreInsightSentence,
		})
	}
	author := domain.M7AuthorOutputV1{SchemaVersion: domain.M7ObservationOutputSchemaV1, Context: expectedM7BundleContext(context), Tiers: authorTiers}
	manifest.Author = addRun(bundle.AuthorCallID, domain.M7RunAuthor, context,
		identity(bundle.ExpositorModelID, bundle.ExpositorVersion), author)
	roundTripOutput := domain.M7RoundTripOutputV1{
		SchemaVersion: domain.M7ObservationOutputSchemaV1, Context: context, Score: review.RoundTrip.Score,
		RequiredFacts: review.RoundTrip.RequiredFacts, RecoveredFacts: review.RoundTrip.RecoveredFacts,
	}
	manifest.RoundTrip = addRun(review.RoundTrip.EvidenceID, domain.M7RunRoundTrip, context,
		identity(review.RoundTrip.ModelID, review.RoundTrip.ModelVersion), roundTripOutput)
	canonScores := make([]domain.ExpositionMoveScore, len(review.Canon.Scores))
	for index, score := range review.Canon.Scores {
		canonScores[index] = domain.ExpositionMoveScore{Move: score.Move, Score: score.Score}
	}
	canonOutput := domain.M7CanonOutputV1{SchemaVersion: domain.M7ObservationOutputSchemaV1, Context: context, Scores: canonScores}
	manifest.Canon = addRun(review.Canon.EvidenceID, domain.M7RunCanon, context,
		identity(review.Canon.ModelID, review.Canon.ModelVersion), canonOutput)
	leakageOutput := domain.M7LeakageOutputV1{
		SchemaVersion: domain.M7ObservationOutputSchemaV1, Context: context, Method: review.Leakage.Method,
		NgramOverlap: review.Leakage.NgramOverlap, StructureOverlap: review.Leakage.StructureOverlap, Passed: review.Leakage.Passed,
	}
	manifest.Leakage = addRun(review.Leakage.EvidenceID, domain.M7RunLeakage, context,
		identity("leakage-auditor-v1", "v1"), leakageOutput)
	manifest.StudentEvidenceID = review.Student.EvidenceID
	studentRows := []domain.M7StudentAttemptOutputV1{
		{TrialID: "target-1", TaskClass: domain.M7StudentTarget, Arm: domain.M7ArmBaseline, OutcomeScore: review.Student.TargetBaseline, ProgressScore: 0.1, AttemptCount: 2},
		{TrialID: "target-1", TaskClass: domain.M7StudentTarget, Arm: domain.M7ArmExposition, OutcomeScore: review.Student.TargetWithExposition, ProgressScore: 0.2, AttemptCount: 2},
		{TrialID: "transfer-1", TaskClass: domain.M7StudentTransfer, Arm: domain.M7ArmBaseline, OutcomeScore: review.Student.TransferBaseline, ProgressScore: 0.05, AttemptCount: 3},
		{TrialID: "transfer-1", TaskClass: domain.M7StudentTransfer, Arm: domain.M7ArmExposition, OutcomeScore: review.Student.TransferWithExposition, ProgressScore: 0.15, AttemptCount: 3},
	}
	for _, row := range studentRows {
		row.SchemaVersion = domain.M7ObservationOutputSchemaV1
		row.Context = context
		bindingID := row.TrialID + "-" + string(row.Arm)
		manifest.StudentTrials = append(manifest.StudentTrials, addRun(bindingID, domain.M7RunStudentAttempt, context,
			identity(review.Student.ModelID, review.Student.ModelVersion), row))
	}
	manifestBytes, err := json.Marshal(manifest)
	if err != nil {
		t.Fatal(err)
	}
	manifestPath := pathPrefix + "manifest.json"
	files[manifestPath] = &fstest.MapFile{Data: manifestBytes}
	return files, manifestPath
}

func TestAuditM7EvidenceRejectsCallerLimitsThatDifferFromTypedContext(t *testing.T) {
	bundle := testBundle()
	output := bundle.Tiers[0]
	policy := testPolicy()
	review := testEvaluation(bundle, output, policy)
	files, manifestPath := syntheticM7Evidence(t, bundle, output, review, policy, false, "")
	wrongLimits := testWordLimits()
	wrongLimits[output.Tier]++
	if _, err := AuditM7Evidence(files, manifestPath, bundle, output, review, policy, wrongLimits); err == nil ||
		!strings.Contains(err.Error(), "canonical encoding") {
		t.Fatalf("legacy numeric-score manifest was not refused before evaluation: %v", err)
	}
}

func digestHex(data []byte) string {
	digest := sha256.Sum256(data)
	return hex.EncodeToString(digest[:])
}

func testEvidenceTime() time.Time {
	return time.Date(2026, time.October, 20, 12, 0, 0, 0, time.UTC)
}
