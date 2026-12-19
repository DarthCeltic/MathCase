package expositor_test

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"testing/fstest"
	"time"

	"github.com/DarthCeltic/MathCase/internal/domain"
	"github.com/DarthCeltic/MathCase/internal/expositor"
	"github.com/DarthCeltic/MathCase/internal/testutil/m7evidence"
)

func TestSyntheticM7V2BundleFixtureReopensAllFiveTiers(t *testing.T) {
	fixture, err := m7evidence.NewSyntheticV2BundleFixture()
	if err != nil {
		t.Fatalf("NewSyntheticV2BundleFixture() error = %v", err)
	}
	report, err := expositor.AuditM7BundleEvidence(expositor.M7BundleEvidenceAuditRequest{
		EvidenceFS: fixture.EvidenceFS, ManifestPaths: fixture.ManifestPaths, Bundle: fixture.Bundle,
		Reviews: fixture.Reviews, Policy: fixture.Policy, WordLimits: fixture.WordLimits,
		StudentTaskSet: fixture.StudentTaskSet,
	})
	if err != nil {
		t.Fatalf("AuditM7BundleEvidence(synthetic plumbing fixture) error = %v", err)
	}
	if !report.IntegrityVerified || report.ExternalIdentityAuthenticated || report.Disposition != expositor.M7AuditBlocked || len(report.Tiers) != 5 {
		t.Fatalf("AuditM7BundleEvidence(synthetic plumbing fixture) = %+v, want five integrity-verified tiers blocked for identity", report)
	}
	if report.Tiers[0].Audit.StudentTrialCount != len(fixture.StudentTaskSet.TrialPlan) {
		t.Fatalf("AuditM7BundleEvidence() student trial count = %d, want %d", report.Tiers[0].Audit.StudentTrialCount, len(fixture.StudentTaskSet.TrialPlan))
	}
}

func TestSyntheticM7V2BundleAuditRejectsReboundIntegrityFailures(t *testing.T) {
	tests := []struct {
		name   string
		mutate func(*testing.T, *m7evidence.V2BundleFixture)
		want   string
	}{
		{
			name: "raw role output tamper",
			mutate: func(t *testing.T, fixture *m7evidence.V2BundleFixture) {
				manifest := readFixtureManifest(t, fixture, domain.TierBachelor)
				file := fixture.EvidenceFS[manifest.RoundTrip.OutputPath]
				file.Data = append(file.Data, ' ')
			},
			want: "digest mismatch",
		},
		{
			name: "missing student run receipt",
			mutate: func(t *testing.T, fixture *m7evidence.V2BundleFixture) {
				manifest := readFixtureManifest(t, fixture, domain.TierBachelor)
				delete(fixture.EvidenceFS, manifest.StudentTrials[0].RunReceiptPath)
			},
			want: "read run receipt",
		},
		{
			name: "caller lift mismatch",
			mutate: func(t *testing.T, fixture *m7evidence.V2BundleFixture) {
				review := fixture.Reviews[domain.TierBachelor]
				review.Student.ProgressLift = 0.25
				fixture.Reviews[domain.TierBachelor] = review
			},
			want: "recomputed student",
		},
		{
			name: "wrong caller word limit",
			mutate: func(t *testing.T, fixture *m7evidence.V2BundleFixture) {
				fixture.WordLimits[domain.TierBachelor]++
			},
			want: "exact evaluated context",
		},
		{
			name: "missing tier manifest",
			mutate: func(t *testing.T, fixture *m7evidence.V2BundleFixture) {
				delete(fixture.ManifestPaths, domain.TierBachelor)
			},
			want: "exactly five manifest paths",
		},
		{
			name: "mislabelled role binding",
			mutate: func(t *testing.T, fixture *m7evidence.V2BundleFixture) {
				manifest := readFixtureManifest(t, fixture, domain.TierBachelor)
				manifest.RoundTrip.Role = domain.M7RunCanon
				writeFixtureManifest(t, fixture, domain.TierBachelor, manifest)
			},
			want: "round-trip evidence",
		},
	}
	for _, test := range tests {
		t.Run(test.name, func(t *testing.T) {
			fixture, err := m7evidence.NewSyntheticV2BundleFixture()
			if err != nil {
				t.Fatalf("NewSyntheticV2BundleFixture() error = %v", err)
			}
			test.mutate(t, fixture)
			_, err = auditSyntheticFixture(fixture)
			if err == nil || !strings.Contains(strings.ToLower(err.Error()), strings.ToLower(test.want)) {
				t.Fatalf("AuditM7BundleEvidence(mutated %s fixture) error = %v, want refusal containing %q", test.name, err, test.want)
			}
		})
	}
}

