package solver

import (
	"context"
	"crypto/sha256"
	_ "embed"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"strings"

	"github.com/DarthCeltic/MathCase/internal/state"
)

//go:embed MathCaseAudit.lean
var leanBoundAuditSource string

const leanBoundDriver = "import MathCaseAudit\ndef main (args : List String) : IO Unit := mathcaseAudit args\n"

type LeanBoundAuditEvidence struct {
	TargetSourceSHA256  string               `json:"target_source_sha256"`
	CheckerSourceSHA256 string               `json:"checker_source_sha256"`
	TargetArtifact      []byte               `json:"target_artifact_base64"`
	TargetSHA256        string               `json:"target_sha256"`
	CheckerArtifact     []byte               `json:"checker_artifact_base64"`
	CheckerSHA256       string               `json:"checker_sha256"`
	CandidateSHA256     string               `json:"candidate_sha256"`
	TargetExecution     LeanSandboxExecution `json:"target_execution"`
	CheckerExecution    LeanSandboxExecution `json:"checker_execution"`
	KernelExecution     LeanSandboxExecution `json:"kernel_execution"`
	AuditExecution      LeanSandboxExecution `json:"audit_execution"`
	Stdout              string               `json:"stdout"`
	StdoutSHA256        string               `json:"stdout_sha256"`
	Stderr              string               `json:"stderr"`
	StderrSHA256        string               `json:"stderr_sha256"`
}

func leanBytesDigest(data []byte) string {
	digest := sha256.Sum256(data)
	return hex.EncodeToString(digest[:])
}

func leanBoundTarget(statement string, imports []string) (string, error) {
	proposition, _, err := normalizeLeanProblemStatement(statement)
	if err != nil {
		return "", err
	}
	var out strings.Builder
	for _, name := range imports {
		fmt.Fprintf(&out, "import %s\n", name)
	}
	fmt.Fprintf(&out, "def MathCaseTrusted.target : Prop :=\n  (%s)\n", proposition)
	return out.String(), nil
}

func boundCheckerSource() string {
	return strings.ReplaceAll(leanBoundAuditSource, "MathCaseSubmitted", "MathCaseCandidate")
}

type preparedLeanBoundAudit struct {
	evidence LeanBoundAuditEvidence
}

func prepareLeanBoundAudit(ctx context.Context, runtime leanSnapshotRuntime, workspace, statement string, imports []string, limit int) (*preparedLeanBoundAudit, error) {
	target, err := leanBoundTarget(statement, imports)
	if err != nil {
		return nil, err
	}
	checker := boundCheckerSource()
	prepared := &preparedLeanBoundAudit{evidence: LeanBoundAuditEvidence{
		TargetSourceSHA256: leanBytesDigest([]byte(target)), CheckerSourceSHA256: leanBytesDigest([]byte(checker)),
	}}
	for _, item := range []struct {
		name, source string
		artifact     *[]byte
		digest       *string
		execution    *LeanSandboxExecution
	}{
		{"MathCaseTrusted", target, &prepared.evidence.TargetArtifact, &prepared.evidence.TargetSHA256, &prepared.evidence.TargetExecution},
		{"MathCaseAudit", checker, &prepared.evidence.CheckerArtifact, &prepared.evidence.CheckerSHA256, &prepared.evidence.CheckerExecution},
	} {
		input, err := writeLeanCandidateInput(workspace, item.name+".lean", []byte(item.source))
		if err != nil {
			return nil, err
		}
		output := filepath.Join(workspace, item.name+"-output")
		if err := os.Mkdir(output, 0o777); err != nil {
			return nil, err
		}
		if err := os.Chmod(output, 0o777); err != nil {
			return nil, err
		}
		name := item.name + ".lean"
		artifact := item.name + ".olean"
		stdout, stderr, runErr, execution := runLeanSnapshotCommand(ctx, runtime, input, name,
			leanBytesDigest([]byte(item.source)), output, artifact,
			[]string{"--root=/mathcase/input", "-o", "/mathcase/output/" + artifact, "/mathcase/input/" + name}, limit)
		if runErr != nil || stdout.truncated || stderr.truncated || stderr.String() != "" {
			return nil, fmt.Errorf("build trusted Lean artifact %s: %v: %s", item.name, runErr, stderr.String())
		}
		data, status, err := captureLeanCompiledArtifact(output, artifact)
		if err != nil || status != "CAPTURED" {
			return nil, fmt.Errorf("capture trusted Lean artifact %s: %s: %v", item.name, status, err)
		}
		*item.artifact, *item.digest, *item.execution = data, leanBytesDigest(data), execution
	}
	return prepared, nil
}

type boundLeanVerdict struct {
	Status string   `json:"status"`
	Reason string   `json:"reason,omitempty"`
	Axioms []string `json:"axioms"`
}

