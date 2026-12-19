package solver

import (
	"context"
	"errors"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

// The tests in this file are the controls for the rule that a verdict depends only
// on what the isolated audit reads after every compile-step container is gone.
//
// Controls that need no container engine use this test binary as a fake Docker
// executable and run everywhere. Controls that need the real engine run when
// MATHCASE_CONTAINMENT_IMAGE names a local sandbox image (an image ID or digest
// that has sh and setsid); without it they are skipped, as the other container
// integration tests are, and the Linux release gate sets it.

const fakeContainmentDirEnv = "MATHCASE_TEST_FAKE_CONTAINMENT_DIR"

// init lets this test binary stand in for Docker. State lives in files under the
// directory the environment names:
//
//	present      a container of the step still exists (ps prints an id)
//	sticky       docker rm does not remove it
//	ps-fails     docker ps exits with an error
//	audit-ms     how long the audit step runs
//	kernel-ms    how long the kernel recheck runs
//
// The kernel and audit steps leave kernel-started and audit-started behind so a
// test can act inside that window.
func init() {
	dir := os.Getenv(fakeContainmentDirEnv)
	if dir == "" || len(os.Args) < 2 {
		return
	}
	exists := func(name string) bool { _, err := os.Stat(filepath.Join(dir, name)); return err == nil }
	millis := func(name string, fallback int) time.Duration {
		data, err := os.ReadFile(filepath.Join(dir, name))
		if err != nil {
			return time.Duration(fallback) * time.Millisecond
		}
		value := 0
		for _, digit := range strings.TrimSpace(string(data)) {
			value = value*10 + int(digit-'0')
		}
		return time.Duration(value) * time.Millisecond
	}
	switch os.Args[1] {
	case "ps":
		if exists("ps-fails") {
			os.Stderr.WriteString("engine unavailable\n")
			os.Exit(1)
		}
		if exists("present") {
			os.Stdout.WriteString("0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef\n")
		}
	case "rm":
		if !exists("sticky") {
			_ = os.Remove(filepath.Join(dir, "present"))
		}
	case "inspect":
		os.Stdout.WriteString("exited|false|0\n")
	case "stats":
		os.Exit(1)
	case "run":
		audit := false
		for _, arg := range os.Args {
			if arg == "--run" {
				audit = true
			}
		}
		if audit {
			_ = os.WriteFile(filepath.Join(dir, "audit-started"), []byte("1"), 0o600)
			time.Sleep(millis("audit-ms", 700))
			os.Stdout.WriteString(`{"status":"ACCEPT","axioms":[]}`)
		} else if exists("kernel-window") {
			_ = os.WriteFile(filepath.Join(dir, "kernel-started"), []byte("1"), 0o600)
			time.Sleep(millis("kernel-ms", 700))
		}
	}
	os.Exit(0)
}

type fakeContainment struct {
	dir string
}

func newFakeContainment(t *testing.T) fakeContainment {
	t.Helper()
	dir := t.TempDir()
	t.Setenv(fakeContainmentDirEnv, dir)
	return fakeContainment{dir: dir}
}

func (f fakeContainment) set(t *testing.T, name, contents string) {
	t.Helper()
	if err := os.WriteFile(filepath.Join(f.dir, name), []byte(contents), 0o600); err != nil {
		t.Fatal(err)
	}
}

func (f fakeContainment) waitFor(t *testing.T, name string) {
	t.Helper()
	deadline := time.Now().Add(20 * time.Second)
	for time.Now().Before(deadline) {
		if _, err := os.Stat(filepath.Join(f.dir, name)); err == nil {
			return
		}
		time.Sleep(10 * time.Millisecond)
	}
	t.Fatalf("fake Docker never reached %s", name)
}

func testExecutable(t *testing.T) string {
	t.Helper()
	self, err := os.Executable()
	if err != nil {
		t.Fatal(err)
	}
	return self
}

const testContainerName = "mathcase-0123456789abcdef0123456789abcdef"

// Baseline for the controls below: a gone container passes. Removing nothing makes it fail.
func TestCompileContainerAlreadyGoneIsConfirmed(t *testing.T) {
	newFakeContainment(t)
	removed, err := confirmLeanContainerGone(testExecutable(t), testContainerName)
	if err != nil || removed {
		t.Fatalf("a container that is not there must be confirmed gone without removal: removed=%v err=%v", removed, err)
	}
}

// Bites on: the forced removal in confirmLeanContainerGone (delete the `docker rm --force` call and the container stays, so the check returns COMPILE_PROCESSES_REMAIN).
func TestCompileContainerLeftBehindIsRemovedAndThenConfirmed(t *testing.T) {
	fake := newFakeContainment(t)
	fake.set(t, "present", "1")
	removed, err := confirmLeanContainerGone(testExecutable(t), testContainerName)
	if err != nil || !removed {
		t.Fatalf("a leftover container must be removed by the check: removed=%v err=%v", removed, err)
	}
	if _, statErr := os.Stat(filepath.Join(fake.dir, "present")); statErr == nil {
		t.Fatal("the leftover container was not removed")
	}
}

// Bites on: the second presence probe in confirmLeanContainerGone (treat it as gone and this control fails).
func TestCompileContainerThatCannotBeRemovedIsRefusedByName(t *testing.T) {
	fake := newFakeContainment(t)
	fake.set(t, "present", "1")
	fake.set(t, "sticky", "1")
	_, err := confirmLeanContainerGone(testExecutable(t), testContainerName)
	if LeanContainmentCode(err) != LeanCompileProcessesRemain {
		t.Fatalf("a container that survives removal must end in %s, got %v", LeanCompileProcessesRemain, err)
	}
}

// Bites on: the error branch of the first probe in confirmLeanContainerGone (treat a probe error as gone and this control fails).
func TestCompileContainerThatCannotBeProbedIsRefusedNotAssumedGone(t *testing.T) {
	fake := newFakeContainment(t)
	fake.set(t, "ps-fails", "1")
	_, err := confirmLeanContainerGone(testExecutable(t), testContainerName)
	if LeanContainmentCode(err) != LeanCompileProcessesRemain {
		t.Fatalf("an unanswered check must end in %s, got %v", LeanCompileProcessesRemain, err)
	}
}

// Bites on: leanContainerNamePattern in leanContainerPresent.
func TestContainerNamesTheVerifierDidNotCreateAreNeverProbed(t *testing.T) {
	newFakeContainment(t)
	for _, name := range []string{"", "other", "mathcase-", "mathcase-XYZ", "mathcase-0123456789abcdef; rm", "../mathcase-0123456789abcdef"} {
		if _, err := confirmLeanContainerGone(testExecutable(t), name); LeanContainmentCode(err) != LeanCompileProcessesRemain {
			t.Errorf("name %q must be refused by name, got %v", name, err)
		}
	}
}

// Bites on: the settleLeanContainer call in runLeanSnapshotBoundContainer (remove the call and a step with a surviving container returns no error).
func TestAStepThatLeavesProcessesBehindEndsInTheNamedRefusal(t *testing.T) {
	fake := newFakeContainment(t)
	fake.set(t, "present", "1")
	fake.set(t, "sticky", "1")
	runtime := fakeDockerRuntime(t, "1")
	runtime.Docker = testExecutable(t)
	t.Setenv(fakeDockerStepLogEnv, "")
	_, _, runErr, execution := runLeanSnapshotCommand(context.Background(), runtime, "", "", "", "", "", []string{"--version"}, 1<<16)
	if LeanContainmentCode(runErr) != LeanCompileProcessesRemain {
		t.Fatalf("expected %s, got %v", LeanCompileProcessesRemain, runErr)
	}
	if execution.ContainerGoneConfirmed {
		t.Fatal("a step whose container could not be removed must not be recorded as confirmed gone")
	}
}

// Bites on: the error branch of settleLeanContainer (return runErr alone and the named code is lost).
func TestAStepThatLeavesProcessesBehindFailsEvenWhenItsCommandFailed(t *testing.T) {
	fake := newFakeContainment(t)
	fake.set(t, "present", "1")
	fake.set(t, "sticky", "1")
	err := settleLeanContainer(testExecutable(t), &LeanSandboxExecution{ContainerName: testContainerName}, errors.New("exit status 1"))
	if LeanContainmentCode(err) != LeanCompileProcessesRemain {
		t.Fatalf("a failed step with a surviving container must carry the named refusal, got %v", err)
	}
}

// Bites on: settleLeanContainer setting ContainerGoneConfirmed.
func TestAStepWhoseContainerIsGoneIsRecordedAsConfirmed(t *testing.T) {
	newFakeContainment(t)
	runtime := fakeDockerRuntime(t, "1")
	runtime.Docker = testExecutable(t)
	t.Setenv(fakeDockerStepLogEnv, "")
	_, _, runErr, execution := runLeanSnapshotCommand(context.Background(), runtime, "", "", "", "", "", []string{"--version"}, 1<<16)
	if runErr != nil || !execution.ContainerGoneConfirmed {
		t.Fatalf("a clean step must be confirmed gone: err=%v confirmed=%v", runErr, execution.ContainerGoneConfirmed)
	}
	if !hasSandboxExecutionRecord(LeanSandboxExecution{ContainerGoneConfirmed: true}) {
		t.Fatal("the confirmation must count as an execution record")
	}
}

// Bites on: the `artifactRoot != ""` guard at the top of the bound branch in runLeanSnapshotBoundContainer (AUDIT_INPUT_NOT_RE_DERIVED for a compile-output directory handed to the audit).
func TestTheAuditStepRefusesToMountACompileStepsOutput(t *testing.T) {
	newFakeContainment(t)
	runtime := fakeDockerRuntime(t, "1")
	runtime.Docker = testExecutable(t)
	t.Setenv(fakeDockerStepLogEnv, "")
	workspace := t.TempDir()
	driver, err := writeLeanCandidateInput(workspace, "MathCaseDriver.lean", []byte(leanBoundDriver))
	if err != nil {
		t.Fatal(err)
	}
	output := filepath.Join(workspace, "output")
	if err := os.Mkdir(output, 0o777); err != nil {
		t.Fatal(err)
	}
	_, _, runErr, _ := runLeanSnapshotBoundCommand(context.Background(), runtime, driver, "MathCaseDriver.lean",
		leanBytesDigest([]byte(leanBoundDriver)), output, "MathCaseCandidate.olean", []string{"--run"}, 1<<16, nil, false, workspace)
	if LeanContainmentCode(runErr) != LeanAuditInputNotRederived {
		t.Fatalf("an audit step that mounts a compile output must end in %s, got %v", LeanAuditInputNotRederived, runErr)
	}
}

// boundAuditFixture prepares what runLeanBoundAudit needs and returns the candidate bytes.
func boundAuditFixture(t *testing.T) (runtime leanSnapshotRuntime, workspace string, prepared *preparedLeanBoundAudit, candidate []byte) {
	t.Helper()
	runtime = fakeDockerRuntime(t, "1")
	runtime.Docker = testExecutable(t)
	t.Setenv(fakeDockerStepLogEnv, "")
	workspace = t.TempDir()
	target, checker := []byte("trusted target artifact"), []byte("trusted checker artifact")
	prepared = &preparedLeanBoundAudit{evidence: LeanBoundAuditEvidence{
		TargetArtifact: target, TargetSHA256: leanBytesDigest(target),
		CheckerArtifact: checker, CheckerSHA256: leanBytesDigest(checker),
	}}
	return runtime, workspace, prepared, []byte("candidate artifact captured after the compile container was gone")
}

func rewriteBoundArtifact(t *testing.T, workspace string) {
	t.Helper()
	path := filepath.Join(workspace, "bound", "MathCaseCandidate.olean")
	if err := os.Chmod(path, 0o666); err != nil {
		t.Error(err)
		return
	}
	if err := os.WriteFile(path, []byte("rewritten by a process that outlived its step"), 0o666); err != nil {
		t.Error(err)
	}
}

func TestAnUntouchedAuditAcceptsSoTheControlsBelowAreNotJustPlumbing(t *testing.T) {
	newFakeContainment(t)
	runtime, workspace, prepared, candidate := boundAuditFixture(t)
	evidence, verdict, err := runLeanBoundAudit(context.Background(), runtime, workspace, prepared, candidate, []string{"propext"}, 1<<16)
	if err != nil || evidence == nil || verdict.Status != "ACCEPT" {
		t.Fatalf("an untouched audit must accept: evidence=%v verdict=%+v err=%v", evidence != nil, verdict, err)
	}
	if !evidence.AuditExecution.ContainerGoneConfirmed || !evidence.KernelExecution.ContainerGoneConfirmed {
		t.Fatal("the kernel recheck and the audit must each be confirmed gone")
	}
}

// Bites on: the verifyLeanBoundArtifacts call after the audit in runLeanBoundAudit (ARTIFACT_CHANGED_DURING_AUDIT; the bytes change between the pre-audit hash and the post-audit check).
func TestAFileRewrittenDuringTheAuditWindowIsRefusedByName(t *testing.T) {
	fake := newFakeContainment(t)
	runtime, workspace, prepared, candidate := boundAuditFixture(t)
	done := make(chan struct{})
	go func() {
		defer close(done)
		fake.waitFor(t, "audit-started")
		rewriteBoundArtifact(t, workspace)
	}()
	evidence, _, err := runLeanBoundAudit(context.Background(), runtime, workspace, prepared, candidate, []string{"propext"}, 1<<16)
	<-done
	if LeanContainmentCode(err) != LeanArtifactChangedDuringAudit || evidence != nil {
		t.Fatalf("a rewrite during the audit must end in %s with no evidence, got evidence=%v err=%v",
			LeanArtifactChangedDuringAudit, evidence != nil, err)
	}
}

// Bites on: the verifyLeanBoundArtifacts call before the kernel recheck in runLeanBoundAudit (AUDIT_INPUT_NOT_RE_DERIVED).
func TestAFileRewrittenBeforeTheAuditReadsItIsRefusedByName(t *testing.T) {
	fake := newFakeContainment(t)
	fake.set(t, "kernel-window", "1")
	runtime, workspace, prepared, candidate := boundAuditFixture(t)
	done := make(chan struct{})
	go func() {
		defer close(done)
		fake.waitFor(t, "kernel-started")
		rewriteBoundArtifact(t, workspace)
	}()
	evidence, _, err := runLeanBoundAudit(context.Background(), runtime, workspace, prepared, candidate, []string{"propext"}, 1<<16)
	<-done
	if LeanContainmentCode(err) != LeanAuditInputNotRederived || evidence != nil {
		t.Fatalf("an input that is not the re-derived bytes must end in %s with no evidence, got evidence=%v err=%v",
			LeanAuditInputNotRederived, evidence != nil, err)
	}
}

// Bites on: the byte comparison inside verifyLeanBoundArtifacts, with both codes.
func TestACapturedArtifactThatDiffersFromItsDigestIsNotAnAuditInput(t *testing.T) {
	root := t.TempDir()
	good := []byte("candidate")
	evidence := LeanBoundAuditEvidence{
		TargetArtifact: []byte("t"), TargetSHA256: leanBytesDigest([]byte("t")),
		CheckerArtifact: []byte("c"), CheckerSHA256: leanBytesDigest([]byte("c")),
	}
	for name, data := range map[string][]byte{"MathCaseTrusted.olean": []byte("t"), "MathCaseAudit.olean": []byte("c"), "MathCaseCandidate.olean": good} {
		if err := os.WriteFile(filepath.Join(root, name), data, 0o600); err != nil {
			t.Fatal(err)
		}
	}
	if err := verifyLeanBoundArtifacts(root, evidence, good, LeanAuditInputNotRederived); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(root, "MathCaseCandidate.olean"), []byte("forged accept"), 0o600); err != nil {
		t.Fatal(err)
	}
	if code := LeanContainmentCode(verifyLeanBoundArtifacts(root, evidence, good, LeanAuditInputNotRederived)); code != LeanAuditInputNotRederived {
		t.Fatalf("before the audit the refusal must be %s, got %q", LeanAuditInputNotRederived, code)
	}
	if code := LeanContainmentCode(verifyLeanBoundArtifacts(root, evidence, good, LeanArtifactChangedDuringAudit)); code != LeanArtifactChangedDuringAudit {
		t.Fatalf("after the audit the refusal must be %s, got %q", LeanArtifactChangedDuringAudit, code)
	}
}

