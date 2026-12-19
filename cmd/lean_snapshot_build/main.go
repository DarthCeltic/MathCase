package main

import (
	"bufio"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"runtime"
	"sort"
	"strconv"
	"strings"
	"time"

	"github.com/DarthCeltic/MathCase/internal/solver"
)

type stageReceipt struct {
	SchemaVersion        string                     `json:"schema_version"`
	RunID                string                     `json:"run_id"`
	Status               string                     `json:"status"`
	SourceRoot           string                     `json:"source_root"`
	SourceManifestPath   string                     `json:"source_manifest_path"`
	SourceManifestSHA256 string                     `json:"source_manifest_sha256"`
	SourceSnapshot       solver.LeanProjectSnapshot `json:"source_snapshot"`
	DestinationRoot      string                     `json:"destination_root"`
	ProjectRoot          string                     `json:"project_root"`
	CopiedBytes          int64                      `json:"copied_bytes"`
	CopiedFiles          int64                      `json:"copied_files"`
	ReusedExisting       bool                       `json:"reused_existing_content_addressed_snapshot"`
	StartedAtUTC         time.Time                  `json:"started_at_utc"`
	FinishedAtUTC        time.Time                  `json:"finished_at_utc"`
	Error                string                     `json:"error,omitempty"`
}

type lakeManifest struct {
	Version        string `json:"version"`
	PackagesDir    string `json:"packagesDir"`
	Name           string `json:"name"`
	LakeDir        string `json:"lakeDir"`
	FixedToolchain bool   `json:"fixedToolchain"`
	Packages       []struct {
		Name         string          `json:"name"`
		URL          string          `json:"url"`
		Rev          string          `json:"rev"`
		Type         string          `json:"type"`
		SubDir       json.RawMessage `json:"subDir"`
		Scope        string          `json:"scope"`
		ManifestFile string          `json:"manifestFile"`
		InputRev     string          `json:"inputRev"`
		Inherited    bool            `json:"inherited"`
		ConfigFile   string          `json:"configFile"`
	} `json:"packages"`
}

type inventorySummary struct {
	SchemaVersion                    string                     `json:"schema_version"`
	InventorySHA256                  string                     `json:"inventory_sha256,omitempty"`
	ProjectBuildArtifactFileCount    int64                      `json:"project_build_artifact_file_count"`
	DependencyBuildArtifactFileCount int64                      `json:"dependency_build_artifact_file_count"`
	ProjectSnapshot                  solver.LeanProjectSnapshot `json:"project_snapshot"`
}

type buildAttempt struct {
	SchemaVersion       string    `json:"schema_version"`
	RunID               string    `json:"run_id"`
	Status              string    `json:"status"`
	StartedAtUTC        time.Time `json:"started_at_utc"`
	FinishedAtUTC       time.Time `json:"finished_at_utc"`
	Error               string    `json:"error,omitempty"`
	SourceManifestPath  string    `json:"source_manifest_path"`
	SourceManifestSHA   string    `json:"source_manifest_sha256"`
	SourceRootSHA       string    `json:"source_root_sha256"`
	BaseImageReference  string    `json:"base_image_reference"`
	BaseImageID         string    `json:"base_image_id,omitempty"`
	ImageTag            string    `json:"image_tag"`
	ImageID             string    `json:"image_id,omitempty"`
	RecipeSHA256        string    `json:"recipe_sha256,omitempty"`
	DockerExecutable    string    `json:"docker_executable"`
	DockerVersion       string    `json:"docker_version,omitempty"`
	GitToolImageRef     string    `json:"git_tool_image_reference"`
	GitToolImageID      string    `json:"git_tool_image_id,omitempty"`
	BuildArguments      []string  `json:"build_arguments,omitempty"`
	BuildStdoutPath     string    `json:"build_stdout_path,omitempty"`
	BuildStderrPath     string    `json:"build_stderr_path,omitempty"`
	BuildStdoutSHA256   string    `json:"build_stdout_sha256,omitempty"`
	BuildStderrSHA256   string    `json:"build_stderr_sha256,omitempty"`
	BuildExitCode       int       `json:"build_exit_code"`
	PreBuildSummaryPath string    `json:"pre_build_summary_path,omitempty"`
	InventoryPath       string    `json:"inventory_path,omitempty"`
	PostSummaryPath     string    `json:"post_build_summary_path,omitempty"`
}

func main() {
	if err := run(); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}

