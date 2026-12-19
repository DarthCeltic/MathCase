package solver

import (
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
	"reflect"
	"strconv"
	"strings"
	"sync"
	"time"
)

type leanSnapshotRuntime struct {
	Imports           []string
	ImportedArtifacts []LeanImportedArtifactReceipt
	Docker            string
	Image             string
	Manifest          LeanSnapshotManifest
	ManifestPath      string
	ManifestSHA256    string
	ImageCheck        LeanSnapshotImageCheck
}

type LeanSnapshotImageCheck struct {
	Image         string            `json:"image"`
	ImageID       string            `json:"image_id"`
	Labels        map[string]string `json:"labels"`
	StdoutSHA256  string            `json:"stdout_sha256"`
	StartedAtUTC  time.Time         `json:"started_at_utc"`
	FinishedAtUTC time.Time         `json:"finished_at_utc"`
	ExitCode      int               `json:"exit_code"`
}

// ValidateSnapshotConfiguration reopens the qualified manifest and checks its
// image, toolchain, import closure, and optional working-project identity. It
// does not inspect Docker or start Lean, so callers can reject a bad verifier
// configuration before spending time on a proof search.
func (v LeanVerifier) ValidateSnapshotConfiguration(imports []string) error {
	_, err := v.loadQualifiedSnapshot(imports)
	return err
}

// loadQualifiedSnapshot resolves an already-qualified, content-addressed
// snapshot. ProjectRoot is optional: when supplied, it is treated as a
// compatibility input and must be byte-equivalent to the clean source set.
// With ProjectRoot empty, the call consumes only the sealed snapshot reference.
func (v LeanVerifier) loadQualifiedSnapshot(imports []string) (leanSnapshotRuntime, error) {
	manifestPath := strings.TrimSpace(v.SnapshotManifestPath)
	if manifestPath == "" {
		return leanSnapshotRuntime{}, errors.New("lean verifier: a qualified snapshot manifest is required; unsealed project-copy execution is disabled")
	}
	docker, image, err := v.resolveLeanSandbox()
	if err != nil {
		return leanSnapshotRuntime{}, err
	}
	manifest, manifestPath, manifestSHA, err := ReadLeanSnapshotManifest(manifestPath, image)
	if err != nil {
		return leanSnapshotRuntime{}, fmt.Errorf("lean verifier: load qualified snapshot: %w", err)
	}
	toolchain := expectedLeanToolchain(v.ExpectedToolchain)
	if manifest.Toolchain != toolchain {
		return leanSnapshotRuntime{}, fmt.Errorf("lean verifier: snapshot toolchain %q does not match requested toolchain %q", manifest.Toolchain, toolchain)
	}
	if err := v.ImportedArtifact.Validate(imports); err != nil {
		return leanSnapshotRuntime{}, fmt.Errorf("lean verifier: imported MathCase artifact: %w", err)
	}
	importedModule := ""
	if v.ImportedArtifact != nil {
		importedModule = v.ImportedArtifact.ModuleName
		if containsString(manifest.AllowedImports, importedModule) ||
			v.ImportedArtifact.SourceSnapshotID != manifest.SnapshotID ||
			v.ImportedArtifact.SourceSnapshotManifestSHA256 != manifestSHA ||
			v.ImportedArtifact.SourceImage != image || v.ImportedArtifact.SourceToolchain != manifest.Toolchain {
			return leanSnapshotRuntime{}, errors.New("lean verifier: imported artifact does not match or conflicts with the qualified snapshot")
		}
	}
	for _, imported := range imports {
		if imported == importedModule {
			continue
		}
		if !containsString(manifest.AllowedImports, imported) {
			return leanSnapshotRuntime{}, fmt.Errorf("lean verifier: requested import %q is outside the qualified snapshot import closure", imported)
		}
	}
	if v.ProjectRoot != "" {
		if err := validateLeanWorkingProject(v.ProjectRoot, manifest.SourceSnapshot); err != nil {
			return leanSnapshotRuntime{}, fmt.Errorf("lean verifier: supplied working project does not match its qualified source manifest: %w", err)
		}
	}
	runtime := leanSnapshotRuntime{
		Imports: append([]string(nil), imports...),
		Docker:  docker, Image: image, Manifest: manifest, ManifestPath: manifestPath,
		ManifestSHA256: manifestSHA,
	}
	if v.ImportedArtifact != nil {
		runtime.ImportedArtifacts = []LeanImportedArtifactReceipt{*v.ImportedArtifact.receipt()}
	}
	return runtime, nil
}

// prepareLeanSnapshotRuntime adds the live Docker image-label preflight after
// the filesystem-only configuration and identity checks have passed.
func (v LeanVerifier) prepareLeanSnapshotRuntime(ctx context.Context, imports []string) (leanSnapshotRuntime, error) {
	runtime, err := v.loadQualifiedSnapshot(imports)
	if err != nil {
		return leanSnapshotRuntime{}, err
	}
	imageCheck, err := inspectLeanSnapshotImage(ctx, runtime.Docker, runtime.Image, runtime.Manifest)
	if err != nil {
		return leanSnapshotRuntime{}, fmt.Errorf("lean verifier: pinned snapshot image preflight failed before Lean launch: %w", err)
	}
	runtime.ImageCheck = imageCheck
	return runtime, nil
}

// ReadLeanSnapshotManifest reopens the source, build, and compiled inventories
// and validates their cross-linked identities before returning the manifest.
func ReadLeanSnapshotManifest(path, expectedImage string) (LeanSnapshotManifest, string, string, error) {
	absolute, err := filepath.Abs(path)
	if err != nil {
		return LeanSnapshotManifest{}, "", "", fmt.Errorf("resolve manifest path: %w", err)
	}
	linkInfo, err := os.Lstat(absolute)
	if err != nil || linkInfo.Mode()&os.ModeSymlink != 0 || !linkInfo.Mode().IsRegular() {
		return LeanSnapshotManifest{}, "", "", errors.New("manifest must be a regular file, not a link or reparse point")
	}
	file, err := os.Open(absolute)
	if err != nil {
		return LeanSnapshotManifest{}, "", "", err
	}
	defer file.Close()
	before, err := file.Stat()
	if err != nil || !before.Mode().IsRegular() || before.Size() <= 0 || before.Size() > maxLeanSnapshotManifestBytes {
		return LeanSnapshotManifest{}, "", "", errors.New("manifest must be a nonempty regular file within the configured size limit")
	}
	data, err := io.ReadAll(io.LimitReader(file, maxLeanSnapshotManifestBytes+1))
	if err != nil {
		return LeanSnapshotManifest{}, "", "", fmt.Errorf("read manifest: %w", err)
	}
	after, err := file.Stat()
	if err != nil || before.Size() != after.Size() || !before.ModTime().Equal(after.ModTime()) || int64(len(data)) != before.Size() {
		return LeanSnapshotManifest{}, "", "", errors.New("manifest changed while it was being read")
	}
	var manifest LeanSnapshotManifest
	decoder := json.NewDecoder(strings.NewReader(string(data)))
	decoder.DisallowUnknownFields()
	if err := decoder.Decode(&manifest); err != nil {
		return LeanSnapshotManifest{}, "", "", fmt.Errorf("decode manifest: %w", err)
	}
	if err := ensureJSONEOF(decoder); err != nil {
		return LeanSnapshotManifest{}, "", "", err
	}
	if err := manifest.Validate(expectedImage); err != nil {
		return LeanSnapshotManifest{}, "", "", err
	}
	digest := sha256.Sum256(data)
	return manifest, absolute, hex.EncodeToString(digest[:]), nil
}

