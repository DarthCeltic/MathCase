package expositor_test

import (
	"path/filepath"
	"strings"
	"testing"
	"time"

	"github.com/DarthCeltic/MathCase/internal/budget"
	"github.com/DarthCeltic/MathCase/internal/domain"
	"github.com/DarthCeltic/MathCase/internal/expositor"
	"github.com/DarthCeltic/MathCase/internal/testutil/m7evidence"
)

// TestFiveTierDossierWithTierCorrectSectionsReopensItsM7Evidence reproduces a suspected fault: a dossier whose five
// tier texts have the section counts the dossier reader demands (seven for high school and associate, eight for
// bachelor, master and doctorate) should reopen its own five-tier M7 evidence. The evidence here is internally
// consistent (every tier reopens against its own frozen task set), yet the dossier audit applies the high-school
// task set to all five tiers, so any tier whose text differs from the high-school text is refused.
//
// This test states the behaviour a fix must give, so it FAILS today. The failure message is the refusal.
// All identities and evidence are synthetic; nothing here is a learner observation or an accepted review.
func buildTierSectionsDossier(t *testing.T) (domain.Dossier, *m7evidence.V2BundleFixture) {
	t.Helper()
	const problemID, variant = "synthetic-tier-sections-problem", "synthetic-tier-sections"
	const providerCallID = "synthetic-tier-sections-provider-call"
	fixture, err := m7evidence.NewSyntheticV2BundleFixtureWithOptions(problemID, variant, m7evidence.V2BundleOptions{
		TierSpecificExpositions: true, AuthorProviderCallID: providerCallID,
	})
	if err != nil {
		t.Fatalf("build the tier-specific synthetic fixture: %v", err)
	}
	expositions, err := fixture.Bundle.ToDossierExpositions(fixture.Bundle.ProofSHA256, fixture.WordLimits)
	if err != nil {
		t.Fatalf("convert the bundle to dossier expositions: %v", err)
	}

	// Precondition 1: the texts have the tier-correct section counts the dossier reader demands.
	wantSections := map[domain.AudienceTier]int{
		domain.TierHighSchool: 7, domain.TierAssociate: 7, domain.TierBachelor: 8, domain.TierMaster: 8, domain.TierDoctorate: 8,
	}
	for _, exposition := range expositions {
		if got := len(strings.Split(exposition.Text, "\n\n")); got != wantSections[exposition.Tier] {
			t.Fatalf("precondition: %s text has %d sections, want %d", exposition.Tier, got, wantSections[exposition.Tier])
		}
	}

	// Precondition 2: each tier's evidence reopens against its own frozen task set, so the evidence itself is sound.
	evaluations := make([]domain.ExpositionEvaluation, 0, len(fixture.Bundle.Tiers))
	recordedAt := time.Date(2026, time.December, 17, 13, 0, 0, 0, time.UTC)
	for _, output := range fixture.Bundle.Tiers {
		manifestPath := fixture.ManifestPaths[output.Tier]
		taskSet, err := expositor.ReadM7StudentTaskSet(fixture.EvidenceFS, manifestPath)
		if err != nil {
			t.Fatalf("precondition: read the %s task set: %v", output.Tier, err)
		}
		evaluation, report, err := expositor.PersistEvaluationWithStudentTaskSet(fixture.Bundle, output, fixture.Reviews[output.Tier],
			fixture.Policy, fixture.WordLimits, recordedAt, fixture.EvidenceFS, manifestPath, taskSet)
		if err != nil || !report.IntegrityVerified {
			t.Fatalf("precondition: the %s evidence does not reopen against its own task set: %v", output.Tier, err)
		}
		evaluations = append(evaluations, evaluation)
	}

	// An author-call cost receipt that reconciles with the manifests' author provider call.
	ledgerPath := filepath.Join(t.TempDir(), "synthetic-cost-ledger.jsonl")
	receipt := syntheticAuthorCostReceipt(t, ledgerPath, problemID, fixture.Bundle.AuthorCallID, providerCallID)

	dossier := domain.Dossier{
		Problem: domain.MathProblem{ID: problemID},
		Attempts: []domain.SolverAttempt{{
			ID: "synthetic-tier-sections-attempt", ProblemID: problemID, VerifiedProofSHA256: fixture.Bundle.ProofSHA256,
			Outcome: domain.SolverOutcomePass,
		}},
		Expositions:           expositions,
		ExpositionEvaluations: evaluations,
		ExpositionWordLimits: &domain.ExpositionWordLimits{
			HighSchool: fixture.WordLimits[domain.TierHighSchool], Associate: fixture.WordLimits[domain.TierAssociate],
			Bachelor: fixture.WordLimits[domain.TierBachelor], Master: fixture.WordLimits[domain.TierMaster],
			Doctorate: fixture.WordLimits[domain.TierDoctorate],
		},
		AuthorCallAccounting: &receipt,
	}
	return dossier, fixture
}