func run() (returnErr error) {
	store := flag.String("store", "", "durable data root on T:")
	stageReceiptPath := flag.String("stage-receipt", "", "verified source staging receipt")
	docker := flag.String("docker", "docker", "Docker executable")
	baseImage := flag.String("base-image", "mathcase/lean-sandbox:4.33.1", "already-installed Lean base image reference")
	gitToolImage := flag.String("git-tool-image", "mathcase/lean-sandbox:4.33.1", "already-installed MathCase Lean image supplying the Git executable required by Lake")
	recipe := flag.String("recipe", "sandbox/lean/MathlibSnapshot.Dockerfile", "snapshot Dockerfile")
	buildTarget := flag.String("build-target", "MathCaseFirstRung", "exact Lake target to build")
	toolchain := flag.String("toolchain", "leanprover/lean4:v4.33.1", "pinned Lean toolchain")
	importsText := flag.String("imports", "Mathlib.Data.Nat.Basic", "comma-separated permitted Lean imports")
	buildTimeout := flag.Duration("timeout", 4*time.Hour, "bounded clean image-build timeout")
	recoverAttemptPath := flag.String("recover-attempt", "", "recover a preserved BuildKit image exported after its wrapper timeout without rebuilding")
	flag.Parse()
	if strings.TrimSpace(*recoverAttemptPath) != "" {
		if flag.NArg() != 0 || *store == "" || *stageReceiptPath == "" {
			return errors.New("--recover-attempt requires --store and --stage-receipt")
		}
		flag.Visit(func(value *flag.Flag) {
			if value.Name == "imports" {
				returnErr = errors.New("--imports cannot relabel a recovered image; recovery derives scope from the original attempt and staged source")
			}
		})
		if returnErr != nil {
			return returnErr
		}
		return recoverCompletedBuild(*store, *stageReceiptPath, *recoverAttemptPath, *docker, *toolchain)
	}
	if flag.NArg() != 0 || *store == "" || *stageReceiptPath == "" || *baseImage == "" || *recipe == "" || *buildTarget == "" || *toolchain == "" || *buildTimeout <= 0 {
		return errors.New("--store, --stage-receipt, --base-image, --recipe, --build-target, and a positive --timeout are required")
	}
	if runtime.GOOS != "windows" {
		return errors.New("snapshot image preparation is currently qualified for the Windows Docker Desktop host only")
	}
	storeRoot, err := filepath.Abs(*store)
	if err != nil {
		return err
	}
	stagePath, err := filepath.Abs(*stageReceiptPath)
	if err != nil {
		return err
	}
	stage, err := readStageReceipt(stagePath)
	if err != nil {
		return err
	}
	if stage.SchemaVersion != "mathcase-lean-source-stage-v1" || (stage.Status != "COPIED_AND_VERIFIED" && stage.Status != "REUSED_VERIFIED") {
		return errors.New("source staging receipt is not a completed, verified snapshot")
	}
	if !filepath.IsAbs(stage.ProjectRoot) || !filepath.IsAbs(stage.SourceManifestPath) || !filepath.IsAbs(stage.SourceRoot) {
		return errors.New("source staging receipt must contain absolute source, project, and manifest paths")
	}
	if !isWithin(storeRoot, stage.ProjectRoot) || !isWithin(storeRoot, stage.SourceManifestPath) {
		return errors.New("source snapshot and manifest must reside inside the configured durable store")
	}
	if err := solver.ValidateLeanSnapshotInventory(stage.SourceManifestPath, stage.SourceManifestSHA256, stage.SourceSnapshot); err != nil {
		return fmt.Errorf("reopen staged source inventory: %w", err)
	}
	sourceSnapshot, _, err := solver.BuildLeanSnapshotInventory(stage.ProjectRoot, false)
	if err != nil {
		return fmt.Errorf("rehash staged source tree: %w", err)
	}
	if sourceSnapshot.SHA256 != stage.SourceSnapshot.SHA256 || sourceSnapshot.FileCount != stage.SourceSnapshot.FileCount || sourceSnapshot.TotalBytes != stage.SourceSnapshot.TotalBytes || sourceSnapshot.CompiledArtifactFileCount != 0 {
		return errors.New("staged source tree no longer matches its recorded source inventory")
	}
	imports, err := parseImports(*importsText)
	if err != nil {
		return err
	}
	toolchainBytes, err := os.ReadFile(filepath.Join(stage.ProjectRoot, "lean-toolchain"))
	if err != nil || strings.TrimSpace(string(toolchainBytes)) != *toolchain {
		return fmt.Errorf("staged project toolchain does not match %q", *toolchain)
	}
	packagePins, modulePaths, err := readPackagePins(stage.ProjectRoot)
	if err != nil {
		return err
	}
	dockerPath, err := exec.LookPath(*docker)
	if err != nil {
		return fmt.Errorf("resolve Docker executable: %w", err)
	}
	recipePath, err := filepath.Abs(*recipe)
	if err != nil {
		return err
	}
	recipeBytes, err := os.ReadFile(recipePath)
	if err != nil {
		return fmt.Errorf("read snapshot Dockerfile: %w", err)
	}
	started := time.Now().UTC()
	runID := started.Format("20060102T150405.000000000Z")
	logRoot := filepath.Join(storeRoot, "logs", "lean-snapshot", runID)
	manifestRoot := filepath.Join(storeRoot, "manifests")
	if err := os.MkdirAll(logRoot, 0o700); err != nil {
		return err
	}
	if err := os.MkdirAll(manifestRoot, 0o700); err != nil {
		return err
	}
	imageTag := "mathcase/lean-snapshot:" + sourceSnapshot.SHA256[:16] + "-" + runID
	attempt := buildAttempt{
		SchemaVersion:      "mathcase-lean-snapshot-attempt-v1",
		RunID:              runID,
		Status:             "PREPARING",
		StartedAtUTC:       started,
		SourceManifestPath: stage.SourceManifestPath,
		SourceManifestSHA:  stage.SourceManifestSHA256,
		SourceRootSHA:      sourceSnapshot.SHA256,
		BaseImageReference: *baseImage,
		GitToolImageRef:    *gitToolImage,
		ImageTag:           imageTag,
		DockerExecutable:   dockerPath,
		BuildExitCode:      -1,
	}
	attemptPath := filepath.Join(manifestRoot, "mathcase-lean-snapshot-attempt-"+runID+".json")
	defer func() {
		if attempt.Status != "CLEAN_BUILD_QUALIFIED" {
			attempt.Status = "FAILED"
		}
		if returnErr != nil && attempt.Error == "" {
			attempt.Error = returnErr.Error()
		}
		if attempt.FinishedAtUTC.IsZero() {
			attempt.FinishedAtUTC = time.Now().UTC()
		}
		_ = writeJSONExclusive(attemptPath, attempt)
	}()

	ctx, cancel := context.WithTimeout(context.Background(), *buildTimeout)
	defer cancel()
	dockerVersion, err := captureCommand(ctx, dockerPath, []string{"version", "--format", "{{.Server.Version}}"}, logRoot, "docker-version")
	if err != nil {
		attempt.Error = "read Docker server version: " + err.Error()
		return errors.New(attempt.Error)
	}
	attempt.DockerVersion = strings.TrimSpace(dockerVersion)
	baseID, _, err := inspectImage(ctx, dockerPath, *baseImage, logRoot, "base-image-inspect")
	if err != nil {
		attempt.Error = "inspect pinned Lean base image: " + err.Error()
		return errors.New(attempt.Error)
	}
	attempt.BaseImageID = baseID
	baseTag := "mathcase/lean-base-pinned:" + strings.TrimPrefix(baseID, "sha256:")
	if err := runLogged(ctx, dockerPath, []string{"image", "tag", *baseImage, baseTag}, nil, filepath.Join(logRoot, "base-tag.stdout.log"), filepath.Join(logRoot, "base-tag.stderr.log")); err != nil {
		attempt.Error = "tag exact base image ID for offline FROM reference: " + err.Error()
		return errors.New(attempt.Error)
	}
	baseTagID, _, err := inspectImage(ctx, dockerPath, baseTag, logRoot, "pinned-base-inspect")
	if err != nil || baseTagID != baseID {
		attempt.Error = "content-specific base tag does not resolve to the inspected base image ID"
		return errors.New(attempt.Error)
	}
	gitToolID, _, err := inspectImage(ctx, dockerPath, *gitToolImage, logRoot, "git-tool-image-inspect")
	if err != nil {
		attempt.Error = "inspect pinned Git tooling image: " + err.Error()
		return errors.New(attempt.Error)
	}
	attempt.GitToolImageID = gitToolID
	gitToolTag := "mathcase/git-tool-pinned:" + strings.TrimPrefix(gitToolID, "sha256:")
	if err := runLogged(ctx, dockerPath, []string{"image", "tag", *gitToolImage, gitToolTag}, nil, filepath.Join(logRoot, "git-tool-tag.stdout.log"), filepath.Join(logRoot, "git-tool-tag.stderr.log")); err != nil {
		attempt.Error = "tag exact Git tooling image ID for offline build reference: " + err.Error()
		return errors.New(attempt.Error)
	}
	gitToolTagID, _, err := inspectImage(ctx, dockerPath, gitToolTag, logRoot, "pinned-git-tool-inspect")
	if err != nil || gitToolTagID != gitToolID {
		attempt.Error = "content-specific Git tooling tag does not resolve to the inspected image ID"
		return errors.New(attempt.Error)
	}
	leanVersion, err := captureCommand(ctx, dockerPath, []string{"run", "--rm", "--pull=never", "--network=none", "--entrypoint=lean", baseTag, "--version"}, logRoot, "base-lean-version")
	if err != nil || !strings.Contains(leanVersion, "Lean (version 4.33.1,") {
		attempt.Error = fmt.Sprintf("base image Lean version probe did not confirm 4.33.1: %v %q", err, strings.TrimSpace(leanVersion))
		return errors.New(attempt.Error)
	}
	lakeVersion, err := captureCommand(ctx, dockerPath, []string{"run", "--rm", "--pull=never", "--network=none", "--entrypoint=lake", baseTag, "--version"}, logRoot, "base-lake-version")
	if err != nil || !strings.Contains(lakeVersion, "Lean version 4.33.1") {
		attempt.Error = fmt.Sprintf("base image Lake version probe did not confirm Lean 4.33.1: %v %q", err, strings.TrimSpace(lakeVersion))
		return errors.New(attempt.Error)
	}

	snapshotRoot := filepath.Dir(stage.ProjectRoot)
	if filepath.Base(stage.ProjectRoot) != "project" {
		return errors.New("staged project root is not the expected project child of its content-addressed snapshot root")
	}
	contextDir := filepath.Join(snapshotRoot, "build-runs", runID)
	contextDir, err = filepath.Abs(contextDir)
	if err != nil {
		return err
	}
	if !isWithin(snapshotRoot, contextDir) {
		return errors.New("build helper context escaped the content-addressed snapshot root")
	}
	if err := os.MkdirAll(contextDir, 0o700); err != nil {
		return err
	}
	dockerfilePath := filepath.Join(contextDir, "MathlibSnapshot.Dockerfile")
	if err := writeFileExclusive(dockerfilePath, recipeBytes, 0o600); err != nil {
		return err
	}
	helperPath := filepath.Join(contextDir, "lean_snapshot_inventory")
	helperStdout := filepath.Join(logRoot, "inventory-helper-build.stdout.log")
	helperStderr := filepath.Join(logRoot, "inventory-helper-build.stderr.log")
	goPath, err := exec.LookPath("go")
	if err != nil {
		return fmt.Errorf("resolve Go compiler for in-image inventory helper: %w", err)
	}
	helperCommand := exec.CommandContext(ctx, goPath, "build", "-trimpath", "-ldflags=-buildid=", "-o", helperPath, "./cmd/lean_snapshot_inventory")
	repositoryRoot, err := os.Getwd()
	if err != nil {
		return err
	}
	helperCommand.Dir = repositoryRoot
	helperCommand.Env = append(os.Environ(), "GOOS=linux", "GOARCH=amd64", "CGO_ENABLED=0", "GOPROXY=off")
	helperCommand.Stdout, err = os.Create(helperStdout)
	if err != nil {
		return err
	}
	helperOutFile := helperCommand.Stdout.(*os.File)
	helperCommand.Stderr, err = os.Create(helperStderr)
	if err != nil {
		_ = helperOutFile.Close()
		return err
	}
	helperErrFile := helperCommand.Stderr.(*os.File)
	helperErr := helperCommand.Run()
	_ = helperOutFile.Close()
	_ = helperErrFile.Close()
	if helperErr != nil {
		attempt.Error = "build Linux inventory helper: " + helperErr.Error()
		return errors.New(attempt.Error)
	}
	helperSHA, err := sha256File(helperPath)
	if err != nil {
		return err
	}
	recipeHash := hashFields(string(recipeBytes), helperSHA, sourceSnapshot.SHA256, stage.SourceManifestSHA256, baseID, gitToolID, *toolchain, *buildTarget, strings.Join(imports, ","), attempt.DockerVersion, strings.TrimSpace(leanVersion), strings.TrimSpace(lakeVersion))
	attempt.RecipeSHA256 = recipeHash
	attempt.Status = "BUILD_STARTED"
	attempt.PreBuildSummaryPath = filepath.Join(logRoot, "pre-build-summary.json")
	buildOut := filepath.Join(logRoot, "docker-build.stdout.log")
	buildStderr := filepath.Join(logRoot, "docker-build.stderr.log")
	attempt.BuildStdoutPath, attempt.BuildStderrPath = buildOut, buildStderr
	containerInventoryPath := filepath.Join(logRoot, "compiled-snapshot-inventory.jsonl")
	containerSummaryPath := filepath.Join(logRoot, "post-build-summary.json")
	attempt.InventoryPath, attempt.PostSummaryPath = containerInventoryPath, containerSummaryPath

	buildArgs := []string{
		"build", "--pull=false", "--no-cache", "--network=none", "--progress=plain", "--tag", imageTag,
		"--file", dockerfilePath,
		"--build-arg", "MATHCASE_BASE_IMAGE=" + baseTag,
		"--build-arg", "MATHCASE_GIT_IMAGE=" + gitToolTag,
		"--build-arg", "MATHCASE_BUILD_TARGET=" + *buildTarget,
		"--build-arg", "MATHCASE_INVENTORY_BINARY=" + filepath.ToSlash(filepath.Join("build-runs", runID, "lean_snapshot_inventory")),
		"--label", "org.mathcase.snapshot.source-manifest-sha256=" + stage.SourceManifestSHA256,
		"--label", "org.mathcase.snapshot.source-root-sha256=" + sourceSnapshot.SHA256,
		"--label", "org.mathcase.snapshot.recipe-sha256=" + recipeHash,
		"--label", "org.mathcase.snapshot.base-image-id=" + baseID,
		"--label", "org.mathcase.snapshot.git-tool-image-id=" + gitToolID,
		"--label", "org.mathcase.snapshot.build-target=" + *buildTarget,
		snapshotRoot,
	}
	attempt.BuildArguments = append([]string{dockerPath}, buildArgs...)
	buildStart := time.Now().UTC()
	buildRunErr := runLogged(ctx, dockerPath, buildArgs, nil, buildOut, buildStderr)
	attempt.BuildExitCode = exitCode(buildRunErr)
	attempt.BuildStdoutSHA256, _ = sha256File(buildOut)
	attempt.BuildStderrSHA256, _ = sha256File(buildStderr)
	if buildRunErr != nil {
		attempt.Error = "offline clean Docker build failed: " + buildRunErr.Error()
		return errors.New(attempt.Error)
	}
	imageID, imageInfo, err := inspectImage(ctx, dockerPath, imageTag, logRoot, "snapshot-image-inspect")
	if err != nil {
		attempt.Error = "inspect clean-built snapshot image: " + err.Error()
		return errors.New(attempt.Error)
	}
	attempt.ImageID = imageID
	if err := validateLabels(imageInfo, map[string]string{
		"org.mathcase.snapshot.source-manifest-sha256": stage.SourceManifestSHA256,
		"org.mathcase.snapshot.source-root-sha256":     sourceSnapshot.SHA256,
		"org.mathcase.snapshot.recipe-sha256":          recipeHash,
		"org.mathcase.snapshot.base-image-id":          baseID,
		"org.mathcase.snapshot.git-tool-image-id":      gitToolID,
		"org.mathcase.snapshot.build-target":           *buildTarget,
	}); err != nil {
		attempt.Error = err.Error()
		return err
	}
	containerName := "mathcase-snapshot-capture-" + strings.ReplaceAll(runID, ".", "-")
	containerID, err := captureContainer(ctx, dockerPath, imageTag, containerName, attempt.PreBuildSummaryPath, containerSummaryPath, containerInventoryPath, logRoot)
	if err != nil {
		attempt.Error = "capture immutable image inventories: " + err.Error()
		return errors.New(attempt.Error)
	}
	_ = containerID
	postSummary, err := readInventorySummary(containerSummaryPath)
	if err != nil {
		attempt.Error = "read post-build snapshot summary: " + err.Error()
		return errors.New(attempt.Error)
	}
	preSummary, err := readInventorySummary(attempt.PreBuildSummaryPath)
	if err != nil {
		attempt.Error = "read pre-build source summary: " + err.Error()
		return errors.New(attempt.Error)
	}
	if preSummary.ProjectBuildArtifactFileCount != 0 || preSummary.DependencyBuildArtifactFileCount != 0 || preSummary.ProjectSnapshot.CompiledArtifactFileCount != 0 {
		attempt.Error = "clean pre-build inventory contains compiled artifacts"
		return errors.New(attempt.Error)
	}
	if postSummary.ProjectSnapshot.CompiledArtifactFileCount == 0 || postSummary.ProjectSnapshot.SHA256 == "" {
		attempt.Error = "post-build inventory contains no compiled artifacts or snapshot identity"
		return errors.New(attempt.Error)
	}
	inventorySHA, err := sha256File(containerInventoryPath)
	if err != nil {
		return err
	}
	projectSnapshot := postSummary.ProjectSnapshot
	projectSnapshot.SourceManifestSHA256 = stage.SourceManifestSHA256
	projectSnapshot.InventorySHA256 = inventorySHA
	projectSnapshot.ImageDigest = imageID
	if err := solver.ValidateLeanSnapshotInventory(containerInventoryPath, inventorySHA, projectSnapshot); err != nil {
		attempt.Error = "post-build inventory failed independent reopen: " + err.Error()
		return errors.New(attempt.Error)
	}
	buildStartTime, buildFinishTime := buildStart, time.Now().UTC()
	preSummarySHA, err := sha256File(attempt.PreBuildSummaryPath)
	if err != nil {
		return err
	}
	buildReceipt := solver.LeanSnapshotBuildReceipt{
		SchemaVersion:                   "mathcase-lean-snapshot-build-v1",
		RunID:                           runID,
		StartedAtUTC:                    buildStartTime,
		FinishedAtUTC:                   buildFinishTime,
		DockerExecutable:                dockerPath,
		DockerVersion:                   attempt.DockerVersion,
		SourceManifestSHA256:            stage.SourceManifestSHA256,
		SourceSnapshot:                  stage.SourceSnapshot,
		RecipeSHA256:                    recipeHash,
		BaseImageDigest:                 baseID,
		GitToolImageDigest:              gitToolID,
		ImageDigest:                     imageID,
		Toolchain:                       *toolchain,
		BuildTarget:                     *buildTarget,
		BuildArguments:                  attempt.BuildArguments,
		BuildStdoutPath:                 buildOut,
		BuildStderrPath:                 buildStderr,
		BuildStdoutSHA256:               attempt.BuildStdoutSHA256,
		BuildStderrSHA256:               attempt.BuildStderrSHA256,
		BuildExitCode:                   0,
		PreBuildSummaryPath:             attempt.PreBuildSummaryPath,
		PreBuildSummarySHA256:           preSummarySHA,
		NetworkDisabled:                 true,
		PreBuildProjectArtifactCount:    preSummary.ProjectBuildArtifactFileCount,
		PreBuildDependencyArtifactCount: preSummary.DependencyBuildArtifactFileCount,
		PostBuildProjectSnapshot:        projectSnapshot,
	}
	buildReceiptPath := filepath.Join(manifestRoot, "mathcase-lean-snapshot-build-"+runID+".json")
	if err := writeJSONExclusive(buildReceiptPath, buildReceipt); err != nil {
		return err
	}
	buildReceiptSHA, err := sha256File(buildReceiptPath)
	if err != nil {
		return err
	}
	snapshotID := solver.ComputeLeanSnapshotID(stage.SourceManifestSHA256, buildReceiptSHA, imageID, projectSnapshot.SHA256)
	manifest := solver.LeanSnapshotManifest{
		SchemaVersion:                   solver.LeanSnapshotManifestSchemaVersion,
		SnapshotID:                      snapshotID,
		SourceManifestPath:              stage.SourceManifestPath,
		SourceManifestSHA256:            stage.SourceManifestSHA256,
		SourceSnapshot:                  stage.SourceSnapshot,
		InventoryPath:                   containerInventoryPath,
		InventorySHA256:                 inventorySHA,
		BuildReceiptPath:                buildReceiptPath,
		BuildReceiptSHA256:              buildReceiptSHA,
		RecipeSHA256:                    recipeHash,
		BaseImageDigest:                 baseID,
		GitToolImageDigest:              gitToolID,
		ImageDigest:                     imageID,
		Toolchain:                       *toolchain,
		BuildTarget:                     *buildTarget,
		AllowedImports:                  imports,
		ModuleSearchPath:                modulePaths,
		ProjectSnapshot:                 projectSnapshot,
		PackagePins:                     packagePins,
		CleanBuild:                      true,
		NetworkDisabled:                 true,
		PreBuildProjectArtifactCount:    preSummary.ProjectBuildArtifactFileCount,
		PreBuildDependencyArtifactCount: preSummary.DependencyBuildArtifactFileCount,
	}
	manifestPath := filepath.Join(manifestRoot, "mathcase-lean-snapshot-"+runID+".json")
	manifestBytes, err := json.MarshalIndent(manifest, "", "  ")
	if err != nil {
		return err
	}
	manifestBytes = append(manifestBytes, '\n')
	if err := writeBytesExclusive(manifestPath, manifestBytes, 0o600); err != nil {
		return err
	}
	if _, _, _, err := solver.ReadLeanSnapshotManifest(manifestPath, imageID); err != nil {
		attempt.Error = "reopen completed qualified snapshot manifest: " + err.Error()
		return errors.New(attempt.Error)
	}
	attempt.Status = "CLEAN_BUILD_QUALIFIED"
	attempt.FinishedAtUTC = time.Now().UTC()
	fmt.Printf("status=%s snapshot_id=%s image_id=%s source_root_sha256=%s project_root_sha256=%s inventory_sha256=%s manifest=%s build_receipt=%s attempt=%s\n",
		attempt.Status, snapshotID, imageID, sourceSnapshot.SHA256, projectSnapshot.SHA256, inventorySHA, manifestPath, buildReceiptPath, attemptPath)
	return nil
}

