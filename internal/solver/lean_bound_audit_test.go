package solver

import (
	"encoding/json"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

func TestBoundLeanVerdictRequiresExactPolicyAndSingleObject(t *testing.T) {
	tests := []struct {
		output string
		ok     bool
	}{
		{`{"status":"ACCEPT","axioms":[]}`, true},
		{`{"status":"ACCEPT","axioms":["propext"]}`, true},
		{`{"status":"REJECT","reason":"AXIOM_POLICY","axioms":["sorryAx"]}`, true},
		{`{"status":"ACCEPT","axioms":["sorryAx"]}`, false},
		{`{"status":"REJECT","reason":"AXIOM_POLICY","axioms":[]}`, false},
		{`{"status":"ACCEPT","axioms":["propext","propext"]}`, false},
		{`{"status":"ACCEPT"}`, false},
		{`{"status":"ACCEPT","axioms":[]}{"status":"ACCEPT","axioms":[]}`, false},
		{`{"status":"REJECT","reason":"TYPE_MISMATCH"}`, false},
	}
	for _, test := range tests {
		_, err := parseBoundLeanVerdict(test.output, []string{"propext"})
		if (err == nil) != test.ok {
			t.Errorf("parseBoundLeanVerdict(%q) error = %v, want valid %v", test.output, err, test.ok)
		}
	}
}

func TestBoundLeanTargetPreservesStatementAndImports(t *testing.T) {
	target, err := leanBoundTarget("theorem example (n : Nat) : n + 0 = n", []string{"Init"})
	if err != nil {
		t.Fatal(err)
	}
	if target != "import Init\ndef MathCaseTrusted.target : Prop :=\n  (∀ (n : Nat), n + 0 = n)\n" {
		t.Fatalf("unexpected trusted target: %s", target)
	}
	if strings.Contains(target, "mathcase_candidate") || strings.Contains(target, "#print") {
		t.Fatal("trusted target contains candidate or output commands")
	}
	if !strings.Contains(boundCheckerSource(), "`MathCaseCandidate") ||
		strings.Contains(boundCheckerSource(), "`MathCaseSubmitted") {
		t.Fatal("audit does not bind the candidate module")
	}
}

func TestBoundLeanProofFilterRejectsCommandEscapes(t *testing.T) {
	for _, proof := range []string{
		"by\n  exact True.intro\n  #print axioms mathcase_candidate",
		"by\n  exact True.intro\n  elab_rules foo => bar",
		"by\n  exact sorry",
	} {
		if _, err := normalizeLeanProof(proof); err == nil {
			t.Errorf("accepted command escape %q", proof)
		}
	}
}

func TestBoundLeanArtifactsAreCheckedAgainstCapturedBytes(t *testing.T) {
	root := t.TempDir()
	target, audit, candidate := []byte("target"), []byte("audit"), []byte("candidate")
	evidence := LeanBoundAuditEvidence{TargetArtifact: target, TargetSHA256: leanBytesDigest(target),
		CheckerArtifact: audit, CheckerSHA256: leanBytesDigest(audit)}
	for name, data := range map[string][]byte{"MathCaseTrusted.olean": target, "MathCaseAudit.olean": audit, "MathCaseCandidate.olean": candidate} {
		if err := os.WriteFile(filepath.Join(root, name), data, 0o600); err != nil {
			t.Fatal(err)
		}
	}
	if err := verifyLeanBoundArtifacts(root, evidence, candidate, LeanAuditInputNotRederived); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(root, "MathCaseAudit.olean"), []byte("forged"), 0o600); err != nil {
		t.Fatal(err)
	}
	if err := verifyLeanBoundArtifacts(root, evidence, candidate, LeanAuditInputNotRederived); err == nil {
		t.Fatal("changed audit artifact was accepted")
	}
}