func TestFiveTierDossierWithTierCorrectSectionsReopensItsM7Evidence(t *testing.T) {
	dossier, fixture := buildTierSectionsDossier(t)
	// The behaviour under test: the dossier reopens its own M7 evidence.
	report, err := expositor.AuditDossierExpositionEvidence(dossier, fixture.EvidenceFS)
	if err != nil {
		t.Fatalf("the five-tier dossier with tier-correct sections cannot reopen its own M7 evidence: %v", err)
	}
	if !report.IntegrityVerified {
		t.Fatalf("the dossier audit returned no error but did not verify integrity: %+v", report)
	}
}

// The control: the same dossier with the bachelor text replaced by a seven-section text (the high-school shape) is
// still refused, so accepting tier-specific task sets does not accept a wrong section count.
func TestFiveTierDossierWithAWrongSectionCountIsStillRefused(t *testing.T) {
	dossier, fixture := buildTierSectionsDossier(t)
	var highSchool string
	for _, exposition := range dossier.Expositions {
		if exposition.Tier == domain.TierHighSchool {
			highSchool = exposition.Text
		}
	}
	for i := range dossier.Expositions {
		if dossier.Expositions[i].Tier == domain.TierBachelor {
			dossier.Expositions[i].Text = highSchool
		}
	}
	if _, err := expositor.AuditDossierExpositionEvidence(dossier, fixture.EvidenceFS); err == nil {
		t.Fatal("a bachelor text with the wrong section count was accepted")
	}
}

func syntheticAuthorCostReceipt(t *testing.T, ledgerPath, problemID, callID, providerCallID string) budget.CostCallReceipt {
	t.Helper()
	session, err := budget.OpenCostSession(ledgerPath, budget.Limits{MaxRunMicros: 1000, MaxSessionMicros: 1000, MaxCandidateMicros: 1000})
	if err != nil {
		t.Fatal(err)
	}
	closed := false
	t.Cleanup(func() {
		if !closed {
			_ = session.Close()
		}
	})
	run, err := session.RunBudgetFor("synthetic-tier-sections-author-run")
	if err != nil {
		t.Fatal(err)
	}
	reservation, err := run.Reserve(100)
	if err != nil {
		t.Fatal(err)
	}
	started := time.Date(2026, time.December, 17, 12, 15, 0, 0, time.UTC)
	start := budget.CostRecord{
		ID: callID, CallState: budget.CallStarted, RunID: "synthetic-tier-sections-author-run",
		ProviderID: "synthetic-provider", AccountProfile: "synthetic-account", Model: "synthetic-author-model",
		ModelVersion: "fixture-v1", TaskID: budget.TaskM7Expositor, CandidateID: problemID,
		ProviderCallID: providerCallID, StartedAt: started, CostCeilingMicros: 100, EstimatedCostMicros: 100,
	}
	if err := session.Journal().BeginCall(start); err != nil {
		t.Fatal(err)
	}
	finish := start
	finish.CallState, finish.FinishedAt, finish.Latency = budget.CallFinished, started.Add(2*time.Second), 2*time.Second
	finish.ProviderOutcome, finish.GenerationOutcome, finish.DecoderOutcome = "returned", "complete", "accepted"
	if err := session.Journal().FinishCall(finish); err != nil {
		t.Fatal(err)
	}
	if err := reservation.Commit(100); err != nil {
		t.Fatal(err)
	}
	receipt, err := session.CallReceipt(callID)
	if err != nil {
		t.Fatal(err)
	}
	if err := session.Close(); err != nil {
		t.Fatal(err)
	}
	closed = true
	return receipt
}