func recoverCompletedBuild(store, stageReceiptPath, attemptPath, dockerExecutable, toolchain string) error {
	if runtime.GOOS != "windows" {
		return errors.New("snapshot image recovery is currently qualified for the Windows Docker Desktop host only")
	}
	storeRoot, err := filepath.Abs(store)
	if err != nil {
		return err
	}
	stagePath, err := filepath.Abs(stageReceiptPath)
	if err != nil {
		return err
	}
	stage, err := readStageReceipt(stagePath)
	if err != nil {
		return fmt.Errorf("read recovery source-stage receipt: %w", err)
	}
	if stage.SchemaVersion != "mathcase-lean-source-stage-v1" || (stage.Status != "COPIED_AND_VERIFIED" && stage.Status != "REUSED_VERIFIED") ||
		!isWithin(storeRoot, stage.ProjectRoot) || !isWithin(storeRoot, stage.SourceManifestPath) {
		return errors.New("recovery source-stage receipt is invalid or outside the configured store")
	}
	attemptAbs, err := filepath.Abs(attemptPath)
	if err != nil || !isWithin(filepath.Join(storeRoot, "manifests"), attemptAbs) {
		return errors.New("recovery attempt must be inside the configured snapshot manifest store")
	}
	attemptData, err := os.ReadFile(attemptAbs)
	if err != nil {
		return err
	}
	var attempt buildAttempt
	attemptDecoder := json.NewDecoder(strings.NewReader(string(attemptData)))
	attemptDecoder.DisallowUnknownFields()
	if err := attemptDecoder.Decode(&attempt); err != nil {
		return fmt.Errorf("decode original snapshot build attempt: %w", err)
	}
	if err := attemptDecoder.Decode(new(any)); err != io.EOF {
		return errors.New("original snapshot build attempt has trailing JSON")
	}
	if attempt.SchemaVersion != "mathcase-lean-snapshot-attempt-v1" || attempt.Status != "FAILED" || attempt.BuildExitCode == 0 || attempt.ImageID != "" ||
		attempt.SourceManifestSHA != stage.SourceManifestSHA256 || attempt.SourceRootSHA != stage.SourceSnapshot.SHA256 {
		return errors.New("recovery requires the matching failed wrapper attempt with no prior qualified image identity")
	}
	if err := solver.ValidateLeanSnapshotInventory(stage.SourceManifestPath, stage.SourceManifestSHA256, stage.SourceSnapshot); err != nil {
		return fmt.Errorf("reopen recovery source inventory: %w", err)
	}
	sourceSnapshot, _, err := solver.BuildLeanSnapshotInventory(stage.ProjectRoot, false)
	if err != nil {
		return fmt.Errorf("rehash recovery source tree: %w", err)
	}
	if sourceSnapshot.SHA256 != stage.SourceSnapshot.SHA256 || sourceSnapshot.FileCount != stage.SourceSnapshot.FileCount || sourceSnapshot.TotalBytes != stage.SourceSnapshot.TotalBytes || sourceSnapshot.CompiledArtifactFileCount != 0 {
		return errors.New("recovery source tree no longer matches its clean staged source inventory")
	}
	toolchainBytes, err := os.ReadFile(filepath.Join(stage.ProjectRoot, "lean-toolchain"))
	if err != nil || strings.TrimSpace(string(toolchainBytes)) != toolchain {
		return fmt.Errorf("recovery source toolchain does not match %q", toolchain)
	}
	packagePins, modulePaths, err := readPackagePins(stage.ProjectRoot)
	if err != nil {
		return fmt.Errorf("reopen recovery Lake package pins: %w", err)
	}
	buildTarget, err := buildTargetFromArgs(attempt.BuildArguments)
	if err != nil {
		return err
	}
	buildLog, err := os.ReadFile(attempt.BuildStderrPath)
	if err != nil {
		return fmt.Errorf("read preserved Docker BuildKit log: %w", err)
	}
	buildLogInfo, err := os.Lstat(attempt.BuildStderrPath)
	if err != nil || buildLogInfo.Mode()&os.ModeSymlink != 0 || !buildLogInfo.Mode().IsRegular() ||
		buildLogInfo.ModTime().UTC().Before(attempt.FinishedAtUTC) || sha256Bytes(buildLog) == attempt.BuildStderrSHA256 {
		return errors.New("recovery requires a regular BuildKit log that was extended after the wrapper recorded its failed timeout")
	}
	completed := regexp.MustCompile(`Build completed successfully \(([0-9]+) jobs\)\.`).FindStringSubmatch(string(buildLog))
	if len(completed) != 2 || !strings.Contains(string(buildLog), "exporting to image") || !strings.Contains(string(buildLog), "naming to docker.io/"+attempt.ImageTag) {
		return errors.New("preserved BuildKit log does not prove all targets completed and the tagged image was exported")
	}
	completedJobs, err := strconv.Atoi(completed[1])
	if err != nil || completedJobs <= 0 {
		return errors.New("preserved BuildKit completion count is invalid")
	}
	if !containsStringArg(attempt.BuildArguments, "--network=none") || !containsStringArg(attempt.BuildArguments, "--no-cache") || !containsStringArg(attempt.BuildArguments, "--pull=false") {
		return errors.New("original snapshot build was not a clean network-disabled Docker build")
	}
	recoveredAt := time.Now().UTC()
	recoveryRunID := recoveredAt.Format("20060102T150405.000000000Z")
	recoveryRoot := filepath.Join(storeRoot, "logs", "lean-snapshot-recovery", attempt.RunID+"-"+recoveryRunID)
	if err := os.MkdirAll(recoveryRoot, 0o700); err != nil {
		return err
	}
	finalBuildLogPath := filepath.Join(recoveryRoot, "docker-build-stderr-final.log")
	if err := writeBytesExclusive(finalBuildLogPath, buildLog, 0o600); err != nil {
		return fmt.Errorf("preserve complete post-timeout BuildKit log: %w", err)
	}
	finalBuildLogSHA := sha256Bytes(buildLog)
	ctx, cancel := context.WithTimeout(context.Background(), 2*time.Minute)
	defer cancel()
	docker := strings.TrimSpace(dockerExecutable)
	if docker == "" {
		docker = attempt.DockerExecutable
	}
	imageID, imageLabels, err := inspectImage(ctx, docker, attempt.ImageTag, recoveryRoot, "snapshot-image-inspect")
	if err != nil {
		return fmt.Errorf("inspect preserved exported snapshot image: %w", err)
	}
	expectedLabels := map[string]string{
		"org.mathcase.snapshot.source-manifest-sha256": stage.SourceManifestSHA256,
		"org.mathcase.snapshot.source-root-sha256":     stage.SourceSnapshot.SHA256,
		"org.mathcase.snapshot.recipe-sha256":          attempt.RecipeSHA256,
		"org.mathcase.snapshot.base-image-id":          attempt.BaseImageID,
		"org.mathcase.snapshot.git-tool-image-id":      attempt.GitToolImageID,
		"org.mathcase.snapshot.build-target":           buildTarget,
	}
	if err := validateLabels(imageLabels, expectedLabels); err != nil {
		return fmt.Errorf("preserved image identity mismatch: %w", err)
	}
	manifestRoot := filepath.Join(storeRoot, "manifests")
	if err := os.MkdirAll(manifestRoot, 0o700); err != nil {
		return err
	}
	preSummaryPath := filepath.Join(recoveryRoot, "pre-build-summary.json")
	postSummaryPath := filepath.Join(recoveryRoot, "post-build-summary.json")
	inventoryPath := filepath.Join(recoveryRoot, "compiled-snapshot-inventory.jsonl")
	containerName := "mathcase-snapshot-recovery-" + strings.ReplaceAll(attempt.RunID, ".", "-") + "-" + recoveryRunID
	if _, err := captureContainer(ctx, docker, imageID, containerName, preSummaryPath, postSummaryPath, inventoryPath, recoveryRoot); err != nil {
		return fmt.Errorf("capture preserved snapshot's sealed inventories: %w", err)
	}
	preSummary, err := readInventorySummary(preSummaryPath)
	if err != nil {
		return err
	}
	postSummary, err := readInventorySummary(postSummaryPath)
	if err != nil {
		return err
	}
	if preSummary.ProjectBuildArtifactFileCount != 0 || preSummary.DependencyBuildArtifactFileCount != 0 || preSummary.ProjectSnapshot.CompiledArtifactFileCount != 0 ||
		postSummary.ProjectSnapshot.CompiledArtifactFileCount == 0 || postSummary.ProjectSnapshot.SHA256 == "" {
		return errors.New("preserved image summaries do not show a clean source and completed compiled closure")
	}
	inventorySHA, err := sha256File(inventoryPath)
	if err != nil {
		return err
	}
	projectSnapshot := postSummary.ProjectSnapshot
	projectSnapshot.SourceManifestSHA256 = stage.SourceManifestSHA256
	projectSnapshot.InventorySHA256 = inventorySHA
	projectSnapshot.ImageDigest = imageID
	if err := solver.ValidateLeanSnapshotInventory(inventoryPath, inventorySHA, projectSnapshot); err != nil {
		return fmt.Errorf("reopened sealed compiled inventory is invalid: %w", err)
	}
	childSourcePath := filepath.Join(stage.ProjectRoot, "MathCaseSqrtTwoInfiniteDescent.lean")
	childSource, err := os.ReadFile(childSourcePath)
	if err != nil {
		return fmt.Errorf("read exact child source from staged snapshot: %w", err)
	}
	childImports, err := parseLeanImportLines(childSource)
	if err != nil {
		return err
	}
	imports, err := recoveryImportScope(buildTarget)
	if err != nil {
		return err
	}
	requiredModules := append([]string{"MathCaseSqrtTwoInfiniteDescent"}, childImports...)
	if err := requireCompiledModulesInInventory(inventoryPath, modulePaths, requiredModules); err != nil {
		return fmt.Errorf("sealed compiled inventory does not contain the recovered import scope: %w", err)
	}
	preSummarySHA, err := sha256File(preSummaryPath)
	if err != nil {
		return err
	}
	postSummarySHA, err := sha256File(postSummaryPath)
	if err != nil {
		return err
	}
	inspectionPath := filepath.Join(recoveryRoot, "snapshot-image-inspect.json")
	inspectionSHA, err := sha256File(inspectionPath)
	if err != nil {
		return err
	}
	attemptSHA := sha256Bytes(attemptData)
	recovery := solver.LeanSnapshotBuildRecoveryEvidence{
		SchemaVersion: "mathcase-lean-snapshot-build-recovery-v1", RunID: attempt.RunID, RecoveredAtUTC: recoveredAt,
		AttemptPath: attemptAbs, AttemptSHA256: attemptSHA, AttemptStatus: attempt.Status, AttemptExitCode: attempt.BuildExitCode,
		AttemptBuildLogPath: attempt.BuildStderrPath, AttemptBuildLogSHA256: attempt.BuildStderrSHA256, AttemptFinishedAtUTC: attempt.FinishedAtUTC,
		BuildLogPath: finalBuildLogPath, BuildLogSHA256: finalBuildLogSHA, BuildLogExtendedAfterTimeout: true, BuildLogObservedModTimeUTC: buildLogInfo.ModTime().UTC(), BuildCompletedJobs: completedJobs,
		ImageTag: attempt.ImageTag, ImageDigest: imageID, ImageInspectionPath: inspectionPath, ImageInspectionSHA256: inspectionSHA, ImageLabels: imageLabels,
		InventoryPath: inventoryPath, InventorySHA256: inventorySHA, PostSummaryPath: postSummaryPath, PostSummarySHA256: postSummarySHA,
		PreBuildSummaryPath: preSummaryPath, PreBuildSummarySHA256: preSummarySHA,
		SourceManifestSHA256: stage.SourceManifestSHA256, SourceRootSHA256: stage.SourceSnapshot.SHA256, RecipeSHA256: attempt.RecipeSHA256,
		BaseImageDigest: attempt.BaseImageID, GitToolImageDigest: attempt.GitToolImageID, BuildTarget: buildTarget,
		ProjectSnapshotSHA256: projectSnapshot.SHA256, AllowedImports: imports,
	}
	recoveryPath := filepath.Join(manifestRoot, "mathcase-lean-snapshot-recovery-"+attempt.RunID+"-"+recoveryRunID+".json")
	if err := writeJSONExclusive(recoveryPath, recovery); err != nil {
		return fmt.Errorf("write recovery evidence: %w", err)
	}
	recoverySHA, err := sha256File(recoveryPath)
	if err != nil {
		return err
	}
	buildReceipt := solver.LeanSnapshotBuildReceipt{
		SchemaVersion: "mathcase-lean-snapshot-build-v2", RunID: attempt.RunID, StartedAtUTC: attempt.StartedAtUTC, FinishedAtUTC: recoveredAt,
		DockerExecutable: attempt.DockerExecutable, DockerVersion: attempt.DockerVersion, SourceManifestSHA256: stage.SourceManifestSHA256,
		SourceSnapshot: stage.SourceSnapshot, RecipeSHA256: attempt.RecipeSHA256, BaseImageDigest: attempt.BaseImageID, GitToolImageDigest: attempt.GitToolImageID,
		ImageDigest: imageID, Toolchain: toolchain, BuildTarget: buildTarget, BuildArguments: attempt.BuildArguments,
		BuildStdoutPath: attempt.BuildStdoutPath, BuildStderrPath: finalBuildLogPath, BuildStdoutSHA256: attempt.BuildStdoutSHA256,
		BuildStderrSHA256: finalBuildLogSHA, BuildExitCode: attempt.BuildExitCode, PreBuildSummaryPath: preSummaryPath,
		PreBuildSummarySHA256: preSummarySHA, NetworkDisabled: true, PreBuildProjectArtifactCount: preSummary.ProjectBuildArtifactFileCount,
		PreBuildDependencyArtifactCount: preSummary.DependencyBuildArtifactFileCount, PostBuildProjectSnapshot: projectSnapshot,
		RecoveryEvidencePath: recoveryPath, RecoveryEvidenceSHA256: recoverySHA,
	}
	buildReceiptPath := filepath.Join(manifestRoot, "mathcase-lean-snapshot-build-recovered-"+attempt.RunID+"-"+recoveryRunID+".json")
	if err := writeJSONExclusive(buildReceiptPath, buildReceipt); err != nil {
		return fmt.Errorf("write recovered build receipt: %w", err)
	}
	buildReceiptSHA, err := sha256File(buildReceiptPath)
	if err != nil {
		return err
	}
	snapshotID := solver.ComputeLeanSnapshotID(stage.SourceManifestSHA256, buildReceiptSHA, imageID, projectSnapshot.SHA256)
	manifest := solver.LeanSnapshotManifest{
		SchemaVersion: solver.LeanSnapshotManifestSchemaVersion, SnapshotID: snapshotID,
		SourceManifestPath: stage.SourceManifestPath, SourceManifestSHA256: stage.SourceManifestSHA256, SourceSnapshot: stage.SourceSnapshot,
		InventoryPath: inventoryPath, InventorySHA256: inventorySHA, BuildReceiptPath: buildReceiptPath, BuildReceiptSHA256: buildReceiptSHA,
		RecipeSHA256: attempt.RecipeSHA256, BaseImageDigest: attempt.BaseImageID, GitToolImageDigest: attempt.GitToolImageID, ImageDigest: imageID,
		Toolchain: toolchain, BuildTarget: buildTarget, AllowedImports: imports, ModuleSearchPath: modulePaths, ProjectSnapshot: projectSnapshot,
		PackagePins: packagePins, CleanBuild: true, NetworkDisabled: true, PreBuildProjectArtifactCount: preSummary.ProjectBuildArtifactFileCount,
		PreBuildDependencyArtifactCount: preSummary.DependencyBuildArtifactFileCount,
	}
	manifestPath := filepath.Join(manifestRoot, "mathcase-lean-snapshot-recovered-"+attempt.RunID+"-"+recoveryRunID+".json")
	if err := writeJSONExclusive(manifestPath, manifest); err != nil {
		return fmt.Errorf("write recovered snapshot manifest: %w", err)
	}
	if _, _, _, err := solver.ReadLeanSnapshotManifest(manifestPath, imageID); err != nil {
		return fmt.Errorf("reopen recovered snapshot manifest: %w", err)
	}
	fmt.Printf("status=CLEAN_BUILD_RECOVERED_AND_QUALIFIED snapshot_id=%s image_id=%s source_root_sha256=%s project_root_sha256=%s inventory_sha256=%s manifest=%s build_receipt=%s recovery_evidence=%s original_attempt_status=%s original_wrapper_exit=%d\n",
		snapshotID, imageID, stage.SourceSnapshot.SHA256, projectSnapshot.SHA256, inventorySHA, manifestPath, buildReceiptPath, recoveryPath, attempt.Status, attempt.BuildExitCode)
	return nil
}