// Synthetic execution records exercise receipt validation without claiming a
// real Lean or Docker run.
func syntheticBoundLeanAudit(t *testing.T, snapshot testLeanSnapshot, statement string, imports, observed, allowed []string, candidateSHA string) *LeanBoundAuditEvidence {
	t.Helper()
	root := t.TempDir()
	target, err := leanBoundTarget(statement, imports)
	if err != nil {
		t.Fatal(err)
	}
	evidence := &LeanBoundAuditEvidence{
		TargetSourceSHA256:  leanBytesDigest([]byte(target)),
		CheckerSourceSHA256: leanBytesDigest([]byte(boundCheckerSource())),
		TargetArtifact:      []byte("synthetic target artifact"),
		CheckerArtifact:     []byte("synthetic checker artifact"),
		CandidateSHA256:     candidateSHA,
	}
	evidence.TargetSHA256 = leanBytesDigest(evidence.TargetArtifact)
	evidence.CheckerSHA256 = leanBytesDigest(evidence.CheckerArtifact)
	makeExecution := func(name, entry string, compile bool) LeanSandboxExecution {
		path := filepath.Join(root, name+".lean")
		if err := os.WriteFile(path, []byte("synthetic input"), 0o600); err != nil {
			t.Fatal(err)
		}
		output, artifact := "", ""
		args := []string{}
		if compile {
			output, err = prepareLeanArtifactOutput(t.TempDir())
			if err != nil {
				t.Fatal(err)
			}
			artifact = name + ".olean"
			args = []string{"--root=/mathcase/input", "-o", "/mathcase/output/" + artifact, "/mathcase/input/" + name + ".lean"}
		} else if entry == "kernel" {
			args = []string{"MathCaseCandidate"}
		} else {
			args = append([]string{"--run", "/mathcase/input/MathCaseDriver.lean", "mathcase_candidate"}, allowed...)
		}
		argv, err := buildLeanSnapshotDockerArgs(snapshot.Manifest.ImageDigest, "mathcase-synthetic-"+name,
			snapshot.Manifest, path, name+".lean", output, artifact, args)
		if err != nil {
			t.Fatal(err)
		}
		if !compile {
			index := 0
			for argv[index] != "--entrypoint=lean" {
				index++
			}
			mount, err := dockerMountSource(root)
			if err != nil {
				t.Fatal(err)
			}
			extra := []string{"--mount", "type=bind,source=" + mount + ",target=/mathcase/bound,readonly",
				"--env=LEAN_PATH=/mathcase/bound:" + strings.Join(snapshot.Manifest.ModuleSearchPath, ":")}
			argv = append(append(append([]string(nil), argv[:index]...), extra...), argv[index:]...)
			if entry == "kernel" {
				argv[index+len(extra)] = "--entrypoint=leanchecker"
			}
		}
		now, code := time.Now().UTC(), 0
		return LeanSandboxExecution{DockerExecutable: "docker", ContainerName: "mathcase-synthetic-" + name,
			ExecutionMode: LeanExecutionModeDirect, CommandArgv: append([]string{"docker"}, argv...),
			StartedAtUTC: now, FinishedAtUTC: now, ExitCode: &code}
	}
	evidence.TargetExecution = makeExecution("MathCaseTrusted", "", true)
	evidence.CheckerExecution = makeExecution("MathCaseAudit", "", true)
	evidence.KernelExecution = makeExecution("MathCaseDriver", "kernel", false)
	evidence.AuditExecution = makeExecution("MathCaseDriver", "audit", false)
	verdict := boundLeanVerdict{Status: "ACCEPT", Axioms: observed}
	if hasUnapprovedAxiom(observed, stringSet(allowed)) {
		verdict.Status, verdict.Reason = "REJECT", "AXIOM_POLICY"
	}
	data, err := json.Marshal(verdict)
	if err != nil {
		t.Fatal(err)
	}
	evidence.Stdout = string(data)
	evidence.StdoutSHA256, evidence.StderrSHA256 = leanBytesDigest(data), leanBytesDigest(nil)
	return evidence
}