func validateReceiptSnapshotLink(snapshotID, path, manifestSHA256, image string, snapshot LeanProjectSnapshot) (LeanSnapshotManifest, error) {
	manifest, _, digest, err := ReadLeanSnapshotManifest(path, image)
	if err != nil {
		return LeanSnapshotManifest{}, fmt.Errorf("reopen snapshot manifest: %w", err)
	}
	if manifest.SnapshotID != snapshotID || digest != manifestSHA256 || manifest.ProjectSnapshot.SHA256 != snapshot.SHA256 ||
		manifest.ProjectSnapshot.InventorySHA256 != snapshot.InventorySHA256 || manifest.ProjectSnapshot.SourceManifestSHA256 != snapshot.SourceManifestSHA256 {
		return LeanSnapshotManifest{}, errors.New("receipt snapshot identity does not match its reopened qualified manifest")
	}
	return manifest, nil
}

func validateLeanSnapshotImageCheck(check LeanSnapshotImageCheck, manifest LeanSnapshotManifest, image string) error {
	if check.Image != image || check.ImageID != image || check.ExitCode != 0 || check.StartedAtUTC.IsZero() || check.FinishedAtUTC.Before(check.StartedAtUTC) || !validSHA256(check.StdoutSHA256) {
		return errors.New("snapshot image preflight receipt is incomplete or does not match the pinned image")
	}
	expected := map[string]string{
		"org.mathcase.snapshot.source-manifest-sha256": manifest.SourceManifestSHA256,
		"org.mathcase.snapshot.source-root-sha256":     manifest.SourceSnapshot.SHA256,
		"org.mathcase.snapshot.recipe-sha256":          manifest.RecipeSHA256,
		"org.mathcase.snapshot.base-image-id":          manifest.BaseImageDigest,
		"org.mathcase.snapshot.git-tool-image-id":      manifest.GitToolImageDigest,
		"org.mathcase.snapshot.build-target":           manifest.BuildTarget,
	}
	if len(check.Labels) != len(expected) {
		return errors.New("snapshot image preflight receipt does not retain the complete required label set")
	}
	for key, value := range expected {
		if check.Labels[key] != value {
			return fmt.Errorf("snapshot image preflight label %q does not match the manifest", key)
		}
	}
	return nil
}

func validateLeanSnapshotInvocation(execution LeanSandboxExecution, image, moduleSearchPath, candidateName, artifactName string, requireArtifact bool, importRuntime ...leanSnapshotRuntime) error {
	if execution.DockerExecutable == "" || execution.ContainerName == "" || len(execution.CommandArgv) < 4 || execution.CommandArgv[0] != execution.DockerExecutable {
		return errors.New("Lean snapshot invocation is missing its Docker executable, container, or argv")
	}
	args := execution.CommandArgv[1:]
	for _, arg := range args {
		if strings.HasPrefix(arg, "--incr-") && execution.ImportPreparation == nil {
			return errors.New("native import state requires typed preparation provenance")
		}
	}
	if execution.ImportPreparation != nil {
		if !requireArtifact || len(importRuntime) != 1 {
			return errors.New("typed import consumption requires its qualified consumer runtime")
		}
		if err := validateLeanImportConsumption(execution, importRuntime[0], importRuntime[0].Imports); err != nil {
			return err
		}
		index := -1
		for i, arg := range args {
			if arg == image {
				index = i
			}
		}
		expected := []string{"--incr-load=/mathcase/prepared/imports.snap", "--root=/mathcase/input", "-o", "/mathcase/output/" + artifactName, "/mathcase/input/" + candidateName}
		if index < 0 || !reflect.DeepEqual(args[index+1:], expected) {
			return errors.New("typed import consumer changes pinned compiler options or source")
		}
	}
	baseSearchPath := ""
	importedModules := []string(nil)
	if len(importRuntime) > 1 {
		return errors.New("Lean snapshot invocation has ambiguous qualified runtime evidence")
	}
	if len(importRuntime) == 1 {
		baseSearchPath = strings.Join(importRuntime[0].Manifest.ModuleSearchPath, ":")
		var err error
		importedModules, err = validateLeanImportedArtifactReceipts(importRuntime[0].ImportedArtifacts, importRuntime[0].Imports)
		if err != nil {
			return err
		}
	}
	expectedSearchPath := moduleSearchPath
	if baseSearchPath != "" {
		expectedSearchPath = leanSnapshotModuleSearchPath(importRuntime[0].Manifest, importedModules)
	}
	if moduleSearchPath != expectedSearchPath {
		return errors.New("Lean snapshot invocation module search path does not match its qualified imported artifacts")
	}
	importMountCount := 0
	for _, arg := range args {
		if strings.Contains(arg, ",target=/mathcase/imports") {
			if !strings.HasPrefix(arg, "type=bind,source=") || !strings.HasSuffix(arg, ",target=/mathcase/imports,readonly") {
				return errors.New("Lean snapshot invocation has a malformed imported artifact mount")
			}
			source := strings.TrimSuffix(strings.TrimPrefix(arg, "type=bind,source="), ",target=/mathcase/imports,readonly")
			if source == "" || strings.Contains(source, ",") {
				return errors.New("Lean snapshot invocation has an invalid imported artifact mount source")
			}
			importMountCount++
		}
	}
	if (len(importedModules) == 0 && importMountCount != 0) || (len(importedModules) == 1 && importMountCount != 1) {
		return errors.New("Lean snapshot invocation imported artifact mount count does not match its receipt")
	}
	required := []string{"run", "--rm", "--pull=never", "--network=none", "--read-only", "--user=65532:65532", "--cap-drop=ALL", "--security-opt=no-new-privileges:true", "--pids-limit=128", "--tmpfs", "/mathcase/work:rw,noexec,nosuid,nodev,size=128m,mode=1777", "/mathcase/cache:rw,noexec,nosuid,nodev,size=512m,mode=1777", "--entrypoint=lean", image, "--env=LEAN_PATH=" + moduleSearchPath}
	for _, value := range required {
		if !containsArg(args, value) {
			return fmt.Errorf("Lean snapshot invocation is missing required argument %q", value)
		}
	}
	if _, err := leanSandboxResourceProfileFromArgs(args); err != nil {
		return fmt.Errorf("Lean snapshot invocation has an invalid resource profile: %w", err)
	}
	if !containsConsecutiveArgs(args, "--tmpfs", "/tmp:rw,noexec,nosuid,nodev,size=128m,mode=1777") ||
		!containsArg(args, "--env=HOME=/tmp") || !containsArg(args, "--env=TMPDIR=/tmp") || !containsArg(args, "--env=TMP=/tmp") {
		return errors.New("Lean snapshot invocation is missing its writable temporary space or environment")
	}
	projectMount := false
	for _, arg := range args {
		projectMount = projectMount || strings.Contains(arg, ",target=/mathcase/project")
	}
	if !containsArg(args, "--name") || !containsArg(args, execution.ContainerName) || projectMount {
		return errors.New("Lean snapshot invocation does not bind an isolated container to its exact image without a mutable project mount")
	}
	inputMount := containsArgPrefix(args, "type=bind,source=", ",target=/mathcase/input/"+candidateName+",readonly")
	outputMount := containsArgPrefix(args, "type=bind,source=", ",target=/mathcase/output")
	if requireArtifact {
		if candidateName == "" || artifactName == "" || !inputMount || !outputMount ||
			!containsArg(args, "--root=/mathcase/input") || !containsConsecutiveArgs(args, "-o", "/mathcase/output/"+artifactName) || !containsArg(args, "/mathcase/input/"+candidateName) {
			return errors.New("Lean snapshot invocation is missing its root-contained read-only candidate or isolated compiled-artifact output")
		}
	} else if inputMount || outputMount || !containsArg(args, "--version") {
		return errors.New("Lean snapshot version invocation unexpectedly includes candidate/output mounts or omits --version")
	}
	return nil
}