func TestSyntheticM7V2BundleAuditRejectsDuplicateAuthorTierAndSharedAuthorMismatch(t *testing.T) {
	t.Run("duplicate author tier", func(t *testing.T) {
		fixture, err := m7evidence.NewSyntheticV2BundleFixture()
		if err != nil {
			t.Fatal(err)
		}
		manifest := readFixtureManifest(t, fixture, domain.TierBachelor)
		var output domain.M7AuthorOutputV1
		if err := json.Unmarshal(fixture.EvidenceFS[manifest.Author.OutputPath].Data, &output); err != nil {
			t.Fatal(err)
		}
		output.Tiers[4].Tier = output.Tiers[0].Tier
		outputBytes, err := json.Marshal(output)
		if err != nil {
			t.Fatal(err)
		}
		fixture.EvidenceFS[manifest.Author.OutputPath].Data = outputBytes
		var receipt domain.M7RunReceiptV2
		if err := json.Unmarshal(fixture.EvidenceFS[manifest.Author.RunReceiptPath].Data, &receipt); err != nil {
			t.Fatal(err)
		}
		receipt.OutputSHA256 = fixtureDigest(outputBytes)
		receiptBytes, err := json.Marshal(receipt)
		if err != nil {
			t.Fatal(err)
		}
		fixture.EvidenceFS[manifest.Author.RunReceiptPath].Data = receiptBytes
		manifest.Author.OutputSHA256 = receipt.OutputSHA256
		manifest.Author.RunReceiptSHA256 = fixtureDigest(receiptBytes)
		writeFixtureManifest(t, fixture, domain.TierBachelor, manifest)
		outputTier := fixture.Bundle.Tiers[2]
		_, err = expositor.AuditM7EvidenceWithStudentTaskSet(fixture.EvidenceFS, fixture.ManifestPaths[domain.TierBachelor], fixture.Bundle,
			outputTier, fixture.Reviews[domain.TierBachelor], fixture.Policy, fixture.WordLimits, fixture.StudentTaskSet)
		if err == nil || !strings.Contains(err.Error(), "duplicate author output tier") {
			t.Fatalf("AuditM7EvidenceWithStudentTaskSet(duplicate author tier) error = %v, want duplicate-tier refusal", err)
		}
	})

	t.Run("shared author mismatch", func(t *testing.T) {
		fixture, err := m7evidence.NewSyntheticV2BundleFixture()
		if err != nil {
			t.Fatal(err)
		}
		manifest := readFixtureManifest(t, fixture, domain.TierBachelor)
		var original domain.M7RunReceiptV2
		if err := json.Unmarshal(fixture.EvidenceFS[manifest.Author.RunReceiptPath].Data, &original); err != nil {
			t.Fatal(err)
		}
		alternate := original
		alternate.InputPath = "roles/author-alternate-input.json"
		inputBytes := []byte(`{"author_call_id":"same call, altered request"}`)
		fixture.EvidenceFS[alternate.InputPath] = &fstest.MapFile{Data: inputBytes}
		alternate.InputSHA256 = fixtureDigest(inputBytes)
		alternateBytes, err := json.Marshal(alternate)
		if err != nil {
			t.Fatal(err)
		}
		alternatePath := "roles/author-alternate-receipt.json"
		fixture.EvidenceFS[alternatePath] = &fstest.MapFile{Data: alternateBytes}
		manifest.Author.RunReceiptPath = alternatePath
		manifest.Author.RunReceiptSHA256 = fixtureDigest(alternateBytes)
		writeFixtureManifest(t, fixture, domain.TierBachelor, manifest)
		_, err = auditSyntheticFixture(fixture)
		if err == nil || !strings.Contains(err.Error(), "same author run, inputs") {
			t.Fatalf("AuditM7BundleEvidence(mismatched shared author request) error = %v, want shared-author refusal", err)
		}
	})
}