func buildTargetFromArgs(args []string) (string, error) {
	for index, arg := range args {
		if arg == "--build-arg" && index+1 < len(args) && strings.HasPrefix(args[index+1], "MATHCASE_BUILD_TARGET=") {
			value := strings.TrimPrefix(args[index+1], "MATHCASE_BUILD_TARGET=")
			if strings.TrimSpace(value) != "" {
				return value, nil
			}
		}
	}
	return "", errors.New("original snapshot build arguments do not retain the Lake target")
}

func recoveryImportScope(buildTarget string) ([]string, error) {
	if buildTarget != "MathCaseFirstRung" {
		return nil, errors.New("recovery target does not match the original MathCaseFirstRung build attempt")
	}
	return []string{"MathCaseSqrtTwoInfiniteDescent"}, nil
}

func parseLeanImportLines(source []byte) ([]string, error) {
	scanner := bufio.NewScanner(strings.NewReader(string(source)))
	var imports []string
	seen := make(map[string]struct{})
	for scanner.Scan() {
		line := strings.TrimSpace(scanner.Text())
		if !strings.HasPrefix(line, "import ") {
			continue
		}
		for _, name := range strings.Fields(strings.TrimPrefix(line, "import ")) {
			parsed, err := parseImports(name)
			if err != nil || len(parsed) != 1 {
				return nil, fmt.Errorf("child source contains an invalid module import %q", name)
			}
			if _, ok := seen[name]; ok {
				return nil, fmt.Errorf("child source repeats module import %q", name)
			}
			seen[name] = struct{}{}
			imports = append(imports, name)
		}
	}
	if err := scanner.Err(); err != nil {
		return nil, err
	}
	if len(imports) == 0 {
		return nil, errors.New("child source contains no explicit imports")
	}
	return imports, nil
}