// Validate the separate read-only audit container without treating its output
// as output from the candidate compiler.
func validateLeanBoundAuditInvocation(execution LeanSandboxExecution, runtime leanSnapshotRuntime, allowed []string) error {
	args := execution.CommandArgv
	entry := -1
	for i, arg := range args {
		if arg == "--entrypoint=lean" {
			entry = i
			break
		}
	}
	tail := append([]string{runtime.Image, "--run", "/mathcase/input/MathCaseDriver.lean", "mathcase_candidate"}, allowed...)
	if entry < 0 || !reflect.DeepEqual(args[entry+1:], tail) || execution.ImportPreparation != nil {
		return errors.New("Lean bound audit has an unexpected command")
	}
	var base []string
	mounts, paths := 0, 0
	for i := 0; i < entry; i++ {
		if args[i] == "--mount" && i+1 < entry && strings.HasPrefix(args[i+1], "type=bind,source=") &&
			strings.HasSuffix(args[i+1], ",target=/mathcase/bound,readonly") {
			mounts++
			i++
			continue
		}
		if args[i] == "--env=LEAN_PATH=/mathcase/bound:"+strings.Join(runtime.Manifest.ModuleSearchPath, ":") {
			paths++
			continue
		}
		base = append(base, args[i])
	}
	if mounts != 1 || paths != 1 {
		return errors.New("Lean bound audit lacks its unique read-only artifact mount")
	}
	// Reuse the common isolation checks with a synthetic output mount. The
	// actual audit command above has no writable host output mount.
	base = append(base, "--mount", "type=bind,source=unused,target=/mathcase/output",
		"--entrypoint=lean", runtime.Image, "--root=/mathcase/input", "-o",
		"/mathcase/output/MathCaseDriver.olean", "/mathcase/input/MathCaseDriver.lean")
	copyExecution := execution
	copyExecution.CommandArgv = base
	return validateLeanSnapshotInvocation(copyExecution, runtime.Image,
		strings.Join(runtime.Manifest.ModuleSearchPath, ":"), "MathCaseDriver.lean", "MathCaseDriver.olean", true)
}

func validateLeanBoundKernelInvocation(execution LeanSandboxExecution, runtime leanSnapshotRuntime, allowed []string) error {
	args := append([]string(nil), execution.CommandArgv...)
	entry := -1
	for i, arg := range args {
		if arg == "--entrypoint=leanchecker" {
			entry = i
			break
		}
	}
	if entry < 0 || !reflect.DeepEqual(args[entry+1:], []string{runtime.Image, "MathCaseCandidate"}) {
		return errors.New("Lean kernel recheck has an unexpected command")
	}
	args = append(args[:entry], "--entrypoint=lean", runtime.Image, "--run", "/mathcase/input/MathCaseDriver.lean", "mathcase_candidate")
	args = append(args, allowed...)
	execution.CommandArgv = args
	return validateLeanBoundAuditInvocation(execution, runtime, allowed)
}

func ensureJSONEOF(decoder *json.Decoder) error {
	var extra any
	if err := decoder.Decode(&extra); !errors.Is(err, io.EOF) {
		if err == nil {
			return errors.New("manifest contains trailing JSON data")
		}
		return fmt.Errorf("manifest trailing data: %w", err)
	}
	return nil
}

