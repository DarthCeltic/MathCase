// Package evidencepkg validates the portable manifest shared by MathCase
// evidence packages. It checks identity and file bindings without assuming
// that every package uses the same mathematical checker.
package evidencepkg

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"strings"
	"time"
)

const (
	ManifestSchema     = "mathcase-package-v1"
	VerificationSchema = "mathcase-package-verification-v1"
	maxManifestBytes   = 4 << 20
	maxBoundFileBytes  = 256 << 20
	maxCommandParts    = 64
)

var (
	packageIDPattern = regexp.MustCompile(`^[a-z0-9][a-z0-9._-]{0,127}$`)
	digestPattern    = regexp.MustCompile(`^[0-9a-f]{64}$`)
	imagePattern     = regexp.MustCompile(`^sha256:[0-9a-f]{64}$`)
)

// Manifest is the portable package contract. Paths are always relative to
// the directory containing mathcase-package.json and use forward slashes.
type Manifest struct {
	Schema        string        `json:"schema"`
	PackageID     string        `json:"package_id"`
	Version       string        `json:"version"`
	Statement     string        `json:"statement"`
	ClaimScope    string        `json:"claim_scope"`
	EvidenceClass string        `json:"evidence_class"`
	Inputs        []FileBinding `json:"inputs"`
	Checker       Checker       `json:"checker"`
	Outputs       []FileBinding `json:"outputs"`
	Supersedes    string        `json:"supersedes,omitempty"`
}

type FileBinding struct {
	Path   string `json:"path"`
	SHA256 string `json:"sha256"`
}

type Checker struct {
	Command           []string `json:"command"`
	WorkingDirectory  string   `json:"working_directory,omitempty"`
	Runtime           string   `json:"runtime,omitempty"`
	Version           string   `json:"version,omitempty"`
	ImageDigest       string   `json:"image_digest,omitempty"`
	ExpectedExitCode  *int     `json:"expected_exit_code,omitempty"`
	ExpectedStdoutSHA string   `json:"expected_stdout_sha256,omitempty"`
	ExpectedStderrSHA string   `json:"expected_stderr_sha256,omitempty"`
}

type Options struct {
	RunChecker bool
	Timeout    time.Duration
}

type Verification struct {
	SchemaVersion    string        `json:"schema_version"`
	Status           string        `json:"status"`
	PackageID        string        `json:"package_id"`
	Version          string        `json:"version"`
	ClaimScope       string        `json:"claim_scope"`
	EvidenceClass    string        `json:"evidence_class"`
	ManifestSHA256   string        `json:"manifest_sha256"`
	ManifestPath     string        `json:"manifest_path"`
	CheckedFileCount int           `json:"checked_file_count"`
	Files            []FileResult  `json:"files"`
	Checker          CheckerResult `json:"checker"`
}

type FileResult struct {
	Path   string `json:"path"`
	SHA256 string `json:"sha256"`
	Bytes  int64  `json:"bytes"`
}

type CheckerResult struct {
	Run            bool   `json:"run"`
	Status         string `json:"status"`
	ExitCode       int    `json:"exit_code,omitempty"`
	StdoutSHA256   string `json:"stdout_sha256,omitempty"`
	StderrSHA256   string `json:"stderr_sha256,omitempty"`
	ExpectedExit   *int   `json:"expected_exit_code,omitempty"`
	ExpectedStdout string `json:"expected_stdout_sha256,omitempty"`
	ExpectedStderr string `json:"expected_stderr_sha256,omitempty"`
}