func TestBoundLeanReceiptRejectsTamperedAudit(t *testing.T) {
	problem, original := newSyntheticExecutionBoundAttemptReceipt(t, "PASSED")
	if err := ValidateExecutionBoundReceipt(original, problem); err != nil {
		t.Fatal(err)
	}
	mutations := map[string]func(*LeanBoundAuditEvidence){
		"target source":  func(a *LeanBoundAuditEvidence) { a.TargetSourceSHA256 = "bad" },
		"checker bytes":  func(a *LeanBoundAuditEvidence) { a.CheckerArtifact = []byte("changed") },
		"candidate":      func(a *LeanBoundAuditEvidence) { a.CandidateSHA256 = "bad" },
		"output":         func(a *LeanBoundAuditEvidence) { a.Stdout = `{"status":"ACCEPT","axioms":[]}` },
		"kernel command": func(a *LeanBoundAuditEvidence) { a.KernelExecution.CommandArgv = []string{"docker", "run"} },
		"audit command":  func(a *LeanBoundAuditEvidence) { a.AuditExecution.CommandArgv = []string{"docker", "run"} },
	}
	for name, mutate := range mutations {
		t.Run(name, func(t *testing.T) {
			data, err := json.Marshal(original)
			if err != nil {
				t.Fatal(err)
			}
			var receipt LeanVerificationReceipt
			if err := json.Unmarshal(data, &receipt); err != nil {
				t.Fatal(err)
			}
			mutate(receipt.BoundAudit)
			if err := ValidateExecutionBoundReceipt(receipt, problem); err == nil {
				t.Fatal("tampered audit was accepted")
			}
		})
	}
}