func inspectLeanSnapshotImage(ctx context.Context, docker, image string, manifest LeanSnapshotManifest) (LeanSnapshotImageCheck, error) {
	command := exec.CommandContext(ctx, docker, "image", "inspect", image)
	check := LeanSnapshotImageCheck{Image: image, StartedAtUTC: time.Now().UTC()}
	output, err := command.Output()
	check.FinishedAtUTC = time.Now().UTC()
	if err == nil {
		check.ExitCode = 0
		outputSHA := sha256.Sum256(output)
		check.StdoutSHA256 = hex.EncodeToString(outputSHA[:])
	} else {
		var exitError *exec.ExitError
		if errors.As(err, &exitError) {
			check.ExitCode = exitError.ExitCode()
		}
		return check, fmt.Errorf("docker image inspect: %w", err)
	}
	var inspected []struct {
		ID     string `json:"Id"`
		Config struct {
			Labels map[string]string `json:"Labels"`
		} `json:"Config"`
	}
	if err := json.Unmarshal(output, &inspected); err != nil || len(inspected) != 1 {
		return check, errors.New("docker image inspect returned an invalid or ambiguous image record")
	}
	check.ImageID = inspected[0].ID
	if inspected[0].ID != image {
		return check, fmt.Errorf("local image ID %q does not equal pinned image %q", inspected[0].ID, image)
	}
	labels := inspected[0].Config.Labels
	check.Labels = make(map[string]string, 6)
	for key, expected := range map[string]string{
		"org.mathcase.snapshot.source-manifest-sha256": manifest.SourceManifestSHA256,
		"org.mathcase.snapshot.source-root-sha256":     manifest.SourceSnapshot.SHA256,
		"org.mathcase.snapshot.recipe-sha256":          manifest.RecipeSHA256,
		"org.mathcase.snapshot.base-image-id":          manifest.BaseImageDigest,
		"org.mathcase.snapshot.git-tool-image-id":      manifest.GitToolImageDigest,
		"org.mathcase.snapshot.build-target":           manifest.BuildTarget,
	} {
		if labels[key] != expected {
			return check, fmt.Errorf("image label %q = %q, want %q", key, labels[key], expected)
		}
		check.Labels[key] = labels[key]
	}
	return check, nil
}

func validateLeanWorkingProject(root string, expectedSource LeanProjectSnapshot) error {
	_, allEntries, err := BuildLeanSnapshotInventory(root, true)
	if err != nil {
		return err
	}
	var sourceEntries []LeanSnapshotInventoryEntry
	for _, entry := range allEntries {
		if entry.Role == "COMPILED_ARTIFACT" {
			return fmt.Errorf("working project contains compiled artifact %q; pass the sealed snapshot without a working project or rebuild from clean source", entry.Path)
		}
		if !leanSnapshotSourceExcluded(entry.Path) {
			sourceEntries = append(sourceEntries, entry)
		}
	}
	actual := summarizeLeanSnapshotEntries(sourceEntries)
	if actual.SHA256 != expectedSource.SHA256 || actual.FileCount != expectedSource.FileCount || actual.TotalBytes != expectedSource.TotalBytes {
		return errors.New("working source bytes differ from the pinned source manifest")
	}
	return nil
}

func containsString(values []string, target string) bool {
	for _, value := range values {
		if value == target {
			return true
		}
	}
	return false
}

func writeLeanCandidateInput(workspace, name string, source []byte) (string, error) {
	if filepath.Base(name) != name || name == "." || name == ".." || strings.ContainsAny(name, `/\\`) {
		return "", errors.New("Lean candidate input name must be a single filename")
	}
	path := filepath.Join(workspace, name)
	file, err := os.OpenFile(path, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0o400)
	if err != nil {
		return "", err
	}
	if _, err := file.Write(source); err != nil {
		_ = file.Close()
		return "", err
	}
	if err := file.Sync(); err != nil {
		_ = file.Close()
		return "", err
	}
	if err := file.Close(); err != nil {
		return "", err
	}
	if err := os.Chmod(path, 0o444); err != nil {
		return "", err
	}
	return path, nil
}

func verifyLeanCandidateInput(path, expectedSHA256 string) error {
	if !validSHA256(expectedSHA256) {
		return errors.New("Lean candidate expected digest is invalid")
	}
	info, err := os.Lstat(path)
	if err != nil || info.Mode()&os.ModeSymlink != 0 || !info.Mode().IsRegular() || info.Mode().Perm()&0o222 != 0 {
		return errors.New("Lean candidate input must be a read-only regular file")
	}
	file, err := os.Open(path)
	if err != nil {
		return err
	}
	defer file.Close()
	before, err := file.Stat()
	if err != nil || !os.SameFile(info, before) || !before.Mode().IsRegular() {
		return errors.New("Lean candidate input identity changed while opening")
	}
	hasher := sha256.New()
	if _, err := io.Copy(hasher, io.LimitReader(file, maxLeanProofBytes+maxLeanTermBytes+1<<20)); err != nil {
		return err
	}
	after, err := file.Stat()
	if err != nil || !os.SameFile(before, after) || before.Size() != after.Size() || !before.ModTime().Equal(after.ModTime()) {
		return errors.New("Lean candidate input changed while hashing")
	}
	if hex.EncodeToString(hasher.Sum(nil)) != expectedSHA256 {
		return errors.New("Lean candidate input bytes do not match the generated-source digest")
	}
	return nil
}