// Verify loads a package directory or its manifest and validates all bound
// bytes. Checker execution is opt-in because package commands are not a
// sandbox; without RunChecker the result is an integrity verification only.
func Verify(packagePath string, options Options) (Verification, error) {
	manifestPath, root, err := resolveManifest(packagePath)
	if err != nil {
		return Verification{}, err
	}
	manifestBytes, err := readBoundFile(manifestPath, maxManifestBytes)
	if err != nil {
		return Verification{}, fmt.Errorf("read package manifest: %w", err)
	}
	var manifest Manifest
	if err := decodeStrict(manifestBytes, &manifest); err != nil {
		return Verification{}, fmt.Errorf("decode package manifest: %w", err)
	}
	if err := validateManifest(manifest); err != nil {
		return Verification{}, err
	}
	result := Verification{
		SchemaVersion:  VerificationSchema,
		Status:         "PASS_INTEGRITY",
		PackageID:      manifest.PackageID,
		Version:        manifest.Version,
		ClaimScope:     manifest.ClaimScope,
		EvidenceClass:  manifest.EvidenceClass,
		ManifestSHA256: digest(manifestBytes),
		ManifestPath:   "mathcase-package.json",
		Checker: CheckerResult{
			Status:         "NOT_RUN",
			ExpectedExit:   manifest.Checker.ExpectedExitCode,
			ExpectedStdout: manifest.Checker.ExpectedStdoutSHA,
			ExpectedStderr: manifest.Checker.ExpectedStderrSHA,
		},
	}
	bindings := append(append([]FileBinding{}, manifest.Inputs...), manifest.Outputs...)
	for _, binding := range bindings {
		path, err := safePackagePath(root, binding.Path)
		if err != nil {
			return Verification{}, err
		}
		data, err := readBoundFile(path, maxBoundFileBytes)
		if err != nil {
			return Verification{}, fmt.Errorf("read bound file %q: %w", binding.Path, err)
		}
		actual := digest(data)
		if actual != binding.SHA256 {
			return Verification{}, fmt.Errorf("bound file %q SHA-256 mismatch: got %s, want %s", binding.Path, actual, binding.SHA256)
		}
		result.Files = append(result.Files, FileResult{Path: binding.Path, SHA256: actual, Bytes: int64(len(data))})
	}
	result.CheckedFileCount = len(result.Files)
	if options.RunChecker {
		checker, err := runChecker(root, manifest.Checker, options.Timeout)
		if err != nil {
			return Verification{}, err
		}
		result.Checker = checker
		if checker.Status != "PASS" {
			result.Status = "FAIL_CHECKER"
			return result, errors.New("package checker did not match its manifest expectations")
		}
		result.Status = "PASS"
	}
	return result, nil
}

func resolveManifest(packagePath string) (string, string, error) {
	if strings.TrimSpace(packagePath) == "" {
		return "", "", errors.New("package path is required")
	}
	abs, err := filepath.Abs(packagePath)
	if err != nil {
		return "", "", fmt.Errorf("resolve package path: %w", err)
	}
	info, err := os.Lstat(abs)
	if err != nil {
		return "", "", fmt.Errorf("inspect package path: %w", err)
	}
	if info.Mode()&os.ModeSymlink != 0 {
		return "", "", errors.New("package path must not be a symbolic link")
	}
	if info.IsDir() {
		return filepath.Join(abs, "mathcase-package.json"), abs, nil
	}
	if !info.Mode().IsRegular() || filepath.Base(abs) != "mathcase-package.json" {
		return "", "", errors.New("package path must be a directory or mathcase-package.json")
	}
	return abs, filepath.Dir(abs), nil
}

