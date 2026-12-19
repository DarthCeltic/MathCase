package solver

import (
	"errors"
	"fmt"
	"math"
	"os"
	"regexp"
	"strconv"
	"strings"
)

const (
	leanContainerCPUsEnv       = "MATHCASE_LEAN_CONTAINER_CPUS"
	leanContainerMemoryEnv     = "MATHCASE_LEAN_CONTAINER_MEMORY"
	pantographContainerCPUsEnv = "MATHCASE_PANTOGRAPH_CONTAINER_CPUS"
	pantographContainerMemEnv  = "MATHCASE_PANTOGRAPH_CONTAINER_MEMORY"
)

var dockerCPULimitPattern = regexp.MustCompile(`^(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)$`)

func configuredLeanSandboxResourceProfile() (leanSandboxResourceProfile, error) {
	return configuredSandboxResourceProfile(
		leanContainerCPUsEnv,
		leanContainerMemoryEnv,
		leanSandboxResourceProfile{cpus: leanContainerCPUs, memory: leanContainerMemory},
	)
}

func configuredPantographResourceProfile() (leanSandboxResourceProfile, error) {
	return configuredSandboxResourceProfile(
		pantographContainerCPUsEnv,
		pantographContainerMemEnv,
		leanSandboxResourceProfile{cpus: "2", memory: "4g"},
	)
}

func configuredSandboxResourceProfile(cpuEnv, memoryEnv string, defaults leanSandboxResourceProfile) (leanSandboxResourceProfile, error) {
	profile := defaults
	if value := strings.TrimSpace(os.Getenv(cpuEnv)); value != "" {
		profile.cpus = value
	}
	if value := strings.TrimSpace(os.Getenv(memoryEnv)); value != "" {
		profile.memory = strings.ToLower(value)
	}
	if err := validateSandboxResourceProfile(profile); err != nil {
		return leanSandboxResourceProfile{}, fmt.Errorf("invalid %s/%s resource profile: %w", cpuEnv, memoryEnv, err)
	}
	return profile, nil
}

func validateSandboxResourceProfile(profile leanSandboxResourceProfile) error {
	if !dockerCPULimitPattern.MatchString(profile.cpus) {
		return errors.New("CPU limit must be a finite Docker --cpus value from 0.01 through 8")
	}
	cpus, err := strconv.ParseFloat(profile.cpus, 64)
	if err != nil || math.IsNaN(cpus) || math.IsInf(cpus, 0) || cpus < 0.01 || cpus > 8 {
		return errors.New("CPU limit must be a finite Docker --cpus value from 0.01 through 8")
	}
	memoryBytes, err := dockerMemoryLimitBytes(profile.memory)
	if err != nil || memoryBytes < 1<<30 || memoryBytes > 8<<30 {
		return errors.New("memory limit must be a Docker byte-size from 1g through 8g")
	}
	return nil
}

func dockerMemoryLimitBytes(value string) (uint64, error) {
	value = strings.ToLower(strings.TrimSpace(value))
	if value == "" {
		return 0, errors.New("memory limit is empty")
	}
	digitEnd := 0
	for digitEnd < len(value) && value[digitEnd] >= '0' && value[digitEnd] <= '9' {
		digitEnd++
	}
	if digitEnd == 0 {
		return 0, errors.New("memory limit must begin with a positive integer")
	}
	quantity, err := strconv.ParseUint(value[:digitEnd], 10, 64)
	if err != nil || quantity == 0 {
		return 0, errors.New("memory limit quantity is invalid")
	}
	factor := uint64(1)
	switch value[digitEnd:] {
	case "", "b":
	case "k", "kb":
		factor = 1 << 10
	case "m", "mb":
		factor = 1 << 20
	case "g", "gb":
		factor = 1 << 30
	case "t", "tb":
		factor = 1 << 40
	default:
		return 0, errors.New("memory limit unit must be b, k, kb, m, mb, g, gb, t, or tb")
	}
	if quantity > ^uint64(0)/factor {
		return 0, errors.New("memory limit overflows")
	}
	return quantity * factor, nil
}