func buildLeanSnapshotDockerArgs(image, containerName string, manifest LeanSnapshotManifest, candidatePath, candidateName, artifactRoot, artifactName string, leanArgs []string, importedArtifactRoot ...string) ([]string, error) {
	if !validImageDigest(image) || manifest.ImageDigest != image {
		return nil, errors.New("Lean snapshot image argument does not match its manifest")
	}
	profile, err := configuredLeanSandboxResourceProfile()
	if err != nil {
		return nil, fmt.Errorf("Lean snapshot sandbox: %w", err)
	}
	queueLabelArgs, err := queueRunContainerLabelArgs()
	if err != nil {
		return nil, err
	}
	if len(importedArtifactRoot) > 1 {
		return nil, errors.New("Lean snapshot accepts at most one imported artifact directory")
	}
	moduleSearchPath := strings.Join(manifest.ModuleSearchPath, ":")
	var importedMount string
	if len(importedArtifactRoot) == 1 && importedArtifactRoot[0] != "" {
		root := importedArtifactRoot[0]
		info, statErr := os.Lstat(root)
		entries, readErr := os.ReadDir(root)
		if statErr != nil || info.Mode()&os.ModeSymlink != 0 || !info.IsDir() || readErr != nil || len(entries) != 1 {
			return nil, errors.New("Lean imported artifact mount must contain exactly one supported .olean file in a dedicated directory")
		}
		moduleName := strings.TrimSuffix(entries[0].Name(), ".olean")
		moduleInfo, moduleErr := os.Lstat(filepath.Join(root, entries[0].Name()))
		if !strings.HasSuffix(entries[0].Name(), ".olean") || !supportedLeanImportedArtifactModule(moduleName) || moduleErr != nil ||
			moduleInfo.Mode()&os.ModeSymlink != 0 || !moduleInfo.Mode().IsRegular() {
			return nil, errors.New("Lean imported artifact mount must contain one regular, allowlisted MathCase module in a dedicated directory")
		}
		source, mountErr := dockerMountSource(root)
		if mountErr != nil {
			return nil, fmt.Errorf("resolve imported artifact mount: %w", mountErr)
		}
		importedMount = "type=bind,source=" + source + ",target=/mathcase/imports,readonly"
		moduleSearchPath = "/mathcase/imports:" + moduleSearchPath
	}
	args := []string{
		"run", "--rm", "--name", containerName,
	}
	args = append(args, queueLabelArgs...)
	args = append(args,
		"--pull=never", "--network=none", "--read-only", "--user=65532:65532",
		"--cap-drop=ALL", "--security-opt=no-new-privileges:true",
		"--cpus="+profile.cpus, "--memory="+profile.memory, "--pids-limit=128",
		"--ulimit", fmt.Sprintf("fsize=%d:%d", maxCompiledArtifactBytes, maxCompiledArtifactBytes),
		"--tmpfs", "/tmp:rw,noexec,nosuid,nodev,size=128m,mode=1777",
		"--tmpfs", "/mathcase/work:rw,noexec,nosuid,nodev,size=128m,mode=1777",
		"--tmpfs", "/mathcase/cache:rw,noexec,nosuid,nodev,size=512m,mode=1777",
		"--workdir=/mathcase/work", "--env=HOME=/tmp", "--env=TMPDIR=/tmp", "--env=TMP=/tmp",
		"--env=LAKE_HOME=/mathcase/cache", "--env=LEAN_SYSROOT=/opt/lean",
		"--env=LEAN_PATH="+moduleSearchPath,
	)
	if importedMount != "" {
		args = append(args, "--mount", importedMount)
	}
	if candidatePath != "" {
		if filepath.Base(candidateName) != candidateName || candidateName == "." || candidateName == ".." || strings.ContainsAny(candidateName, `/\\`) {
			return nil, errors.New("Lean candidate source name must be a single filename")
		}
		candidateInfo, err := os.Lstat(candidatePath)
		if err != nil || candidateInfo.Mode()&os.ModeSymlink != 0 || !candidateInfo.Mode().IsRegular() {
			return nil, errors.New("Lean candidate source must be a regular, non-link file")
		}
		source, err := dockerMountSource(candidatePath)
		if err != nil {
			return nil, fmt.Errorf("resolve candidate input mount: %w", err)
		}
		args = append(args, "--mount", "type=bind,source="+source+",target=/mathcase/input/"+candidateName+",readonly")
	}
	if artifactRoot != "" || artifactName != "" {
		if artifactRoot == "" || artifactName == "" || filepath.Base(artifactName) != artifactName || artifactName == "." || artifactName == ".." {
			return nil, errors.New("Lean output artifact must use a dedicated directory and a single filename")
		}
		artifactInfo, err := os.Lstat(artifactRoot)
		if err != nil || artifactInfo.Mode()&os.ModeSymlink != 0 || !artifactInfo.IsDir() {
			return nil, errors.New("Lean output artifact root must be a regular directory")
		}
		output, err := dockerMountSource(artifactRoot)
		if err != nil {
			return nil, fmt.Errorf("resolve output mount: %w", err)
		}
		args = append(args, "--mount", "type=bind,source="+output+",target=/mathcase/output")
	}
	args = append(args, "--entrypoint=lean", image)
	args = append(args, leanArgs...)
	return args, nil
}

func runLeanSnapshotCommand(ctx context.Context, runtime leanSnapshotRuntime, candidatePath, candidateName, candidateSHA256, artifactRoot, artifactName string, leanArgs []string, outputLimit int) (*boundedCapture, *boundedCapture, error, LeanSandboxExecution) {
	return runLeanSnapshotPreparedCommand(ctx, runtime, candidatePath, candidateName, candidateSHA256, artifactRoot, artifactName, leanArgs, outputLimit, nil, false)
}

func runLeanSnapshotPreparedCommand(ctx context.Context, runtime leanSnapshotRuntime, candidatePath, candidateName, candidateSHA256, artifactRoot, artifactName string, leanArgs []string, outputLimit int, prepared *preparedLeanImports, requirePreparation bool, importedArtifactRoot ...string) (*boundedCapture, *boundedCapture, error, LeanSandboxExecution) {
	return runLeanSnapshotBoundCommand(ctx, runtime, candidatePath, candidateName, candidateSHA256, artifactRoot, artifactName, leanArgs, outputLimit, prepared, requirePreparation, "", importedArtifactRoot...)
}

// runLeanSnapshotBoundCommand is the shared launcher. A non-empty boundDir mounts the
// trusted audit artifacts read-only for the isolated audit; it is refused with prepared imports.
func runLeanSnapshotBoundCommand(ctx context.Context, runtime leanSnapshotRuntime, candidatePath, candidateName, candidateSHA256, artifactRoot, artifactName string, leanArgs []string, outputLimit int, prepared *preparedLeanImports, requirePreparation bool, boundDir string, importedArtifactRoot ...string) (*boundedCapture, *boundedCapture, error, LeanSandboxExecution) {
	label := leanStepLabel(candidateName, leanArgs)
	step := leanStepLogFrom(ctx).begin(ctx, label)
	stepCtx, cancelStep, limit := newLeanStepContext(ctx)
	defer cancelStep()
	stdout, stderr, runErr, execution := runLeanSnapshotBoundContainer(step.bind(stepCtx), runtime, candidatePath, candidateName, candidateSHA256, artifactRoot, artifactName, leanArgs, outputLimit, prepared, requirePreparation, boundDir, importedArtifactRoot...)
	if limit > 0 && runErr != nil && execution.TimedOut {
		runErr = &LeanStepDeadlineError{Step: label, Limit: limit, Ceiling: leanRequestCeilingReached(ctx, execution.FinishedAtUTC), Err: runErr}
	}
	step.finish(runErr, execution)
	return stdout, stderr, runErr, execution
}

type leanStepTimeoutKey struct{}
type leanRequestCeilingKey struct{}

type leanRequestCeiling struct {
	deadline time.Time
	limit    time.Duration
}