func validateManifest(manifest Manifest) error {
	if manifest.Schema != ManifestSchema {
		return fmt.Errorf("unsupported package schema %q", manifest.Schema)
	}
	if !packageIDPattern.MatchString(manifest.PackageID) {
		return fmt.Errorf("package_id must be 1..128 lowercase identifier characters")
	}
	if strings.TrimSpace(manifest.Version) == "" || strings.TrimSpace(manifest.Statement) == "" {
		return errors.New("package version and statement are required")
	}
	switch manifest.ClaimScope {
	case "bounded_computation", "independently_recomputed", "lean_kernel_checked":
	default:
		return fmt.Errorf("unsupported claim_scope %q", manifest.ClaimScope)
	}
	if strings.TrimSpace(manifest.EvidenceClass) == "" {
		return errors.New("evidence_class is required")
	}
	if len(manifest.Inputs) == 0 || len(manifest.Outputs) == 0 {
		return errors.New("package manifest requires at least one input and output")
	}
	seen := map[string]bool{}
	for _, binding := range append(append([]FileBinding{}, manifest.Inputs...), manifest.Outputs...) {
		if err := validateBinding(binding); err != nil {
			return err
		}
		if seen[binding.Path] {
			return fmt.Errorf("package manifest repeats file path %q", binding.Path)
		}
		seen[binding.Path] = true
	}
	if len(manifest.Checker.Command) == 0 || len(manifest.Checker.Command) > maxCommandParts {
		return errors.New("checker.command must contain 1..64 arguments")
	}
	for _, part := range manifest.Checker.Command {
		if strings.TrimSpace(part) == "" || len(part) > 2048 || strings.ContainsAny(part, "\x00\r\n") {
			return errors.New("checker.command contains an invalid argument")
		}
	}
	if manifest.Checker.WorkingDirectory != "" {
		workingDirectory := manifest.Checker.WorkingDirectory
		if workingDirectory != "." {
			if _, err := safeRelative(workingDirectory); err != nil {
				return fmt.Errorf("checker.working_directory: %w", err)
			}
		}
	}
	if manifest.Checker.Runtime == "" && manifest.Checker.Version == "" && manifest.Checker.ImageDigest == "" {
		return errors.New("checker must record runtime/version or image_digest")
	}
	if manifest.Checker.ExpectedExitCode != nil && (*manifest.Checker.ExpectedExitCode < 0 || *manifest.Checker.ExpectedExitCode > 255) {
		return errors.New("checker.expected_exit_code must be between 0 and 255")
	}
	if manifest.Checker.ImageDigest != "" && !imagePattern.MatchString(manifest.Checker.ImageDigest) {
		return errors.New("checker.image_digest must be sha256:<64 lowercase hex characters>")
	}
	for name, value := range map[string]string{
		"checker.expected_stdout_sha256": manifest.Checker.ExpectedStdoutSHA,
		"checker.expected_stderr_sha256": manifest.Checker.ExpectedStderrSHA,
	} {
		if value != "" && !digestPattern.MatchString(value) {
			return fmt.Errorf("%s must be 64 lowercase hexadecimal characters", name)
		}
	}
	if manifest.Supersedes != "" && len(manifest.Supersedes) > 256 {
		return errors.New("supersedes is too long")
	}
	return nil
}

func validateBinding(binding FileBinding) error {
	if _, err := safeRelative(binding.Path); err != nil {
		return fmt.Errorf("file binding %q: %w", binding.Path, err)
	}
	if !digestPattern.MatchString(binding.SHA256) {
		return fmt.Errorf("file binding %q has an invalid SHA-256", binding.Path)
	}
	return nil
}

func safeRelative(value string) (string, error) {
	if value == "" || strings.TrimSpace(value) != value || strings.ContainsAny(value, "\\:\x00\r\n") {
		return "", errors.New("path must be a non-empty forward-slash relative path")
	}
	clean := filepath.ToSlash(filepath.Clean(filepath.FromSlash(value)))
	if clean == "." || clean != value || strings.HasPrefix(clean, "../") || filepath.IsAbs(filepath.FromSlash(value)) {
		return "", errors.New("path must be a canonical relative path")
	}
	return clean, nil
}

func safePackagePath(root, reference string) (string, error) {
	relative, err := safeRelative(reference)
	if err != nil {
		return "", fmt.Errorf("file %q: %w", reference, err)
	}
	rootAbs, err := filepath.Abs(root)
	if err != nil {
		return "", fmt.Errorf("resolve package root: %w", err)
	}
	candidate := filepath.Join(rootAbs, filepath.FromSlash(relative))
	rel, err := filepath.Rel(rootAbs, candidate)
	if err != nil || rel == ".." || strings.HasPrefix(rel, ".."+string(filepath.Separator)) || filepath.IsAbs(rel) {
		return "", fmt.Errorf("file %q escapes package root", reference)
	}
	current := rootAbs
	parts := strings.Split(rel, string(filepath.Separator))
	for _, part := range parts {
		current = filepath.Join(current, part)
		info, err := os.Lstat(current)
		if err != nil {
			if os.IsNotExist(err) {
				break
			}
			return "", fmt.Errorf("inspect package path %q: %w", reference, err)
		}
		if info.Mode()&os.ModeSymlink != 0 {
			return "", fmt.Errorf("file %q traverses a symbolic link", reference)
		}
	}
	return candidate, nil
}

