package solver

import (
	"strings"
	"testing"
)

// A receipt may keep untrusted axiom text only when it can never close a case: a compiler rejection with no
// compiled artifact. Anything that could close one, or that is not a known status, needs the isolated audit.

func TestForgedPassedReceiptWithoutIsolatedAuditIsRefused(t *testing.T) {
	problem, receipt := newSyntheticExecutionBoundAttemptReceipt(t, "PASSED")
	receipt.BoundAudit = nil
	_, err := ValidateExecutionBoundAttemptReceipt(receipt, problem)
	if err == nil || !strings.Contains(err.Error(), "isolated environment audit") {
		t.Fatalf("a PASSED receipt without the isolated audit = %v, want the audit refusal", err)
	}
	if passErr := ValidateExecutionBoundReceipt(receipt, problem); passErr == nil {
		t.Fatal("the pass-only reader accepted a PASSED receipt without the isolated audit")
	}
}

func TestCompilerRejectionWithACompiledArtifactAndNoAuditIsRefused(t *testing.T) {
	problem, receipt := newSyntheticExecutionBoundAttemptReceipt(t, "KERNEL_REJECTED")
	receipt.CompiledArtifactStatus = "CAPTURED"
	receipt.CompiledArtifact = []byte("synthetic compiled artifact bytes")
	receipt.CompiledArtifactSHA256 = digestHex(receipt.CompiledArtifact)
	receipt.CompiledArtifactSize = int64(len(receipt.CompiledArtifact))
	receipt.BoundAudit = nil
	_, err := ValidateExecutionBoundAttemptReceipt(receipt, problem)
	if err == nil {
		t.Fatal("a rejected receipt that carries a compiled artifact but no isolated audit was accepted")
	}
	if !strings.Contains(err.Error(), "isolated environment audit") {
		t.Fatalf("refusal = %v, want the isolated-audit refusal (not an incidental failure)", err)
	}
}

func TestReceiptWithAnUnknownStatusIsRefused(t *testing.T) {
	problem, receipt := newSyntheticExecutionBoundAttemptReceipt(t, "KERNEL_REJECTED")
	receipt.Status = "ACCEPTED_BY_HAND"
	_, err := ValidateExecutionBoundAttemptReceipt(receipt, problem)
	if err == nil || !strings.Contains(err.Error(), "not a recognised attempt status") {
		t.Fatalf("an unknown status = %v, want the unrecognised-status refusal", err)
	}
}

func TestCompilerRejectionWithoutAnArtifactKeepsItsUntrustedAxiomText(t *testing.T) {
	problem, receipt := newSyntheticExecutionBoundAttemptReceipt(t, "KERNEL_REJECTED")
	output := "/mathcase/input/MathCaseCandidate.lean:3:8: error: unsolved goals\n" +
		"'mathcase_candidate' depends on axioms: [Classical.choice, Quot.sound, propext, sorryAx]\n"
	receipt.StdoutExcerpt, receipt.AxiomOutput, receipt.StdoutSHA256 = output, output, digestHex([]byte(output))
	receipt.ObservedAxioms = []string{"Classical.choice", "Quot.sound", "propext", "sorryAx"}
	got, err := ValidateExecutionBoundAttemptReceipt(receipt, problem)
	if err != nil || got != LeanAttemptRejectedProof {
		t.Fatalf("a compiler rejection without an artifact = (%q, %v), want (%q, nil)", got, err, LeanAttemptRejectedProof)
	}
	if ValidateExecutionBoundReceipt(receipt, problem) == nil {
		t.Fatal("a rejection must never satisfy the pass-only reader")
	}
}

func TestIsolatedAuditCoversOnlyTheDefaultCandidateBinding(t *testing.T) {
	tests := []struct {
		name     string
		theorem  string
		module   string
		imported bool
		want     bool
	}{
		{"default", leanDefaultTheoremName, leanCandidateModuleName, false, true},
		{"transfer consumer", leanTransferTheoremName, leanTransferModuleName, true, false},
		{"prime sqrt2 replay", leanSqrt2ParentReplayTheoremR2, leanSqrt2ParentReplayModuleR2, false, false},
		{"default names with an imported artifact", leanDefaultTheoremName, leanCandidateModuleName, true, false},
		{"default theorem, other module", leanDefaultTheoremName, leanTransferModuleName, false, false},
	}
	for _, test := range tests {
		t.Run(test.name, func(t *testing.T) {
			if got := leanBindingCoveredByIsolatedAudit(test.theorem, test.module, test.imported); got != test.want {
				t.Fatalf("covered = %v, want %v", got, test.want)
			}
		})
	}
	if LeanIsolatedAuditNotCovered != "LEAN_ISOLATED_AUDIT_NOT_COVERED" {
		t.Fatalf("the named refusal changed: %q", LeanIsolatedAuditNotCovered)
	}
}