// newLeanRequestContext bounds one verification request: every container step
// gets its own stepTimeout, and the whole request has an overall ceiling.
func newLeanRequestContext(parent context.Context, stepTimeout, ceiling time.Duration) (context.Context, context.CancelFunc) {
	if stepTimeout <= 0 {
		stepTimeout = defaultLeanTimeout
	}
	if ceiling <= 0 {
		ceiling = defaultLeanRequestCeiling
	}
	ctx, cancel := context.WithTimeout(parent, ceiling)
	deadline, _ := ctx.Deadline()
	ctx = context.WithValue(ctx, leanRequestCeilingKey{}, leanRequestCeiling{deadline: deadline, limit: ceiling})
	return context.WithValue(ctx, leanStepTimeoutKey{}, stepTimeout), cancel
}

// newLeanStepContext gives one container step its own deadline under the
// request's ceiling. Without a request context it changes nothing (limit 0).
func newLeanStepContext(ctx context.Context) (context.Context, context.CancelFunc, time.Duration) {
	limit, _ := ctx.Value(leanStepTimeoutKey{}).(time.Duration)
	if limit <= 0 {
		return ctx, func() {}, 0
	}
	stepCtx, cancel := context.WithTimeout(ctx, limit)
	return stepCtx, cancel, limit
}

func leanRequestCeilingReached(ctx context.Context, finishedAt time.Time) bool {
	ceiling, ok := ctx.Value(leanRequestCeilingKey{}).(leanRequestCeiling)
	return ok && !finishedAt.Before(ceiling.deadline)
}

// LeanStepDeadlineError names the container step whose deadline ended it, and
// whether it was the per-step limit or the whole request's ceiling.
type LeanStepDeadlineError struct {
	Step    string
	Limit   time.Duration
	Ceiling bool
	Err     error
}

func (e *LeanStepDeadlineError) Error() string {
	reason := fmt.Sprintf("the %s per-step limit", e.Limit)
	if e.Ceiling {
		reason = "the request ceiling"
	}
	return fmt.Sprintf("lean step %s: DEADLINE_EXCEEDED at %s: %v", e.Step, reason, e.Err)
}

func (e *LeanStepDeadlineError) Unwrap() error { return e.Err }

func runLeanSnapshotBoundContainer(ctx context.Context, runtime leanSnapshotRuntime, candidatePath, candidateName, candidateSHA256, artifactRoot, artifactName string, leanArgs []string, outputLimit int, prepared *preparedLeanImports, requirePreparation bool, boundDir string, importedArtifactRoot ...string) (*boundedCapture, *boundedCapture, error, LeanSandboxExecution) {
	stdout := newBoundedCapture(outputLimit)
	stderr := newBoundedCapture(outputLimit)
	execution := LeanSandboxExecution{DockerExecutable: runtime.Docker, ExecutionMode: LeanExecutionModeDirect}
	id, err := newLeanEvidenceID()
	if err != nil {
		return stdout, stderr, err, execution
	}
	containerName := "mathcase-" + strings.TrimPrefix(id, "lean-")
	execution.ContainerName = containerName
	if candidatePath != "" {
		if err := verifyLeanCandidateInput(candidatePath, candidateSHA256); err != nil {
			return stdout, stderr, fmt.Errorf("Lean snapshot candidate preflight failed before container launch: %w", err), execution
		}
	}
	args, err := buildLeanSnapshotDockerArgs(runtime.Image, containerName, runtime.Manifest, candidatePath, candidateName, artifactRoot, artifactName, leanArgs, importedArtifactRoot...)
	if err != nil {
		return stdout, stderr, err, execution
	}
	if boundDir != "" {
		if prepared != nil || candidateName != "MathCaseDriver.lean" || artifactRoot != "" {
			return stdout, stderr, newLeanContainmentError(LeanAuditInputNotRederived,
				"the audit step may mount only the bound artifacts, never a compile step's output directory"), execution
		}
		mount, mountErr := dockerMountSource(boundDir)
		if mountErr != nil {
			return stdout, stderr, mountErr, execution
		}
		for i, arg := range args {
			if arg == "--entrypoint=lean" {
				extra := []string{"--mount", "type=bind,source=" + mount + ",target=/mathcase/bound,readonly",
					"--env=LEAN_PATH=/mathcase/bound:" + strings.Join(runtime.Manifest.ModuleSearchPath, ":")}
				args = append(append(append([]string(nil), args[:i]...), extra...), args[i:]...)
				if len(leanArgs) == 1 && leanArgs[0] == "MathCaseCandidate" {
					index := i + len(extra)
					args[index] = "--entrypoint=leanchecker"
				}
				break
			}
		}
	}
	if prepared != nil {
		evidence := prepared.evidence
		index := -1
		for i, arg := range args {
			if arg == "--entrypoint=lean" {
				index = i
				break
			}
		}
		if index < 0 {
			return stdout, stderr, errors.New("import preparation cannot bind its consumer command"), execution
		}
		mounts := []string{"--mount", "type=bind,source=" + filepath.ToSlash(evidence.HeaderCopyPath) + ",target=/mathcase/prepared/imports.snap,readonly",
			"--mount", "type=bind,source=" + filepath.ToSlash(evidence.DependenciesCopyPath) + ",target=/mathcase/prepared/imports.snap.deps,readonly"}
		modified := append([]string(nil), args[:index]...)
		modified = append(modified, mounts...)
		modified = append(modified, args[index:index+2]...)
		modified = append(modified, "--incr-load=/mathcase/prepared/imports.snap")
		args = append(modified, args[index+2:]...)
		execution.ImportPreparation = &evidence
	}
	execution.CommandArgv = append([]string{runtime.Docker}, args...)
	runCtx, cancelRun := context.WithCancel(ctx)
	defer cancelRun()
	var limitCancel sync.Once
	cancelForOutputLimit := func() {
		limitCancel.Do(cancelRun)
	}
	stdout.onLimit = cancelForOutputLimit
	stderr.onLimit = cancelForOutputLimit

	command := exec.CommandContext(runCtx, runtime.Docker, args...)
	command.Stdout = stdout
	command.Stderr = stderr
	runDeadline, _ := runCtx.Deadline()
	execution.StartedAtUTC = time.Now().UTC()
	if execution.ImportPreparation != nil {
		receipt, receiptErr := decodeLeanImportReceipt(execution.ImportPreparation.ProducerReceipt)
		if receiptErr != nil || validateLeanImportReceipt(receipt, runtime, runtime.Imports, execution.StartedAtUTC) != nil {
			if requirePreparation {
				return stdout, stderr, errors.New("required import preparation failed its final reopen check; cold fallback is disabled"), execution
			}
			// Preparation may expire during staging. Select the existing cold
			// command before any Lean process starts; never retry after launch.
			coldArgs, coldErr := buildLeanSnapshotDockerArgs(runtime.Image, containerName, runtime.Manifest, candidatePath, candidateName, artifactRoot, artifactName, leanArgs, importedArtifactRoot...)
			if coldErr != nil {
				return stdout, stderr, coldErr, execution
			}
			execution.ImportPreparation = nil
			execution.CommandArgv = append([]string{runtime.Docker}, coldArgs...)
			command = exec.CommandContext(runCtx, runtime.Docker, coldArgs...)
			command.Stdout, command.Stderr = stdout, stderr
		}
	}
	stopResourceSamples := sampleLeanContainerResources(runtime.Docker, containerName)
	stopPhaseLog := leanStepFromContext(ctx).launch(runtime.Docker, containerName)
	runErr := command.Run()
	stopPhaseLog()
	commandFinishedAt := time.Now().UTC()
	commandContextErr := runCtx.Err()
	execution.FinishedAtUTC = commandFinishedAt
	execution.ContextStatusAtCompletion = leanExecutionCompletionContextStatus(runErr, commandFinishedAt, runDeadline, commandContextErr)
	execution.TimedOut = leanExecutionTimedOut(runErr, commandFinishedAt, runDeadline, commandContextErr)
	execution.ResourceSamples = stopResourceSamples()
	if runErr == nil {
		code := 0
		execution.ExitCode = &code
	} else {
		var exitError *exec.ExitError
		if errors.As(runErr, &exitError) {
			code := exitError.ExitCode()
			execution.ExitCode = &code
		}
	}
	outputLimited := stdout.truncated || stderr.truncated
	if execution.TimedOut {
		execution.ContainerState = inspectLeanContainerState(runtime.Docker, containerName)
	}
	if commandContextErr != nil || outputLimited {
		execution.CleanupAttempted = true
		cleanupCtx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
		cleanup := exec.CommandContext(cleanupCtx, runtime.Docker, "rm", "--force", containerName)
		cleanupErr := cleanup.Run()
		if cleanupErr == nil {
			code := 0
			execution.CleanupExitCode = &code
			execution.CleanupSucceeded = true
		} else {
			var exitError *exec.ExitError
			if errors.As(cleanupErr, &exitError) {
				code := exitError.ExitCode()
				execution.CleanupExitCode = &code
			}
			execution.CleanupError = cleanupErr.Error()
		}
		cancel()
	}
	runErr = settleLeanContainer(runtime.Docker, &execution, runErr)
	return stdout, stderr, runErr, execution
}