func parseBoundLeanVerdict(output string, allowed []string) (boundLeanVerdict, error) {
	var verdict boundLeanVerdict
	decoder := json.NewDecoder(strings.NewReader(output))
	decoder.DisallowUnknownFields()
	if err := decoder.Decode(&verdict); err != nil {
		return verdict, err
	}
	var trailing any
	if err := decoder.Decode(&trailing); !errors.Is(err, io.EOF) {
		return verdict, errors.New("trailing Lean audit output")
	}
	if verdict.Axioms == nil || !(verdict.Status == "ACCEPT" && verdict.Reason == "" ||
		verdict.Status == "REJECT" && verdict.Reason == "AXIOM_POLICY") {
		return verdict, errors.New("Lean audit rejected target or returned an invalid verdict")
	}
	seen := map[string]bool{}
	for _, name := range verdict.Axioms {
		if state.ValidateIdentifier("observed Lean axiom", name) != nil || seen[name] {
			return verdict, errors.New("invalid or duplicate audited axiom")
		}
		seen[name] = true
	}
	if (verdict.Status == "ACCEPT") == hasUnapprovedAxiom(verdict.Axioms, stringSet(allowed)) {
		return verdict, errors.New("Lean audit verdict conflicts with allowed axioms")
	}
	return verdict, nil
}

func stringSet(values []string) map[string]struct{} {
	result := make(map[string]struct{}, len(values))
	for _, value := range values {
		result[value] = struct{}{}
	}
	return result
}

func boundAxiomOutput(names []string) string {
	if len(names) == 0 {
		return "'mathcase_candidate' does not depend on any axioms\n"
	}
	return "'mathcase_candidate' depends on axioms: [" + strings.Join(names, ", ") + "]\n"
}

func runLeanBoundAudit(ctx context.Context, runtime leanSnapshotRuntime, workspace string, prepared *preparedLeanBoundAudit, candidate []byte, allowed []string, limit int) (*LeanBoundAuditEvidence, boundLeanVerdict, error) {
	var empty boundLeanVerdict
	bound := filepath.Join(workspace, "bound")
	if err := os.Mkdir(bound, 0o700); err != nil {
		return nil, empty, err
	}
	for name, data := range map[string][]byte{
		"MathCaseTrusted.olean":   prepared.evidence.TargetArtifact,
		"MathCaseAudit.olean":     prepared.evidence.CheckerArtifact,
		"MathCaseCandidate.olean": candidate,
	} {
		if err := os.WriteFile(filepath.Join(bound, name), data, 0o444); err != nil {
			return nil, empty, err
		}
	}
	driver, err := writeLeanCandidateInput(workspace, "MathCaseDriver.lean", []byte(leanBoundDriver))
	if err != nil {
		return nil, empty, err
	}
	kernelStdout, kernelStderr, kernelErr, kernelExecution := runLeanSnapshotBoundCommand(ctx, runtime, driver, "MathCaseDriver.lean",
		leanBytesDigest([]byte(leanBoundDriver)), "", "", []string{"MathCaseCandidate"}, limit, nil, false, bound)
	if kernelErr != nil || kernelStdout.truncated || kernelStderr.truncated || kernelStderr.String() != "" {
		return nil, empty, fmt.Errorf("recheck compiled Lean kernel: %v: %s", kernelErr, kernelStderr.String())
	}
	if err := verifyLeanBoundArtifacts(bound, prepared.evidence, candidate, LeanAuditInputNotRederived); err != nil {
		return nil, empty, err
	}
	args := append([]string{"--run", "/mathcase/input/MathCaseDriver.lean", "mathcase_candidate"}, allowed...)
	stdout, stderr, runErr, execution := runLeanSnapshotBoundCommand(ctx, runtime, driver, "MathCaseDriver.lean",
		leanBytesDigest([]byte(leanBoundDriver)), "", "", args, limit, nil, false, bound)
	if runErr != nil || stdout.truncated || stderr.truncated || stderr.String() != "" {
		return nil, empty, fmt.Errorf("execute isolated Lean audit: %v: %s", runErr, stderr.String())
	}
	// The audit window is closed: the same files, byte for byte, must still be what the
	// audit was given. Nothing outside the audit container may have rewritten them.
	if err := verifyLeanBoundArtifacts(bound, prepared.evidence, candidate, LeanArtifactChangedDuringAudit); err != nil {
		return nil, empty, err
	}
	verdict, err := parseBoundLeanVerdict(stdout.String(), allowed)
	if err != nil {
		return nil, empty, fmt.Errorf("inspect Lean target: %w: %s", err, stdout.String())
	}
	evidence := prepared.evidence
	evidence.CandidateSHA256 = leanBytesDigest(candidate)
	evidence.KernelExecution = kernelExecution
	evidence.AuditExecution = execution
	evidence.Stdout, evidence.Stderr = stdout.String(), stderr.String()
	evidence.StdoutSHA256, evidence.StderrSHA256 = stdout.SHA256(), stderr.SHA256()
	return &evidence, verdict, nil
}