func requireCompiledModulesInInventory(inventoryPath string, moduleSearchPaths, modules []string) error {
	file, err := os.Open(inventoryPath)
	if err != nil {
		return err
	}
	defer file.Close()

	compiled := make(map[string]struct{})
	scanner := bufio.NewScanner(file)
	scanner.Buffer(make([]byte, 64<<10), 1<<20)
	lineNumber := 0
	for scanner.Scan() {
		lineNumber++
		if lineNumber == 1 {
			continue
		}
		var entry solver.LeanSnapshotInventoryEntry
		if err := json.Unmarshal(scanner.Bytes(), &entry); err != nil {
			return fmt.Errorf("decode sealed inventory entry %d: %w", lineNumber, err)
		}
		if entry.Role == "COMPILED_ARTIFACT" && strings.HasSuffix(entry.Path, ".olean") {
			compiled[entry.Path] = struct{}{}
		}
	}
	if err := scanner.Err(); err != nil {
		return err
	}
	for _, module := range modules {
		if module == "Lean" {
			continue // Lean's core library is supplied by the pinned toolchain image.
		}
		found := false
		for _, searchPath := range moduleSearchPaths {
			const imageRoot = "/mathcase/project/"
			if !strings.HasPrefix(searchPath, imageRoot) {
				continue
			}
			prefix := strings.TrimPrefix(searchPath, imageRoot)
			modulePath := strings.ReplaceAll(module, ".", "/") + ".olean"
			inventoryPath := filepath.ToSlash(filepath.Join(prefix, filepath.FromSlash(modulePath)))
			if _, ok := compiled[inventoryPath]; ok {
				found = true
				break
			}
		}
		if !found {
			return fmt.Errorf("required module %q has no compiled .olean in the sealed module search paths", module)
		}
	}
	return nil
}