func sampleLeanContainerResources(docker, container string) func() []LeanContainerResourceSample {
	stop := make(chan struct{})
	done := make(chan struct{})
	var samples []LeanContainerResourceSample
	var samplesMu sync.Mutex
	go func() {
		defer close(done)
		ticker := time.NewTicker(10 * time.Second)
		defer ticker.Stop()
		for {
			select {
			case <-stop:
				return
			case <-ticker.C:
				ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
				output, err := exec.CommandContext(ctx, docker, "stats", "--no-stream", "--format", "{{.MemUsage}}|{{.CPUPerc}}|{{.PIDs}}", container).Output()
				cancel()
				sample := LeanContainerResourceSample{ObservedAtUTC: time.Now().UTC()}
				if err != nil {
					sample.Error = err.Error()
				} else {
					parts := strings.Split(strings.TrimSpace(string(output)), "|")
					if len(parts) != 3 || strings.TrimSpace(string(output)) == "" {
						sample.Error = "Docker stats returned an unexpected record"
					} else {
						sample.Memory, sample.CPUPercent, sample.PIDs = parts[0], parts[1], parts[2]
					}
				}
				samplesMu.Lock()
				samples = append(samples, sample)
				samplesMu.Unlock()
			}
		}
	}()
	return func() []LeanContainerResourceSample {
		close(stop)
		<-done
		samplesMu.Lock()
		defer samplesMu.Unlock()
		return append([]LeanContainerResourceSample(nil), samples...)
	}
}

func inspectLeanContainerState(docker, container string) *LeanContainerState {
	state := &LeanContainerState{ObservedAtUTC: time.Now().UTC()}
	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()
	output, err := exec.CommandContext(ctx, docker, "inspect", "--format", "{{.State.Status}}|{{.State.OOMKilled}}|{{.State.ExitCode}}", container).Output()
	if err != nil {
		state.Error = err.Error()
		return state
	}
	parts := strings.Split(strings.TrimSpace(string(output)), "|")
	if len(parts) != 3 {
		state.Error = "Docker inspect returned an unexpected state record"
		return state
	}
	state.Status = parts[0]
	if parts[1] == "true" || parts[1] == "false" {
		value := parts[1] == "true"
		state.OOMKilled = &value
	}
	if value, err := strconv.Atoi(parts[2]); err == nil {
		state.ExitCode = &value
	}
	return state
}

// newLeanPhaseContext gives each isolated Lean process its own timeout budget.
// In particular, the --version preflight must not consume the candidate
// compilation budget. The parent context remains the overall cancellation
// boundary for both phases.
func newLeanPhaseContext(parent context.Context, timeout time.Duration) (context.Context, context.CancelFunc) {
	if timeout <= 0 {
		timeout = defaultLeanTimeout
	}
	return context.WithTimeout(parent, timeout)
}

func runLeanSnapshotVersion(ctx context.Context, runtime leanSnapshotRuntime, outputLimit int) (LeanVersionCheck, error) {
	stdout, stderr, runErr, execution := runLeanSnapshotCommand(ctx, runtime, "", "", "", "", "", []string{"--version"}, outputLimit)
	check := LeanVersionCheck{Execution: execution}
	populateLeanVersionOutputEvidence(&check, stdout, stderr, outputLimit)
	if runErr != nil {
		return check, runErr
	}
	if check.OutputTruncated {
		return check, errors.New("Lean version output exceeded the capture limit")
	}
	version := strings.TrimSpace(stdout.String() + "\n" + stderr.String())
	if !strings.Contains(version, "Lean (version 4.33.1") {
		check.Version = version
		return check, fmt.Errorf("Lean version is not the pinned release: %q", version)
	}
	check.Version = version
	return check, nil
}