func TestSyntheticM7V2BundleAuditRejectsSharedAuthenticatedRolePrincipal(t *testing.T) {
	fixture, err := m7evidence.NewSyntheticV2BundleFixture()
	if err != nil {
		t.Fatal(err)
	}
	manifest := readFixtureManifest(t, fixture, domain.TierBachelor)
	var receipt domain.M7RunReceiptV2
	if err := json.Unmarshal(fixture.EvidenceFS[manifest.RoundTrip.RunReceiptPath].Data, &receipt); err != nil {
		t.Fatal(err)
	}
	receipt.Model.PrincipalID = "principal-author"
	receiptBytes, err := json.Marshal(receipt)
	if err != nil {
		t.Fatal(err)
	}
	fixture.EvidenceFS[manifest.RoundTrip.RunReceiptPath].Data = receiptBytes
	manifest.RoundTrip.RunReceiptSHA256 = fixtureDigest(receiptBytes)
	writeFixtureManifest(t, fixture, domain.TierBachelor, manifest)

	registry, err := syntheticFixtureTrustRegistry(t, fixture)
	if err != nil {
		t.Fatalf("syntheticFixtureTrustRegistry() error = %v", err)
	}
	_, err = expositor.AuditM7BundleEvidence(expositor.M7BundleEvidenceAuditRequest{
		EvidenceFS: fixture.EvidenceFS, ManifestPaths: fixture.ManifestPaths, Bundle: fixture.Bundle,
		Reviews: fixture.Reviews, Policy: fixture.Policy, WordLimits: fixture.WordLimits,
		StudentTaskSet: fixture.StudentTaskSet, IdentityTrustRegistry: registry,
	})
	if err == nil || !strings.Contains(err.Error(), "not independent") {
		t.Fatalf("AuditM7BundleEvidence(shared author/round-trip principal) error = %v, want role-independence refusal", err)
	}
}

func syntheticFixtureTrustRegistry(t *testing.T, fixture *m7evidence.V2BundleFixture) (*expositor.M7IdentityTrustRegistry, error) {
	t.Helper()
	entries := make([]expositor.M7IdentityTrustEntry, 0, 30)
	reviewedAt := time.Date(2026, time.October, 30, 12, 0, 0, 0, time.UTC)
	for _, tier := range []domain.AudienceTier{domain.TierHighSchool, domain.TierAssociate, domain.TierBachelor, domain.TierMaster, domain.TierDoctorate} {
		manifest := readFixtureManifest(t, fixture, tier)
		bindings := []domain.M7ArtifactBinding{manifest.Author, manifest.RoundTrip, manifest.Canon, manifest.Leakage}
		bindings = append(bindings, manifest.StudentTrials...)
		for _, binding := range bindings {
			var receipt domain.M7RunReceiptV2
			data := fixture.EvidenceFS[binding.RunReceiptPath].Data
			if err := json.Unmarshal(data, &receipt); err != nil {
				return nil, err
			}
			entries = append(entries, expositor.M7IdentityTrustEntry{
				Role: receipt.Role, CallID: receipt.CallID, RunID: receipt.RunID,
				ReceiptSHA256: fixtureDigest(data), PrincipalID: receipt.Model.PrincipalID,
				ReviewedBy: "synthetic-fixture-review", ReviewedAt: reviewedAt,
			})
		}
	}
	registryBytes, err := json.Marshal(expositor.M7IdentityTrustRegistry{
		SchemaVersion: expositor.M7IdentityTrustSchemaV1, Entries: entries,
	})
	if err != nil {
		return nil, err
	}
	path := filepath.Join(t.TempDir(), "synthetic-identity-registry.json")
	if err := os.WriteFile(path, registryBytes, 0o600); err != nil {
		return nil, err
	}
	registry, _, err := expositor.LoadM7IdentityTrustRegistry(path)
	return registry, err
}

func auditSyntheticFixture(fixture *m7evidence.V2BundleFixture) (expositor.M7BundleEvidenceAuditReport, error) {
	return expositor.AuditM7BundleEvidence(expositor.M7BundleEvidenceAuditRequest{
		EvidenceFS: fixture.EvidenceFS, ManifestPaths: fixture.ManifestPaths, Bundle: fixture.Bundle,
		Reviews: fixture.Reviews, Policy: fixture.Policy, WordLimits: fixture.WordLimits,
		StudentTaskSet: fixture.StudentTaskSet,
	})
}

func readFixtureManifest(t *testing.T, fixture *m7evidence.V2BundleFixture, tier domain.AudienceTier) domain.M7EvidenceManifestV2 {
	t.Helper()
	var manifest domain.M7EvidenceManifestV2
	if err := json.Unmarshal(fixture.EvidenceFS[fixture.ManifestPaths[tier]].Data, &manifest); err != nil {
		t.Fatalf("decode synthetic %s manifest: %v", tier, err)
	}
	return manifest
}

func writeFixtureManifest(t *testing.T, fixture *m7evidence.V2BundleFixture, tier domain.AudienceTier, manifest domain.M7EvidenceManifestV2) {
	t.Helper()
	data, err := json.Marshal(manifest)
	if err != nil {
		t.Fatalf("encode synthetic %s manifest: %v", tier, err)
	}
	fixture.EvidenceFS[fixture.ManifestPaths[tier]].Data = data
}

func fixtureDigest(data []byte) string {
	sum := sha256.Sum256(data)
	return hex.EncodeToString(sum[:])
}