// The remaining controls use a real container engine.

func realContainmentImage(t *testing.T) (docker, image string) {
	t.Helper()
	image = strings.TrimSpace(os.Getenv("MATHCASE_CONTAINMENT_IMAGE"))
	if image == "" {
		t.Skip("set MATHCASE_CONTAINMENT_IMAGE to a local sandbox image ID that has sh and setsid")
	}
	docker, err := exec.LookPath("docker")
	if err != nil {
		t.Skipf("Docker is unavailable: %v", err)
	}
	return docker, image
}

// runRealStep runs script as one isolated step with the same arguments the compile
// step gets (no network, read-only root, dropped capabilities, process limit,
// dedicated output mount), and then applies the check that decides whether the
// step's output may be read.
func runRealStep(t *testing.T, docker, image, script string, artifactRoot string) (LeanSandboxExecution, error) {
	t.Helper()
	id, err := newLeanEvidenceID()
	if err != nil {
		t.Fatal(err)
	}
	name := "mathcase-" + strings.TrimPrefix(id, "lean-")
	manifest := LeanSnapshotManifest{ImageDigest: image, ModuleSearchPath: []string{"/opt/lean/lib/lean"}}
	args, err := buildLeanSnapshotDockerArgs(image, name, manifest, "", "", artifactRoot, "MathCaseCandidate.olean", nil)
	if err != nil {
		t.Fatal(err)
	}
	rewritten := make([]string, 0, len(args)+4)
	for _, arg := range args {
		if arg == "--entrypoint=lean" {
			rewritten = append(rewritten, "--entrypoint=sh")
			continue
		}
		rewritten = append(rewritten, arg)
	}
	rewritten = append(rewritten, "-c", script)
	execution := LeanSandboxExecution{DockerExecutable: docker, ContainerName: name}
	runErr := exec.Command(docker, rewritten...).Run()
	return execution, settleLeanContainer(docker, &execution, runErr)
}

