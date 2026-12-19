package solver

import (
	"context"
	"errors"
	"fmt"
	"os/exec"
	"regexp"
	"strings"
	"time"
)

// Named refusals for the isolated Lean verification path. A verdict may depend
// only on what the isolated audit reads after every compile-step container is
// gone, so each of these ends the request instead of weakening it.
const (
	// LeanCompileProcessesRemain: a compile-step container could not be shown to be
	// gone, so processes it started may still be running.
	LeanCompileProcessesRemain = "COMPILE_PROCESSES_REMAIN"
	// LeanAuditInputNotRederived: a file mounted into the audit is not the bytes the
	// verifier re-derived itself (the trusted build or the captured candidate artifact).
	LeanAuditInputNotRederived = "AUDIT_INPUT_NOT_RE_DERIVED"
	// LeanArtifactChangedDuringAudit: a bound artifact differs after the audit from
	// what it was before it.
	LeanArtifactChangedDuringAudit = "ARTIFACT_CHANGED_DURING_AUDIT"
)

// LeanContainmentError is a named refusal. It carries the code first so a caller
// can match it with errors.As or by reading the message.
type LeanContainmentError struct {
	Code   string
	Detail string
}

func (e *LeanContainmentError) Error() string {
	return "lean verifier: " + e.Code + ": " + e.Detail
}

func newLeanContainmentError(code, format string, args ...any) error {
	return &LeanContainmentError{Code: code, Detail: fmt.Sprintf(format, args...)}
}

// LeanContainmentCode returns the named refusal inside err, or "" if there is none.
func LeanContainmentCode(err error) string {
	var named *LeanContainmentError
	if errors.As(err, &named) {
		return named.Code
	}
	return ""
}

var leanContainerNamePattern = regexp.MustCompile(`^mathcase-[0-9a-f]{8,64}$`)

// leanContainerGoneGrace bounds the whole presence check, including removal.
const leanContainerGoneGrace = 20 * time.Second

// leanContainerPresent asks the Docker engine whether a container with exactly
// this name still exists, running or not. A container that exists still has its
// PID namespace, so its processes may be alive.
func leanContainerPresent(ctx context.Context, docker, container string) (bool, error) {
	if !leanContainerNamePattern.MatchString(container) {
		return false, fmt.Errorf("container name %q is not one this verifier creates", container)
	}
	output, err := exec.CommandContext(ctx, docker, "ps", "--all", "--quiet", "--no-trunc",
		"--filter", "name=^/"+container+"$").Output()
	if err != nil {
		return false, err
	}
	return strings.TrimSpace(string(output)) != "", nil
}

// confirmLeanContainerGone is the check that runs after every container step and
// before anything the step produced is read. The container of a step has its own
// PID namespace and cgroup, so once it is removed no process of the step is left.
// If it is still there it is removed by force, and it must then be absent. A check
// that cannot be completed is a refusal, never a pass.
func confirmLeanContainerGone(docker, container string) (removedByCheck bool, err error) {
	ctx, cancel := context.WithTimeout(context.Background(), leanContainerGoneGrace)
	defer cancel()
	present, err := leanContainerPresent(ctx, docker, container)
	if err != nil {
		return false, newLeanContainmentError(LeanCompileProcessesRemain,
			"could not confirm that container %s is gone: %v", container, err)
	}
	if !present {
		return false, nil
	}
	if removeErr := exec.CommandContext(ctx, docker, "rm", "--force", container).Run(); removeErr != nil {
		// The removal may fail because the engine already removed it; the next probe decides.
		_ = removeErr
	}
	present, err = leanContainerPresent(ctx, docker, container)
	if err != nil {
		return true, newLeanContainmentError(LeanCompileProcessesRemain,
			"could not confirm that container %s is gone after removing it: %v", container, err)
	}
	if present {
		return true, newLeanContainmentError(LeanCompileProcessesRemain,
			"container %s still exists after a forced removal, so its processes may remain", container)
	}
	return true, nil
}

// settleLeanContainer runs the check, records it on the execution, and returns the
// error a caller should report. A named refusal replaces an earlier error because it
// says the step cannot be trusted at all.
func settleLeanContainer(docker string, execution *LeanSandboxExecution, runErr error) error {
	removed, err := confirmLeanContainerGone(docker, execution.ContainerName)
	if removed {
		execution.CleanupAttempted = true
	}
	if err != nil {
		if runErr != nil {
			return fmt.Errorf("%w (the step had already failed: %v)", err, runErr)
		}
		return err
	}
	execution.ContainerGoneConfirmed = true
	return runErr
}
