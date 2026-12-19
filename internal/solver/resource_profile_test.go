package solver

import (
	"strings"
	"testing"
)

func TestConfiguredSandboxResourceProfilesAreIndependent(t *testing.T) {
	t.Setenv(leanContainerCPUsEnv, "6.5")
	t.Setenv(leanContainerMemoryEnv, "8G")
	t.Setenv(pantographContainerCPUsEnv, "3")
	t.Setenv(pantographContainerMemEnv, "6g")

	lean, err := configuredLeanSandboxResourceProfile()
	if err != nil {
		t.Fatalf("configuredLeanSandboxResourceProfile() error = %v", err)
	}
	if lean != (leanSandboxResourceProfile{cpus: "6.5", memory: "8g"}) {
		t.Fatalf("configured Lean profile = %#v, want 6.5 CPU / 8g", lean)
	}
	pantograph, err := configuredPantographResourceProfile()
	if err != nil {
		t.Fatalf("configuredPantographResourceProfile() error = %v", err)
	}
	if pantograph != (leanSandboxResourceProfile{cpus: "3", memory: "6g"}) {
		t.Fatalf("configured Pantograph profile = %#v, want 3 CPU / 6g", pantograph)
	}
}

func TestConfiguredSandboxResourceProfileRejectsInvalidLimits(t *testing.T) {
	tests := []struct {
		name   string
		cpus   string
		memory string
	}{
		{name: "zero CPUs", cpus: "0", memory: "8g"},
		{name: "too many CPUs", cpus: "9", memory: "8g"},
		{name: "memory exceeds host-safe ceiling", cpus: "4", memory: "9g"},
		{name: "non-finite CPUs", cpus: "NaN", memory: "8g"},
		{name: "below memory floor", cpus: "4", memory: "512m"},
		{name: "invalid memory unit", cpus: "4", memory: "8gbb"},
	}
	for _, test := range tests {
		t.Run(test.name, func(t *testing.T) {
			t.Setenv(leanContainerCPUsEnv, test.cpus)
			t.Setenv(leanContainerMemoryEnv, test.memory)
			if _, err := configuredLeanSandboxResourceProfile(); err == nil {
				t.Fatalf("configuredLeanSandboxResourceProfile(%q, %q) unexpectedly succeeded", test.cpus, test.memory)
			}
		})
	}
}

func TestLeanExecutionIsolationReportsActualArgvResourceProfile(t *testing.T) {
	image := "sha256:" + strings.Repeat("a", 64)
	got := leanExecutionIsolationForArgs(image, []string{"docker", "run", "--cpus=6.5", "--memory=8g"})
	if !strings.Contains(got, "resource limits --cpus=6.5 --memory=8g") {
		t.Fatalf("leanExecutionIsolationForArgs() = %q, want exact argv resource limits", got)
	}
}

func TestLeanExecutionIsolationDoesNotInventMissingArgvResourceProfile(t *testing.T) {
	t.Setenv(leanContainerCPUsEnv, "8")
	t.Setenv(leanContainerMemoryEnv, "8g")
	image := "sha256:" + strings.Repeat("a", 64)
	got := leanExecutionIsolationForArgs(image, []string{"docker", "run"})
	if !strings.Contains(got, "resource limits unavailable from captured Docker argv") || strings.Contains(got, "--cpus=8") {
		t.Fatalf("leanExecutionIsolationForArgs() = %q, want explicit unavailable profile without configured fallback", got)
	}
}

func TestLeanSandboxResourceProfileFromArgsAcceptsCustomBoundedProfile(t *testing.T) {
	got, err := leanSandboxResourceProfileFromArgs([]string{"docker", "run", "--cpus=6.5", "--memory=8g"})
	if err != nil {
		t.Fatalf("leanSandboxResourceProfileFromArgs(custom profile) error = %v", err)
	}
	if got != (leanSandboxResourceProfile{cpus: "6.5", memory: "8g"}) {
		t.Fatalf("leanSandboxResourceProfileFromArgs(custom profile) = %#v, want 6.5 CPU / 8g", got)
	}
}