func readIfPresent(t *testing.T, path string) (string, bool) {
	t.Helper()
	data, err := os.ReadFile(path)
	if errors.Is(err, os.ErrNotExist) {
		return "", false
	}
	if err != nil {
		t.Fatal(err)
	}
	return string(data), true
}

func TestRealContainerDetachedChildCannotWriteAnAcceptMarkerAfterTheStepEnds(t *testing.T) {
	docker, image := realContainmentImage(t)
	output, err := prepareLeanArtifactOutput(t.TempDir())
	if err != nil {
		t.Fatal(err)
	}
	// The main process returns at once; its child would write the marker two seconds later.
	script := `printf compiled > /mathcase/output/MathCaseCandidate.olean; ` +
		`( sleep 2; printf ACCEPT > /mathcase/output/accept.marker ) & exit 0`
	execution, err := runRealStep(t, docker, image, script, output)
	if err != nil || !execution.ContainerGoneConfirmed {
		t.Fatalf("the step must end with its container confirmed gone: err=%v execution=%+v", err, execution)
	}
	time.Sleep(5 * time.Second)
	if marker, found := readIfPresent(t, filepath.Join(output, "accept.marker")); found {
		t.Fatalf("a detached child wrote %q after its step ended", marker)
	}
}

func TestRealContainerChildThatLeftItsSessionCannotWriteAnAcceptMarkerAfterTheStepEnds(t *testing.T) {
	docker, image := realContainmentImage(t)
	output, err := prepareLeanArtifactOutput(t.TempDir())
	if err != nil {
		t.Fatal(err)
	}
	// setsid puts the child in a new session and process group, away from the step's own.
	script := `printf compiled > /mathcase/output/MathCaseCandidate.olean; ` +
		`setsid sh -c 'sleep 2; printf ACCEPT > /mathcase/output/accept.marker' >/dev/null 2>&1 & exit 0`
	execution, err := runRealStep(t, docker, image, script, output)
	if err != nil || !execution.ContainerGoneConfirmed {
		t.Fatalf("the step must end with its container confirmed gone: err=%v execution=%+v", err, execution)
	}
	time.Sleep(5 * time.Second)
	if marker, found := readIfPresent(t, filepath.Join(output, "accept.marker")); found {
		t.Fatalf("a child that left the step's session wrote %q after the step ended", marker)
	}
}