// leanStepEvent is one line of the optional per-step timing log. It records when
// each container step started and finished, how much of the shared deadline was
// left, and which Docker phase the container was seen in. It is a diagnostic
// record only; it is never part of a receipt or a verdict.
type leanStepEvent struct {
	Step                        string    `json:"step"`
	Event                       string    `json:"event"` // start, launch, docker_phase, finish
	AtUTC                       time.Time `json:"at_utc"`
	ContainerName               string    `json:"container_name,omitempty"`
	DockerPhase                 string    `json:"docker_phase,omitempty"`
	BudgetRemainingMilliseconds *int64    `json:"budget_remaining_ms,omitempty"`
	ElapsedMilliseconds         int64     `json:"elapsed_ms,omitempty"`
	ExitCode                    *int      `json:"exit_code,omitempty"`
	ContextStatus               string    `json:"context_status,omitempty"`
	TimedOut                    bool      `json:"timed_out,omitempty"`
	Error                       string    `json:"error,omitempty"`
}

type leanStepLog struct {
	mu   sync.Mutex
	file *os.File
}

type leanStepLogKey struct{}
type leanStepKey struct{}

// openLeanStepLog opens (appending) a JSON-lines step log. An empty path means no log.
func openLeanStepLog(path string) (*leanStepLog, error) {
	if path == "" {
		return nil, nil
	}
	file, err := os.OpenFile(path, os.O_CREATE|os.O_WRONLY|os.O_APPEND, 0o600)
	if err != nil {
		return nil, fmt.Errorf("lean step log: %w", err)
	}
	return &leanStepLog{file: file}, nil
}

func (l *leanStepLog) Close() error {
	if l == nil {
		return nil
	}
	l.mu.Lock()
	defer l.mu.Unlock()
	return l.file.Close()
}

func (l *leanStepLog) write(event leanStepEvent) {
	if l == nil {
		return
	}
	data, err := json.Marshal(event)
	if err != nil {
		return
	}
	l.mu.Lock()
	defer l.mu.Unlock()
	_, _ = l.file.Write(append(data, '\n'))
}

func withLeanStepLog(ctx context.Context, log *leanStepLog) context.Context {
	if log == nil {
		return ctx
	}
	return context.WithValue(ctx, leanStepLogKey{}, log)
}

func leanStepLogFrom(ctx context.Context) *leanStepLog {
	log, _ := ctx.Value(leanStepLogKey{}).(*leanStepLog)
	return log
}

// leanStepLabel names a container step from its fixed inputs.
func leanStepLabel(candidateName string, leanArgs []string) string {
	switch {
	case len(leanArgs) == 1 && leanArgs[0] == "--version":
		return "version-check"
	case candidateName == "MathCaseTrusted.lean":
		return "audit-build-trusted"
	case candidateName == "MathCaseAudit.lean":
		return "audit-build-checker"
	case candidateName == "MathCaseDriver.lean" && len(leanArgs) == 1 && leanArgs[0] == "MathCaseCandidate":
		return "audit-kernel-recheck"
	case candidateName == "MathCaseDriver.lean":
		return "audit-run"
	}
	return "candidate-compile"
}

type leanStepRecord struct {
	log         *leanStepLog
	step        string
	started     time.Time
	deadline    time.Time
	hasDeadline bool
}

func leanBudgetRemaining(ctx context.Context) *int64 {
	deadline, ok := ctx.Deadline()
	if !ok {
		return nil
	}
	remaining := time.Until(deadline).Milliseconds()
	return &remaining
}

// begin records the start of a step. It is nil-safe: with no log it returns a no-op record.
func (l *leanStepLog) begin(ctx context.Context, step string) *leanStepRecord {
	if l == nil {
		return nil
	}
	now := time.Now().UTC()
	l.write(leanStepEvent{Step: step, Event: "start", AtUTC: now, BudgetRemainingMilliseconds: leanBudgetRemaining(ctx)})
	deadline, hasDeadline := ctx.Deadline()
	return &leanStepRecord{log: l, step: step, started: now, deadline: deadline, hasDeadline: hasDeadline}
}

func (r *leanStepRecord) bind(ctx context.Context) context.Context {
	if r == nil {
		return ctx
	}
	return context.WithValue(ctx, leanStepKey{}, r)
}

func leanStepFromContext(ctx context.Context) *leanStepRecord {
	record, _ := ctx.Value(leanStepKey{}).(*leanStepRecord)
	return record
}

// launch records the moment the Docker command is started and then watches the
// container's Docker phase (absent, created, running, exited) until the returned stop function is called.
func (r *leanStepRecord) launch(docker, container string) func() {
	if r == nil {
		return func() {}
	}
	r.log.write(leanStepEvent{Step: r.step, Event: "launch", AtUTC: time.Now().UTC(), ContainerName: container})
	stop := make(chan struct{})
	done := make(chan struct{})
	go func() {
		defer close(done)
		last := ""
		observe := func() {
			phase := "absent"
			ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
			output, err := exec.CommandContext(ctx, docker, "inspect", "--format", "{{.State.Status}}|{{.State.OOMKilled}}|{{.State.ExitCode}}", container).Output()
			cancel()
			if err == nil {
				phase = strings.SplitN(strings.TrimSpace(string(output)), "|", 2)[0]
			}
			if phase != last {
				last = phase
				r.log.write(leanStepEvent{Step: r.step, Event: "docker_phase", AtUTC: time.Now().UTC(), ContainerName: container, DockerPhase: phase})
			}
		}
		ticker := time.NewTicker(500 * time.Millisecond)
		defer ticker.Stop()
		observe()
		for {
			select {
			case <-stop:
				return
			case <-ticker.C:
				observe()
			}
		}
	}()
	return func() {
		close(stop)
		<-done
	}
}

func (r *leanStepRecord) finish(runErr error, execution LeanSandboxExecution) {
	if r == nil {
		return
	}
	now := time.Now().UTC()
	event := leanStepEvent{
		Step: r.step, Event: "finish", AtUTC: now, ContainerName: execution.ContainerName,
		ElapsedMilliseconds: now.Sub(r.started).Milliseconds(), ExitCode: execution.ExitCode,
		ContextStatus: execution.ContextStatusAtCompletion, TimedOut: execution.TimedOut,
	}
	if runErr != nil {
		event.Error = runErr.Error()
	}
	if r.hasDeadline {
		remaining := r.deadline.Sub(now).Milliseconds()
		event.BudgetRemainingMilliseconds = &remaining
	}
	r.log.write(event)
}
