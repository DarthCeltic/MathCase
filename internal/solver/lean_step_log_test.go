package solver

import (
	"bufio"
	"context"
	"encoding/json"
	"errors"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

const fakeDockerStepLogEnv = "MATHCASE_TEST_FAKE_DOCKER_STEP_LOG"
const fakeDockerRunMillisecondsEnv = "MATHCASE_TEST_FAKE_DOCKER_RUN_MILLISECONDS"
const fakeDockerRemoveMarkerEnv = "MATHCASE_TEST_FAKE_DOCKER_REMOVE_MARKER"

// init lets this test binary stand in for the Docker executable: "run" lasts the
// configured time, "inspect" reports a running container, anything else is quiet.
func init() {
	if os.Getenv(fakeDockerStepLogEnv) == "" || len(os.Args) < 2 {
		return
	}
	switch os.Args[1] {
	case "run":
		milliseconds := 0
		for _, digit := range os.Getenv(fakeDockerRunMillisecondsEnv) {
			milliseconds = milliseconds*10 + int(digit-'0')
		}
		time.Sleep(time.Duration(milliseconds) * time.Millisecond)
	case "inspect":
		os.Stdout.WriteString("running|false|0\n")
	case "rm":
		if marker := os.Getenv(fakeDockerRemoveMarkerEnv); marker != "" {
			_ = os.WriteFile(marker, []byte(strings.Join(os.Args[2:], " ")), 0o600)
		}
	case "stats":
		os.Exit(1)
	}
	os.Exit(0)
}

func readLeanStepEvents(t *testing.T, path string) []leanStepEvent {
	t.Helper()
	file, err := os.Open(path)
	if err != nil {
		t.Fatalf("open step log: %v", err)
	}
	defer file.Close()
	var events []leanStepEvent
	scanner := bufio.NewScanner(file)
	for scanner.Scan() {
		var event leanStepEvent
		if err := json.Unmarshal(scanner.Bytes(), &event); err != nil {
			t.Fatalf("step log line is not valid JSON: %v: %s", err, scanner.Text())
		}
		events = append(events, event)
	}
	return events
}

func fakeDockerRuntime(t *testing.T, runMilliseconds string) leanSnapshotRuntime {
	t.Helper()
	base := newTestLeanSnapshot(t)
	self, err := os.Executable()
	if err != nil {
		t.Fatal(err)
	}
	t.Setenv(fakeDockerStepLogEnv, "1")
	t.Setenv(fakeDockerRunMillisecondsEnv, runMilliseconds)
	return leanSnapshotRuntime{Docker: self, Image: base.Manifest.ImageDigest, Manifest: base.Manifest, ManifestPath: base.ManifestPath}
}

func TestLeanStepLabelNamesEachContainerStep(t *testing.T) {
	for _, c := range []struct {
		candidate string
		args      []string
		want      string
	}{
		{"", []string{"--version"}, "version-check"},
		{"MathCaseTrusted.lean", []string{"--root=/mathcase/input"}, "audit-build-trusted"},
		{"MathCaseAudit.lean", []string{"--root=/mathcase/input"}, "audit-build-checker"},
		{"MathCaseDriver.lean", []string{"MathCaseCandidate"}, "audit-kernel-recheck"},
		{"MathCaseDriver.lean", []string{"MathCaseDriver.lean"}, "audit-run"},
		{"candidate-abc.lean", []string{"--root=/mathcase/input"}, "candidate-compile"},
	} {
		if got := leanStepLabel(c.candidate, c.args); got != c.want {
			t.Errorf("leanStepLabel(%q, %v) = %q, want %q", c.candidate, c.args, got, c.want)
		}
	}
}

func TestLeanStepLogRecordsStartLaunchDockerPhaseAndFinish(t *testing.T) {
	runtime := fakeDockerRuntime(t, "1500")
	logPath := filepath.Join(t.TempDir(), "steps.jsonl")
	log, err := openLeanStepLog(logPath)
	if err != nil {
		t.Fatal(err)
	}
	ctx, cancel := context.WithTimeout(withLeanStepLog(context.Background(), log), time.Minute)
	defer cancel()

	_, _, runErr, execution := runLeanSnapshotCommand(ctx, runtime, "", "", "", "", "", []string{"--version"}, 1<<16)
	if err := log.Close(); err != nil {
		t.Fatal(err)
	}
	if runErr != nil || execution.TimedOut {
		t.Fatalf("fake step failed: err=%v timed_out=%v", runErr, execution.TimedOut)
	}
	events := readLeanStepEvents(t, logPath)
	var kinds []string
	for _, event := range events {
		if event.Step != "version-check" {
			t.Errorf("event %+v has step %q, want version-check", event, event.Step)
		}
		kinds = append(kinds, event.Event)
	}
	if len(kinds) < 4 || kinds[0] != "start" || kinds[1] != "launch" || kinds[len(kinds)-1] != "finish" {
		t.Fatalf("event order = %v, want start, launch, at least one docker_phase, finish", kinds)
	}
	phase := ""
	for _, event := range events {
		if event.Event == "docker_phase" {
			phase = event.DockerPhase
			if event.ContainerName == "" || !strings.HasPrefix(event.ContainerName, "mathcase-") {
				t.Errorf("docker_phase event has no container name: %+v", event)
			}
		}
	}
	if phase != "running" {
		t.Errorf("last observed docker phase = %q, want running", phase)
	}
	start, finish := events[0], events[len(events)-1]
	if start.BudgetRemainingMilliseconds == nil || *start.BudgetRemainingMilliseconds <= 0 || *start.BudgetRemainingMilliseconds > 60_000 {
		t.Errorf("start budget remaining = %v, want within the one-minute context", start.BudgetRemainingMilliseconds)
	}
	if finish.ElapsedMilliseconds < 1400 || finish.ElapsedMilliseconds > 20_000 {
		t.Errorf("finish elapsed = %d ms, want about the 1500 ms fake run", finish.ElapsedMilliseconds)
	}
	if finish.ExitCode == nil || *finish.ExitCode != 0 || finish.ContextStatus != leanExecutionContextActive || finish.TimedOut {
		t.Errorf("finish event = %+v, want exit 0, active context, not timed out", finish)
	}
}

func TestLeanStepLogNamesTheStepThatHitTheDeadline(t *testing.T) {
	runtime := fakeDockerRuntime(t, "6000")
	logPath := filepath.Join(t.TempDir(), "steps.jsonl")
	log, err := openLeanStepLog(logPath)
	if err != nil {
		t.Fatal(err)
	}
	ctx, cancel := context.WithTimeout(withLeanStepLog(context.Background(), log), 800*time.Millisecond)
	defer cancel()

	_, _, runErr, execution := runLeanSnapshotCommand(ctx, runtime, "", "", "", "", "", []string{"--version"}, 1<<16)
	if err := log.Close(); err != nil {
		t.Fatal(err)
	}
	if runErr == nil || !execution.TimedOut {
		t.Fatalf("step did not hit its deadline: err=%v timed_out=%v", runErr, execution.TimedOut)
	}
	events := readLeanStepEvents(t, logPath)
	finish := events[len(events)-1]
	if finish.Event != "finish" || !finish.TimedOut || finish.ContextStatus != leanExecutionContextDeadlineExceeded || finish.Error == "" {
		t.Fatalf("finish event = %+v, want a timed-out finish with the run error", finish)
	}
	if finish.BudgetRemainingMilliseconds == nil || *finish.BudgetRemainingMilliseconds > 0 {
		t.Errorf("finish budget remaining = %v, want none left", finish.BudgetRemainingMilliseconds)
	}
}

func TestLeanStepLogIsOffUnlessRequested(t *testing.T) {
	runtime := fakeDockerRuntime(t, "10")
	if leanStepLogFrom(context.Background()) != nil {
		t.Fatal("a plain context carries a step log")
	}
	_, _, runErr, execution := runLeanSnapshotCommand(context.Background(), runtime, "", "", "", "", "", []string{"--version"}, 1<<16)
	if runErr != nil || execution.TimedOut {
		t.Fatalf("a step without a log changed behaviour: err=%v timed_out=%v", runErr, execution.TimedOut)
	}
}

func TestLeanRequestLimitsAreTwoMinutesPerStepAndSixMinutesPerRequest(t *testing.T) {
	step, ceiling := LeanVerifier{}.leanRequestLimits()
	if step != 2*time.Minute || ceiling != 6*time.Minute {
		t.Fatalf("default limits = %s per step and %s per request, want 2m and 6m", step, ceiling)
	}
	step, ceiling = LeanVerifier{Timeout: 3 * time.Second, RequestCeiling: 9 * time.Second}.leanRequestLimits()
	if step != 3*time.Second || ceiling != 9*time.Second {
		t.Fatalf("configured limits = %s and %s, want 3s and 9s", step, ceiling)
	}
	ctx, cancel := newLeanRequestContext(context.Background(), 2*time.Minute, 6*time.Minute)
	defer cancel()
	deadline, ok := ctx.Deadline()
	if !ok || time.Until(deadline) < 5*time.Minute+50*time.Second || time.Until(deadline) > 6*time.Minute {
		t.Fatalf("request context deadline = %v (ok=%v), want about six minutes from now", deadline, ok)
	}
	if got, _ := ctx.Value(leanStepTimeoutKey{}).(time.Duration); got != 2*time.Minute {
		t.Fatalf("request context step timeout = %s, want 2m", got)
	}
}

func TestLeanStepThatOverrunsIsRefusedByNameAndItsContainerRemoved(t *testing.T) {
	runtime := fakeDockerRuntime(t, "6000")
	marker := filepath.Join(t.TempDir(), "removed.txt")
	t.Setenv(fakeDockerRemoveMarkerEnv, marker)
	ctx, cancel := newLeanRequestContext(context.Background(), 700*time.Millisecond, time.Minute)
	defer cancel()

	_, _, runErr, execution := runLeanSnapshotCommand(ctx, runtime, "", "", "", "", "", []string{"--version"}, 1<<16)
	var stepErr *LeanStepDeadlineError
	if !errors.As(runErr, &stepErr) {
		t.Fatalf("overrunning step error = %v, want a LeanStepDeadlineError", runErr)
	}
	if stepErr.Step != "version-check" || stepErr.Ceiling || stepErr.Limit != 700*time.Millisecond {
		t.Errorf("step error = %+v, want step version-check, per-step limit 700ms, not the ceiling", stepErr)
	}
	for _, want := range []string{"version-check", "DEADLINE_EXCEEDED", "per-step limit"} {
		if !strings.Contains(runErr.Error(), want) {
			t.Errorf("refusal %q does not name %q", runErr.Error(), want)
		}
	}
	if !execution.TimedOut || !execution.CleanupSucceeded {
		t.Errorf("execution = timed_out %v, cleanup_succeeded %v, want a timed-out step whose container was removed", execution.TimedOut, execution.CleanupSucceeded)
	}
	removed, err := os.ReadFile(marker)
	if err != nil || !strings.Contains(string(removed), "--force") || !strings.Contains(string(removed), execution.ContainerName) {
		t.Errorf("docker rm marker = %q, %v, want a forced removal of container %q", removed, err, execution.ContainerName)
	}
}

func TestLeanColdRunInsideTheLimitsPassesWhereOneSharedBudgetFails(t *testing.T) {
	runtime := fakeDockerRuntime(t, "1200")
	// Three steps of 1.2 s each: 3.6 s in all, over a 2 s limit, but each inside its own.
	ctx, cancel := newLeanRequestContext(context.Background(), 2*time.Second, 20*time.Second)
	defer cancel()
	for step := 1; step <= 3; step++ {
		_, _, runErr, execution := runLeanSnapshotCommand(ctx, runtime, "", "", "", "", "", []string{"--version"}, 1<<16)
		if runErr != nil || execution.TimedOut {
			t.Fatalf("step %d failed inside its own limit: err=%v timed_out=%v", step, runErr, execution.TimedOut)
		}
	}
	shared, cancelShared := context.WithTimeout(context.Background(), 2*time.Second)
	defer cancelShared()
	var failed bool
	for step := 1; step <= 3; step++ {
		if _, _, runErr, _ := runLeanSnapshotCommand(shared, runtime, "", "", "", "", "", []string{"--version"}, 1<<16); runErr != nil {
			failed = true
		}
	}
	if !failed {
		t.Fatal("the same three steps under one shared 2 s budget did not fail; the comparison proves nothing")
	}
}

func TestLeanRequestCeilingRefusesWhatWouldGoOverIt(t *testing.T) {
	runtime := fakeDockerRuntime(t, "1000")
	ctx, cancel := newLeanRequestContext(context.Background(), 2*time.Second, 2500*time.Millisecond)
	defer cancel()
	var refusal error
	completed := 0
	for step := 1; step <= 5 && refusal == nil; step++ {
		_, _, runErr, _ := runLeanSnapshotCommand(ctx, runtime, "", "", "", "", "", []string{"--version"}, 1<<16)
		if runErr != nil {
			refusal = runErr
		} else {
			completed++
		}
	}
	var stepErr *LeanStepDeadlineError
	if !errors.As(refusal, &stepErr) || !stepErr.Ceiling {
		t.Fatalf("refusal = %v, want a LeanStepDeadlineError that names the request ceiling", refusal)
	}
	if completed < 1 || completed > 2 {
		t.Errorf("%d one-second steps completed under a 2.5 s ceiling, want 1 or 2", completed)
	}
	for _, want := range []string{"DEADLINE_EXCEEDED", "request ceiling", "version-check"} {
		if !strings.Contains(refusal.Error(), want) {
			t.Errorf("refusal %q does not name %q", refusal.Error(), want)
		}
	}
}

func TestExecutionIsolationTextNamesTheQualifiedSnapshotAndDisabledNetwork(t *testing.T) {
	text := leanExecutionIsolationWithProfile("sha256:"+strings.Repeat("a", 64), leanSandboxResourceProfile{})
	for _, want := range []string{"Docker: qualified content-addressed Lean snapshot", "network disabled", "read-only image root"} {
		if !strings.Contains(text, want) {
			t.Errorf("isolation text %q lacks %q", text, want)
		}
	}
	if strings.Contains(text, "Docker: network disabled") {
		t.Errorf("isolation text %q still has the old wording that the environment-gated test used to expect", text)
	}
}

func TestSnapshotInvocationRefusesAnAlteredArgvAsTheR0bReceiptCheckAssumes(t *testing.T) {
	base := newTestLeanSnapshot(t)
	candidatePath, err := writeLeanCandidateInput(t.TempDir(), "MathCaseCandidate.lean", []byte("import Init\nexample : True := by trivial\n"))
	if err != nil {
		t.Fatal(err)
	}
	artifactRoot, err := prepareLeanArtifactOutput(t.TempDir())
	if err != nil {
		t.Fatal(err)
	}
	args, err := buildLeanSnapshotDockerArgs(base.Manifest.ImageDigest, "mathcase-argv-check", base.Manifest,
		candidatePath, "MathCaseCandidate.lean", artifactRoot, "MathCaseCandidate.olean",
		[]string{"--root=/mathcase/input", "-o", "/mathcase/output/MathCaseCandidate.olean", "/mathcase/input/MathCaseCandidate.lean"})
	if err != nil {
		t.Fatal(err)
	}
	argv := append([]string{"docker"}, args...)
	check := func(argv []string) error {
		execution := LeanSandboxExecution{DockerExecutable: "docker", ContainerName: "mathcase-argv-check", ExecutionMode: LeanExecutionModeDirect, CommandArgv: argv}
		return validateLeanSnapshotInvocation(execution, base.Manifest.ImageDigest, strings.Join(base.Manifest.ModuleSearchPath, ":"),
			"MathCaseCandidate.lean", "MathCaseCandidate.olean", true)
	}
	if err := check(argv); err != nil {
		t.Fatalf("the unaltered snapshot argv was refused: %v", err)
	}
	for _, mutation := range []struct{ name, from, to string }{
		{"network enabled", "--network=none", "--network=bridge"},
		{"writable root", "--read-only", "--read-only=false"},
		{"other entrypoint", "--entrypoint=lean", "--entrypoint=sh"},
	} {
		altered := append([]string(nil), argv...)
		changed := false
		for index, value := range altered {
			if value == mutation.from {
				altered[index], changed = mutation.to, true
			}
		}
		if !changed {
			t.Fatalf("mutation %q: %q is not in the argv %v", mutation.name, mutation.from, argv)
		}
		if err := check(altered); err == nil {
			t.Errorf("mutation %q: an altered argv was still accepted as the snapshot invocation", mutation.name)
		}
	}
}