func TestRealContainerChildCannotRewriteTheOutputWhileTheAuditRuns(t *testing.T) {
	docker, image := realContainmentImage(t)
	workspace := t.TempDir()
	output, err := prepareLeanArtifactOutput(workspace)
	if err != nil {
		t.Fatal(err)
	}
	script := `printf compiled > /mathcase/output/MathCaseCandidate.olean; ` +
		`setsid sh -c 'while :; do printf rewritten >> /mathcase/output/MathCaseCandidate.olean; sleep 0.1; done' >/dev/null 2>&1 & exit 0`
	execution, err := runRealStep(t, docker, image, script, output)
	if err != nil || !execution.ContainerGoneConfirmed {
		t.Fatalf("the step must end with its container confirmed gone: err=%v execution=%+v", err, execution)
	}
	captured, status, err := captureLeanCompiledArtifact(output, "MathCaseCandidate.olean")
	if err != nil || status != "CAPTURED" {
		t.Fatalf("capture: %s %v", status, err)
	}
	// The audit window: the bytes the audit reads must stay the bytes that were captured.
	time.Sleep(3 * time.Second)
	again, status, err := captureLeanCompiledArtifact(output, "MathCaseCandidate.olean")
	if err != nil || status != "CAPTURED" || leanBytesDigest(again) != leanBytesDigest(captured) {
		t.Fatalf("the output changed after its step ended: %q became %q (%s, %v)", captured, again, status, err)
	}
}