func readBoundFile(path string, limit int64) ([]byte, error) {
	info, err := os.Lstat(path)
	if err != nil {
		return nil, err
	}
	if info.Mode()&os.ModeSymlink != 0 || !info.Mode().IsRegular() {
		return nil, errors.New("bound path is not a regular non-symlink file")
	}
	if info.Size() < 1 || info.Size() > limit {
		return nil, fmt.Errorf("bound file size must be between 1 and %d bytes", limit)
	}
	file, err := os.Open(path)
	if err != nil {
		return nil, err
	}
	defer file.Close()
	data, err := io.ReadAll(io.LimitReader(file, limit+1))
	if err != nil {
		return nil, err
	}
	if len(data) == 0 || int64(len(data)) > limit {
		return nil, fmt.Errorf("bound file exceeds %d bytes", limit)
	}
	return data, nil
}

func runChecker(root string, checker Checker, timeout time.Duration) (CheckerResult, error) {
	if timeout <= 0 {
		timeout = 30 * time.Second
	}
	workingDirectory := root
	if checker.WorkingDirectory != "" && checker.WorkingDirectory != "." {
		var err error
		workingDirectory, err = safePackagePath(root, checker.WorkingDirectory)
		if err != nil {
			return CheckerResult{}, err
		}
	}
	ctx, cancel := context.WithTimeout(context.Background(), timeout)
	defer cancel()
	command := exec.CommandContext(ctx, checker.Command[0], checker.Command[1:]...)
	command.Dir = workingDirectory
	var stdout, stderr bytes.Buffer
	command.Stdout = &stdout
	command.Stderr = &stderr
	err := command.Run()
	stdoutBytes, stderrBytes := stdout.Bytes(), stderr.Bytes()
	if exitErr, ok := err.(*exec.ExitError); ok {
		_ = exitErr
	}
	if ctx.Err() != nil {
		return CheckerResult{}, fmt.Errorf("package checker timed out: %w", ctx.Err())
	}
	result := CheckerResult{
		Run: true, Status: "FAIL", StdoutSHA256: digest(stdoutBytes), StderrSHA256: digest(stderrBytes),
		ExpectedExit: checker.ExpectedExitCode, ExpectedStdout: checker.ExpectedStdoutSHA, ExpectedStderr: checker.ExpectedStderrSHA,
	}
	if exitErr, ok := err.(*exec.ExitError); ok {
		result.ExitCode = exitErr.ExitCode()
	} else if err != nil {
		return CheckerResult{}, fmt.Errorf("run package checker: %w", err)
	}
	if err == nil {
		result.ExitCode = 0
	}
	expectedExit := 0
	if checker.ExpectedExitCode != nil {
		expectedExit = *checker.ExpectedExitCode
	}
	if result.ExitCode != expectedExit {
		return result, nil
	}
	if checker.ExpectedStdoutSHA != "" && result.StdoutSHA256 != checker.ExpectedStdoutSHA {
		return result, nil
	}
	if checker.ExpectedStderrSHA != "" && result.StderrSHA256 != checker.ExpectedStderrSHA {
		return result, nil
	}
	result.Status = "PASS"
	return result, nil
}

func decodeStrict(data []byte, target any) error {
	decoder := json.NewDecoder(bytes.NewReader(data))
	decoder.DisallowUnknownFields()
	if err := decoder.Decode(target); err != nil {
		return err
	}
	var trailing any
	if err := decoder.Decode(&trailing); err != io.EOF {
		if err == nil {
			return errors.New("trailing JSON document")
		}
		return err
	}
	return nil
}

func digest(data []byte) string {
	sum := sha256.Sum256(data)
	return hex.EncodeToString(sum[:])
}
