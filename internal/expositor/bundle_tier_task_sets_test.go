package expositor_test

import (
	"strings"
	"testing"

	"github.com/DarthCeltic/MathCase/internal/domain"
	"github.com/DarthCeltic/MathCase/internal/expositor"
	"github.com/DarthCeltic/MathCase/internal/testutil/m7evidence"
)

// All fixtures here are synthetic plumbing fixtures; nothing is a learner observation.

func tierTaskSets(t *testing.T, fixture *m7evidence.V2BundleFixture) map[domain.AudienceTier]domain.M7StudentTaskSetV1 {
	t.Helper()
	sets := make(map[domain.AudienceTier]domain.M7StudentTaskSetV1, len(fixture.ManifestPaths))
	for tier, path := range fixture.ManifestPaths {
		set, err := expositor.ReadM7StudentTaskSet(fixture.EvidenceFS, path)
		if err != nil {
			t.Fatalf("read the %s frozen task set: %v", tier, err)
		}
		sets[tier] = set
	}
	return sets
}

func tierBundleRequest(fixture *m7evidence.V2BundleFixture) expositor.M7BundleEvidenceAuditRequest {
	return expositor.M7BundleEvidenceAuditRequest{
		EvidenceFS: fixture.EvidenceFS, ManifestPaths: fixture.ManifestPaths, Bundle: fixture.Bundle,
		Reviews: fixture.Reviews, Policy: fixture.Policy, WordLimits: fixture.WordLimits,
	}
}

func tierSpecificFixture(t *testing.T) *m7evidence.V2BundleFixture {
	t.Helper()
	fixture, err := m7evidence.NewSyntheticV2BundleFixtureWithOptions("synthetic-tier-task-sets-problem", "synthetic-tier-task-sets",
		m7evidence.V2BundleOptions{TierSpecificExpositions: true, AuthorProviderCallID: "synthetic-tier-task-sets-provider-call"})
	if err != nil {
		t.Fatalf("build the tier-specific synthetic fixture: %v", err)
	}
	return fixture
}

func TestBundleAuditReadsEachTierItsOwnFrozenTaskSetWhenNoneIsSupplied(t *testing.T) {
	fixture := tierSpecificFixture(t)
	report, err := expositor.AuditM7BundleEvidence(tierBundleRequest(fixture))
	if err != nil {
		t.Fatalf("five tiers that differ only in explanation text must reopen: %v", err)
	}
	if !report.IntegrityVerified || len(report.Tiers) != 5 {
		t.Fatalf("report = %+v, want five integrity-verified tiers", report)
	}
}

func TestBundleAuditAcceptsExplicitPerTierFrozenTaskSets(t *testing.T) {
	fixture := tierSpecificFixture(t)
	request := tierBundleRequest(fixture)
	request.StudentTaskSets = tierTaskSets(t, fixture)
	if _, err := expositor.AuditM7BundleEvidence(request); err != nil {
		t.Fatalf("explicit per-tier sets that differ only in explanation text must reopen: %v", err)
	}
}

func TestBundleAuditRefusesMissingPerTierTaskSetNamingTheTier(t *testing.T) {
	fixture := tierSpecificFixture(t)
	request := tierBundleRequest(fixture)
	sets := tierTaskSets(t, fixture)
	delete(sets, domain.TierMaster)
	request.StudentTaskSets = sets
	_, err := expositor.AuditM7BundleEvidence(request)
	if err == nil || !strings.Contains(err.Error(), string(domain.TierMaster)) || !strings.Contains(err.Error(), "missing") {
		t.Fatalf("missing MASTER frozen task set error = %v, want a refusal naming the tier", err)
	}
}

func TestBundleAuditRefusesAnyTierSetDifferenceBeyondExplanationText(t *testing.T) {
	changes := map[string]func(set *domain.M7StudentTaskSetV1){
		"randomization seed": func(set *domain.M7StudentTaskSetV1) { set.RandomizationSeed += "-changed" },
		"trial plan": func(set *domain.M7StudentTaskSetV1) {
			set.TrialPlan = append([]domain.M7StudentTrialPlanV1(nil), set.TrialPlan...)
			set.TrialPlan[0].BaselineSequence, set.TrialPlan[0].ExpositionSequence = set.TrialPlan[0].ExpositionSequence, set.TrialPlan[0].BaselineSequence
		},
		"system prompt": func(set *domain.M7StudentTaskSetV1) { set.SystemPrompt += " changed" },
		"answer key":    func(set *domain.M7StudentTaskSetV1) { set.AnswerKeySHA256 = strings.Repeat("a", 64) },
	}
	for name, change := range changes {
		t.Run(name, func(t *testing.T) {
			fixture := tierSpecificFixture(t)
			request := tierBundleRequest(fixture)
			sets := tierTaskSets(t, fixture)
			bachelor := sets[domain.TierBachelor]
			change(&bachelor)
			sets[domain.TierBachelor] = bachelor
			request.StudentTaskSets = sets
			_, err := expositor.AuditM7BundleEvidence(request)
			if err == nil || !strings.Contains(err.Error(), string(domain.TierBachelor)) || !strings.Contains(err.Error(), "beyond the explanation text") {
				t.Fatalf("a changed %s must be refused naming the tier and the rule: %v", name, err)
			}
		})
	}
}

func TestBundleAuditRefusesExplanationHashThatIsNotTheTiersOwnText(t *testing.T) {
	fixture := tierSpecificFixture(t)
	request := tierBundleRequest(fixture)
	sets := tierTaskSets(t, fixture)
	doctorate := sets[domain.TierDoctorate]
	doctorate.ExpositionText += " extra"
	sets[domain.TierDoctorate] = doctorate
	request.StudentTaskSets = sets
	if _, err := expositor.AuditM7BundleEvidence(request); err == nil {
		t.Fatal("an explanation text whose hash is not the recorded hash was accepted")
	}
}

func TestBundleAuditStillAcceptsOneSharedSetForAllTiersAndRefusesItForTierSpecificText(t *testing.T) {
	shared, err := m7evidence.NewSyntheticV2BundleFixture()
	if err != nil {
		t.Fatalf("build the shared-text fixture: %v", err)
	}
	request := tierBundleRequest(shared)
	request.StudentTaskSet = shared.StudentTaskSet
	if _, err := expositor.AuditM7BundleEvidence(request); err != nil {
		t.Fatalf("the one-text rule must keep working for evidence recorded under it: %v", err)
	}
	// Control: one explicit set applied to tier-specific evidence is still refused, so the gate is not widened.
	specific := tierSpecificFixture(t)
	controlRequest := tierBundleRequest(specific)
	controlRequest.StudentTaskSet = specific.StudentTaskSet
	if _, err := expositor.AuditM7BundleEvidence(controlRequest); err == nil {
		t.Fatal("a single caller-frozen set was accepted for tiers whose manifests bind different explanation text")
	}
}

func TestBundleAuditRefusesBothASingleSetAndPerTierSets(t *testing.T) {
	fixture := tierSpecificFixture(t)
	request := tierBundleRequest(fixture)
	request.StudentTaskSet = fixture.StudentTaskSet
	request.StudentTaskSets = tierTaskSets(t, fixture)
	if _, err := expositor.AuditM7BundleEvidence(request); err == nil {
		t.Fatal("a request that names both one shared set and per-tier sets was accepted")
	}
}