func TestRealContainerThatOutlivesItsStepIsRemovedAndProvedGone(t *testing.T) {
	docker, image := realContainmentImage(t)
	id, err := newLeanEvidenceID()
	if err != nil {
		t.Fatal(err)
	}
	name := "mathcase-" + strings.TrimPrefix(id, "lean-")
	if out, err := exec.Command(docker, "run", "--detach", "--name", name, "--network=none", "--pull=never",
		"--entrypoint=sh", image, "-c", "sleep 300").CombinedOutput(); err != nil {
		t.Fatalf("start the stand-in for a step that did not end: %v: %s", err, out)
	}
	t.Cleanup(func() { _ = exec.Command(docker, "rm", "--force", name).Run() })
	removed, err := confirmLeanContainerGone(docker, name)
	if err != nil || !removed {
		t.Fatalf("a container that outlived its step must be removed and then confirmed gone: removed=%v err=%v", removed, err)
	}
	present, err := leanContainerPresent(context.Background(), docker, name)
	if err != nil || present {
		t.Fatalf("the container is still there after the check: present=%v err=%v", present, err)
	}
}

// A statement made only of a comment, or carrying one, is not a target: the bound
// target is built from the statement, and a comment would leave it empty or different
// from what the person read.
func TestACommentOnlyStatementIsNotATarget(t *testing.T) {
	for _, statement := range []string{
		"-- n + 0 = n",
		"/- n + 0 = n -/",
		"/-- n + 0 = n -/",
		"True -- n + 0 = n",
		"theorem t (n : Nat) : /- hidden -/ n + 0 = n",
		"theorem t (n : Nat) : n + 0 = n -- trailing",
	} {
		if err := ValidateLeanStatement(statement); err == nil {
			t.Errorf("a statement with a comment was accepted: %q", statement)
		}
	}
	if err := ValidateLeanStatement("theorem t (n : Nat) : n + 0 = n"); err != nil {
		t.Fatalf("the control statement must be accepted: %v", err)
	}
}