func containsStringArg(args []string, wanted string) bool {
	for _, arg := range args {
		if arg == wanted {
			return true
		}
	}
	return false
}

func sha256Bytes(data []byte) string {
	digest := sha256.Sum256(data)
	return hex.EncodeToString(digest[:])
}

func readStageReceipt(path string) (stageReceipt, error) {
	var receipt stageReceipt
	data, err := os.ReadFile(path)
	if err != nil {
		return receipt, err
	}
	decoder := json.NewDecoder(strings.NewReader(string(data)))
	decoder.DisallowUnknownFields()
	if err := decoder.Decode(&receipt); err != nil {
		return receipt, err
	}
	if err := decoder.Decode(new(any)); err != io.EOF {
		return receipt, errors.New("source staging receipt contains trailing JSON data")
	}
	return receipt, nil
}

func readPackagePins(projectRoot string) ([]solver.LeanSnapshotPackagePin, []string, error) {
	manifestPath := filepath.Join(projectRoot, "lake-manifest.json")
	data, err := os.ReadFile(manifestPath)
	if err != nil {
		return nil, nil, err
	}
	var manifest lakeManifest
	decoder := json.NewDecoder(strings.NewReader(string(data)))
	decoder.DisallowUnknownFields()
	if err := decoder.Decode(&manifest); err != nil {
		return nil, nil, fmt.Errorf("decode pinned Lake dependency manifest: %w", err)
	}
	sort.Slice(manifest.Packages, func(i, j int) bool { return manifest.Packages[i].Name < manifest.Packages[j].Name })
	pins := make([]solver.LeanSnapshotPackagePin, 0, len(manifest.Packages))
	paths := []string{"/mathcase/project/.lake/build/lib/lean"}
	for _, item := range manifest.Packages {
		if item.Name == "" || item.URL == "" || len(item.Rev) != 40 {
			return nil, nil, fmt.Errorf("Lake package pin %q is incomplete", item.Name)
		}
		for _, char := range item.Rev {
			if !(char >= '0' && char <= '9' || char >= 'a' && char <= 'f') {
				return nil, nil, fmt.Errorf("Lake package %q revision is not lowercase hexadecimal", item.Name)
			}
		}
		packageRoot := filepath.Join(projectRoot, ".lake", "packages", item.Name)
		command := exec.Command("git", "-C", packageRoot, "rev-parse", "HEAD")
		output, err := command.Output()
		if err != nil || strings.TrimSpace(string(output)) != item.Rev {
			return nil, nil, fmt.Errorf("Mathlib dependency %q does not match the pinned revision %s", item.Name, item.Rev)
		}
		modulePath := "/mathcase/project/.lake/packages/" + item.Name + "/.lake/build/lib/lean"
		pins = append(pins, solver.LeanSnapshotPackagePin{Name: item.Name, URL: item.URL, Revision: item.Rev, ModuleSearchPath: modulePath})
		paths = append(paths, modulePath)
	}
	return pins, paths, nil
}