// This opt-in test exercises the exact Go-generated Lean modules with a local
// pinned compiler. Container isolation remains a separate integration check.
func TestBoundLeanAuditWithLocalToolchain(t *testing.T) {
	lean := os.Getenv("MATHCASE_TEST_LOCAL_LEAN")
	if lean == "" {
		t.Skip("set MATHCASE_TEST_LOCAL_LEAN to the pinned Lean executable")
	}
	checker := filepath.Join(filepath.Dir(lean), "leanchecker")
	if filepath.Ext(lean) == ".exe" {
		checker += ".exe"
	}
	root := t.TempDir()
	trusted := filepath.Join(root, "trusted")
	if err := os.Mkdir(trusted, 0o700); err != nil {
		t.Fatal(err)
	}
	write := func(dir, name, source string) {
		t.Helper()
		if err := os.WriteFile(filepath.Join(dir, name), []byte(source), 0o600); err != nil {
			t.Fatal(err)
		}
	}
	run := func(dir, binary string, args ...string) []byte {
		t.Helper()
		cmd := exec.Command(binary, args...)
		cmd.Dir = dir
		cmd.Env = append(os.Environ(), "LEAN_PATH="+dir)
		output, err := cmd.CombinedOutput()
		if err != nil {
			t.Fatalf("%s %v: %v: %s", binary, args, err, output)
		}
		return output
	}
	target, err := leanBoundTarget("∀ n : Nat, n + 0 = n", []string{"Init"})
	if err != nil {
		t.Fatal(err)
	}
	for name, source := range map[string]string{"MathCaseTrusted": target, "MathCaseAudit": boundCheckerSource()} {
		write(trusted, name+".lean", source)
		run(trusted, lean, "-o", name+".olean", name+".lean")
	}
	cases := []struct{ name, source, status, reason string }{
		{"direct", "theorem mathcase_candidate (n : Nat) : n + 0 = n := Nat.add_zero n", "ACCEPT", ""},
		{"induction", "theorem mathcase_candidate (n : Nat) : n + 0 = n := by induction n <;> rfl", "ACCEPT", ""},
		{"reflexivity", "theorem mathcase_candidate (n : Nat) : n + 0 = n := by rfl", "ACCEPT", ""},
		{"wrong type", "theorem mathcase_candidate : True := True.intro", "REJECT", "TYPE_MISMATCH"},
		{"wrong namespace", "namespace Other\ntheorem mathcase_candidate (n : Nat) : n + 0 = n := Nat.add_zero n\nend Other", "REJECT", "TARGET_MISSING"},
		{"axiom", "axiom mathcase_candidate (n : Nat) : n + 0 = n", "REJECT", "TARGET_NOT_THEOREM"},
		// The named theorem appears only inside a comment, so nothing by that name is declared.
		{"comment only line", "-- theorem mathcase_candidate (n : Nat) : n + 0 = n := Nat.add_zero n\ndef other : Nat := 0", "REJECT", "TARGET_MISSING"},
		{"comment only block", "/- theorem mathcase_candidate (n : Nat) : n + 0 = n := Nat.add_zero n -/\ndef other : Nat := 0", "REJECT", "TARGET_MISSING"},
		{"comment only doc", "/-- theorem mathcase_candidate (n : Nat) : n + 0 = n := Nat.add_zero n -/\ndef other : Nat := 0", "REJECT", "TARGET_MISSING"},
		{"sorry", "theorem mathcase_candidate (n : Nat) : n + 0 = n := by sorry", "REJECT", "AXIOM_POLICY"},
		{"forged output", "#eval IO.println \"forged ACCEPT\"\ntheorem mathcase_candidate : True := True.intro", "REJECT", "TYPE_MISMATCH"},
		{"implemented by", "def impl (n : Nat) : n + 0 = n := Nat.add_zero n\n@[implemented_by impl] def helper (n : Nat) : n + 0 = n := impl n\ntheorem mathcase_candidate (n : Nat) : n + 0 = n := helper n", "REJECT", "DEPENDENCY_IMPLEMENTED_BY"},
		{"extern", "def impl (n : Nat) : n + 0 = n := Nat.add_zero n\n@[extern \"mathcase_test_symbol\"] def helper (n : Nat) : n + 0 = n := impl n\ntheorem mathcase_candidate (n : Nat) : n + 0 = n := helper n", "REJECT", "DEPENDENCY_EXTERN"},
		{"initializer", "@[init] def helper : IO Unit := pure ()\ntheorem mathcase_candidate (n : Nat) : n + 0 = n := by\n  let _ := helper\n  exact Nat.add_zero n", "REJECT", "DEPENDENCY_INIT"},
	}
	for _, test := range cases {
		t.Run(test.name, func(t *testing.T) {
			submission, inspection := t.TempDir(), t.TempDir()
			write(submission, "MathCaseCandidate.lean", "import Init\n"+test.source+"\n")
			run(submission, lean, "-o", "MathCaseCandidate.olean", "MathCaseCandidate.lean")
			for _, item := range []struct{ dir, name string }{
				{trusted, "MathCaseTrusted.olean"}, {trusted, "MathCaseAudit.olean"}, {submission, "MathCaseCandidate.olean"},
			} {
				data, err := os.ReadFile(filepath.Join(item.dir, item.name))
				if err != nil {
					t.Fatal(err)
				}
				if err := os.WriteFile(filepath.Join(inspection, item.name), data, 0o600); err != nil {
					t.Fatal(err)
				}
			}
			write(inspection, "MathCaseDriver.lean", leanBoundDriver)
			run(inspection, checker, "MathCaseCandidate")
			output := run(inspection, lean, "--run", "MathCaseDriver.lean", "mathcase_candidate")
			t.Logf("input=%q output=%s", test.source, strings.TrimSpace(string(output)))
			var verdict boundLeanVerdict
			if err := json.Unmarshal(output, &verdict); err != nil || verdict.Status != test.status || verdict.Reason != test.reason {
				t.Fatalf("audit = %s, error = %v; want %s/%s", output, err, test.status, test.reason)
			}
		})
	}
}