func writeExtraBoundFile(t *testing.T, workspace, name string) {
	t.Helper()
	if err := os.WriteFile(filepath.Join(workspace, "bound", name), []byte("a module that would shadow one the audit imports"), 0o666); err != nil {
		t.Error(err)
	}
}

// An audit directory with one extra file in it is not what the verifier wrote.
// Bites on: the directory listing at the top of verifyLeanBoundArtifacts, before the audit
// (AUDIT_INPUT_NOT_RE_DERIVED) and after it (ARTIFACT_CHANGED_DURING_AUDIT).
func TestAnExtraFileInTheAuditDirectoryBeforeTheAuditIsRefusedByName(t *testing.T) {
	fake := newFakeContainment(t)
	fake.set(t, "kernel-window", "1")
	runtime, workspace, prepared, candidate := boundAuditFixture(t)
	done := make(chan struct{})
	go func() {
		defer close(done)
		fake.waitFor(t, "kernel-started")
		writeExtraBoundFile(t, workspace, "Init.olean")
	}()
	evidence, _, err := runLeanBoundAudit(context.Background(), runtime, workspace, prepared, candidate, []string{"propext"}, 1<<16)
	<-done
	if LeanContainmentCode(err) != LeanAuditInputNotRederived || evidence != nil {
		t.Fatalf("an extra file before the audit must end in %s, got evidence=%v err=%v", LeanAuditInputNotRederived, evidence != nil, err)
	}
}