// Compare the mounted files with the bytes captured before submission and the
// candidate artifact captured from its isolated compiler. The expected hashes
// remain in memory throughout the kernel check and audit.
//
// The check runs twice, once before the kernel recheck and audit and once after, and the
// code names which: LeanAuditInputNotRederived before, LeanArtifactChangedDuringAudit after.
func verifyLeanBoundArtifacts(bound string, evidence LeanBoundAuditEvidence, candidate []byte, code string) error {
	// The audit's module search path starts at this directory, so an extra file could
	// shadow a module the audit imports. Only the three artifacts, as regular files; a missing one fails the byte comparison below.
	entries, err := os.ReadDir(bound)
	if err != nil {
		return newLeanContainmentError(code, "the bound Lean artifact directory cannot be listed: %v", err)
	}
	expected := map[string]bool{"MathCaseTrusted.olean": true, "MathCaseAudit.olean": true, "MathCaseCandidate.olean": true}
	for _, entry := range entries {
		if !expected[entry.Name()] || !entry.Type().IsRegular() {
			return newLeanContainmentError(code, "the bound Lean artifact directory holds %q, which the verifier did not write as a regular file", entry.Name())
		}
	}
	for _, item := range []struct {
		name string
		data []byte
		sha  string
	}{
		{"MathCaseTrusted.olean", evidence.TargetArtifact, evidence.TargetSHA256},
		{"MathCaseAudit.olean", evidence.CheckerArtifact, evidence.CheckerSHA256},
		{"MathCaseCandidate.olean", candidate, leanBytesDigest(candidate)},
	} {
		if leanBytesDigest(item.data) != item.sha {
			return newLeanContainmentError(code, "bound Lean artifact %s differs from the bytes captured by the verifier", item.name)
		}
		data, err := os.ReadFile(filepath.Join(bound, item.name))
		if err != nil || leanBytesDigest(data) != item.sha {
			return newLeanContainmentError(code, "bound Lean artifact %s is not the bytes the verifier re-derived", item.name)
		}
	}
	return nil
}

func validateLeanBoundAudit(evidence *LeanBoundAuditEvidence, receipt LeanVerificationReceipt, problemStatement string, manifest LeanSnapshotManifest) (boundLeanVerdict, error) {
	var empty boundLeanVerdict
	if evidence == nil {
		return empty, errors.New("missing isolated Lean audit evidence")
	}
	target, err := leanBoundTarget(problemStatement, receipt.Imports)
	if err != nil {
		return empty, err
	}
	if evidence.TargetSourceSHA256 != leanBytesDigest([]byte(target)) ||
		evidence.CheckerSourceSHA256 != leanBytesDigest([]byte(boundCheckerSource())) ||
		len(evidence.TargetArtifact) == 0 || len(evidence.CheckerArtifact) == 0 ||
		evidence.TargetSHA256 != leanBytesDigest(evidence.TargetArtifact) ||
		evidence.CheckerSHA256 != leanBytesDigest(evidence.CheckerArtifact) ||
		evidence.CandidateSHA256 != receipt.CompiledArtifactSHA256 ||
		evidence.StdoutSHA256 != leanBytesDigest([]byte(evidence.Stdout)) ||
		evidence.StderrSHA256 != leanBytesDigest([]byte(evidence.Stderr)) || evidence.Stderr != "" {
		return empty, errors.New("Lean audit artifacts or outputs do not match their bindings")
	}
	for _, item := range []struct {
		execution LeanSandboxExecution
		name      string
	}{
		{evidence.TargetExecution, "MathCaseTrusted"}, {evidence.CheckerExecution, "MathCaseAudit"},
	} {
		if item.execution.ExitCode == nil || *item.execution.ExitCode != 0 || item.execution.TimedOut {
			return empty, errors.New("Lean trusted artifact build did not complete")
		}
		if err := validateLeanSnapshotInvocation(item.execution, receipt.ExecutionImage, strings.Join(manifest.ModuleSearchPath, ":"),
			item.name+".lean", item.name+".olean", true); err != nil {
			return empty, err
		}
	}
	runtime := leanSnapshotRuntime{Image: receipt.ExecutionImage, Manifest: manifest, Imports: receipt.Imports}
	if evidence.KernelExecution.ExitCode == nil || *evidence.KernelExecution.ExitCode != 0 || evidence.KernelExecution.TimedOut {
		return empty, errors.New("Lean kernel recheck did not complete")
	}
	if err := validateLeanBoundKernelInvocation(evidence.KernelExecution, runtime, receipt.AllowedAxioms); err != nil {
		return empty, err
	}
	if evidence.AuditExecution.ExitCode == nil || *evidence.AuditExecution.ExitCode != 0 || evidence.AuditExecution.TimedOut {
		return empty, errors.New("Lean audit did not complete")
	}
	if err := validateLeanBoundAuditInvocation(evidence.AuditExecution, runtime, receipt.AllowedAxioms); err != nil {
		return empty, err
	}
	return parseBoundLeanVerdict(evidence.Stdout, receipt.AllowedAxioms)
}