func parseImports(value string) ([]string, error) {
	parts := strings.Split(value, ",")
	imports := make([]string, 0, len(parts))
	seen := make(map[string]struct{}, len(parts))
	for _, item := range parts {
		name := strings.TrimSpace(item)
		if name == "" {
			return nil, errors.New("permitted import list contains an empty item")
		}
		if _, ok := seen[name]; ok {
			return nil, fmt.Errorf("permitted import %q is duplicated", name)
		}
		seen[name] = struct{}{}
		imports = append(imports, name)
	}
	return imports, nil
}

func inspectImage(ctx context.Context, docker, image, outputRoot, name string) (string, map[string]string, error) {
	stdoutPath := filepath.Join(outputRoot, name+".json")
	stderrPath := filepath.Join(outputRoot, name+".stderr.log")
	if err := runLogged(ctx, docker, []string{"image", "inspect", image}, nil, stdoutPath, stderrPath); err != nil {
		return "", nil, err
	}
	data, err := os.ReadFile(stdoutPath)
	if err != nil {
		return "", nil, err
	}
	var records []struct {
		ID     string `json:"Id"`
		Config struct {
			Labels map[string]string `json:"Labels"`
		} `json:"Config"`
	}
	if err := json.Unmarshal(data, &records); err != nil || len(records) != 1 || !strings.HasPrefix(records[0].ID, "sha256:") {
		return "", nil, errors.New("Docker image inspect returned an invalid or ambiguous image record")
	}
	return records[0].ID, records[0].Config.Labels, nil
}