func TestAnExtraFileAppearingDuringTheAuditWindowIsRefusedByName(t *testing.T) {
	fake := newFakeContainment(t)
	runtime, workspace, prepared, candidate := boundAuditFixture(t)
	done := make(chan struct{})
	go func() {
		defer close(done)
		fake.waitFor(t, "audit-started")
		writeExtraBoundFile(t, workspace, "Init.olean")
	}()
	evidence, _, err := runLeanBoundAudit(context.Background(), runtime, workspace, prepared, candidate, []string{"propext"}, 1<<16)
	<-done
	if LeanContainmentCode(err) != LeanArtifactChangedDuringAudit || evidence != nil {
		t.Fatalf("an extra file during the audit must end in %s, got evidence=%v err=%v", LeanArtifactChangedDuringAudit, evidence != nil, err)
	}
}

// Bites on: the same post-audit call; a bound artifact that disappears is a change too.
func TestAnArtifactRemovedDuringTheAuditWindowIsRefusedByName(t *testing.T) {
	fake := newFakeContainment(t)
	runtime, workspace, prepared, candidate := boundAuditFixture(t)
	done := make(chan struct{})
	go func() {
		defer close(done)
		fake.waitFor(t, "audit-started")
		if err := os.Remove(filepath.Join(workspace, "bound", "MathCaseAudit.olean")); err != nil {
			t.Error(err)
		}
	}()
	evidence, _, err := runLeanBoundAudit(context.Background(), runtime, workspace, prepared, candidate, []string{"propext"}, 1<<16)
	<-done
	if LeanContainmentCode(err) != LeanArtifactChangedDuringAudit || evidence != nil {
		t.Fatalf("a removed artifact must end in %s, got evidence=%v err=%v", LeanArtifactChangedDuringAudit, evidence != nil, err)
	}
}

// The directory handed to the audit, checked directly: one extra file, a subdirectory, a missing file.
func TestTheAuditDirectoryMustHoldExactlyTheThreeArtifacts(t *testing.T) {
	good := []byte("candidate")
	evidence := LeanBoundAuditEvidence{
		TargetArtifact: []byte("t"), TargetSHA256: leanBytesDigest([]byte("t")),
		CheckerArtifact: []byte("c"), CheckerSHA256: leanBytesDigest([]byte("c")),
	}
	fresh := func() string {
		root := t.TempDir()
		for name, data := range map[string][]byte{"MathCaseTrusted.olean": []byte("t"), "MathCaseAudit.olean": []byte("c"), "MathCaseCandidate.olean": good} {
			if err := os.WriteFile(filepath.Join(root, name), data, 0o600); err != nil {
				t.Fatal(err)
			}
		}
		return root
	}
	if err := verifyLeanBoundArtifacts(fresh(), evidence, good, LeanAuditInputNotRederived); err != nil {
		t.Fatal(err)
	}
	extra := fresh()
	_ = os.WriteFile(filepath.Join(extra, "Init.olean"), []byte("x"), 0o600)
	subdir := fresh()
	_ = os.Mkdir(filepath.Join(subdir, "sub"), 0o700)
	missing := fresh()
	_ = os.Remove(filepath.Join(missing, "MathCaseAudit.olean"))
	for name, dir := range map[string]string{"extra file": extra, "subdirectory": subdir, "missing file": missing} {
		if code := LeanContainmentCode(verifyLeanBoundArtifacts(dir, evidence, good, LeanAuditInputNotRederived)); code != LeanAuditInputNotRederived {
			t.Errorf("%s: want %s, got %q", name, LeanAuditInputNotRederived, code)
		}
	}
}