func validateLabels(actual, expected map[string]string) error {
	for key, value := range expected {
		if actual[key] != value {
			return fmt.Errorf("snapshot image label %q = %q, want %q", key, actual[key], value)
		}
	}
	return nil
}

func captureCommand(ctx context.Context, executable string, args []string, outputRoot, name string) (string, error) {
	stdoutPath := filepath.Join(outputRoot, name+".stdout.log")
	stderrPath := filepath.Join(outputRoot, name+".stderr.log")
	if err := runLogged(ctx, executable, args, nil, stdoutPath, stderrPath); err != nil {
		return "", err
	}
	data, err := os.ReadFile(stdoutPath)
	return string(data), err
}

func runLogged(ctx context.Context, executable string, args, env []string, stdoutPath, stderrPath string) error {
	stdout, err := os.OpenFile(stdoutPath, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o600)
	if err != nil {
		return err
	}
	stderr, err := os.OpenFile(stderrPath, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o600)
	if err != nil {
		_ = stdout.Close()
		return err
	}
	command := exec.CommandContext(ctx, executable, args...)
	if env != nil {
		command.Env = append(os.Environ(), env...)
	}
	command.Stdout, command.Stderr = stdout, stderr
	runErr := command.Run()
	closeOutErr, closeErrErr := stdout.Close(), stderr.Close()
	return errors.Join(runErr, closeOutErr, closeErrErr)
}

func captureContainer(ctx context.Context, docker, image, name, preSummaryPath, postSummaryPath, inventoryPath, logRoot string) (string, error) {
	createOut, createErr := filepath.Join(logRoot, "capture-container-create.stdout.log"), filepath.Join(logRoot, "capture-container-create.stderr.log")
	args := []string{"create", "--pull=never", "--network=none", "--name", name, "--entrypoint=/bin/true", image}
	if err := runLogged(ctx, docker, args, nil, createOut, createErr); err != nil {
		return "", err
	}
	data, err := os.ReadFile(createOut)
	if err != nil {
		return "", err
	}
	containerID := strings.TrimSpace(string(data))
	if containerID == "" {
		return "", errors.New("Docker create returned no container ID")
	}
	removed := false
	cleanup := func() error {
		return runLogged(context.Background(), docker, []string{"rm", "-f", containerID}, nil, filepath.Join(logRoot, "capture-container-rm.stdout.log"), filepath.Join(logRoot, "capture-container-rm.stderr.log"))
	}
	defer func() {
		if !removed {
			_ = cleanup()
		}
	}()
	for _, item := range snapshotArtifactCopies(preSummaryPath, postSummaryPath, inventoryPath) {
		out := filepath.Join(logRoot, "docker-cp-"+item.key+".stdout.log")
		stderr := filepath.Join(logRoot, "docker-cp-"+item.key+".stderr.log")
		if err := runLogged(ctx, docker, []string{"cp", containerID + ":" + item.source, item.target}, nil, out, stderr); err != nil {
			return containerID, err
		}
	}
	if err := cleanup(); err != nil {
		return containerID, fmt.Errorf("remove snapshot capture container: %w", err)
	}
	removed = true
	return containerID, nil
}

type snapshotArtifactCopy struct {
	source string
	target string
	key    string
}

func snapshotArtifactCopies(preSummaryPath, postSummaryPath, inventoryPath string) []snapshotArtifactCopy {
	return []snapshotArtifactCopy{
		{source: "/mathcase/pre-build-summary.json", target: preSummaryPath, key: "pre"},
		{source: "/mathcase/snapshot-summary.json", target: postSummaryPath, key: "post-summary"},
		{source: "/mathcase/snapshot-inventory.jsonl", target: inventoryPath, key: "inventory"},
	}
}

func readInventorySummary(path string) (inventorySummary, error) {
	var summary inventorySummary
	data, err := os.ReadFile(path)
	if err != nil {
		return summary, err
	}
	decoder := json.NewDecoder(strings.NewReader(string(data)))
	decoder.DisallowUnknownFields()
	if err := decoder.Decode(&summary); err != nil {
		return summary, err
	}
	if err := decoder.Decode(new(any)); err != io.EOF {
		return summary, errors.New("inventory summary has trailing JSON")
	}
	if summary.SchemaVersion != solver.LeanSnapshotInventorySchemaVersion {
		return summary, errors.New("inventory summary schema is not recognized")
	}
	return summary, nil
}

func hashFields(fields ...string) string {
	hasher := sha256.New()
	for _, field := range fields {
		_, _ = io.WriteString(hasher, fmt.Sprintf("%d:", len(field)))
		_, _ = io.WriteString(hasher, field)
		_, _ = io.WriteString(hasher, "\x00")
	}
	return hex.EncodeToString(hasher.Sum(nil))
}

func sha256File(path string) (string, error) {
	file, err := os.Open(path)
	if err != nil {
		return "", err
	}
	defer file.Close()
	hasher := sha256.New()
	if _, err := io.Copy(hasher, file); err != nil {
		return "", err
	}
	return hex.EncodeToString(hasher.Sum(nil)), nil
}

func writeJSONExclusive(path string, value any) error {
	data, err := json.MarshalIndent(value, "", "  ")
	if err != nil {
		return err
	}
	return writeBytesExclusive(path, append(data, '\n'), 0o600)
}

func writeBytesExclusive(path string, data []byte, mode os.FileMode) error {
	file, err := os.OpenFile(path, os.O_CREATE|os.O_EXCL|os.O_WRONLY, mode)
	if err != nil {
		return err
	}
	if _, err := file.Write(data); err != nil {
		_ = file.Close()
		return err
	}
	if err := file.Sync(); err != nil {
		_ = file.Close()
		return err
	}
	return file.Close()
}

func writeFileExclusive(path string, data []byte, mode os.FileMode) error {
	return writeBytesExclusive(path, data, mode)
}

func exitCode(err error) int {
	if err == nil {
		return 0
	}
	var exitError *exec.ExitError
	if errors.As(err, &exitError) {
		return exitError.ExitCode()
	}
	return -1
}

func isWithin(root, path string) bool {
	relative, err := filepath.Rel(root, path)
	return err == nil && relative != ".." && !filepath.IsAbs(relative) && !strings.HasPrefix(relative, ".."+string(filepath.Separator))
}
