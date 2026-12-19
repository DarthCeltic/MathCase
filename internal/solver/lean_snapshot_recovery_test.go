package solver

import (
	"encoding/json"
	"os"
	"path/filepath"
	"testing"
	"time"
)

func TestRecoveredLeanSnapshotReopensDistinctWrapperAndFinalLogs(t *testing.T) {
	base := newRecoveredLeanSnapshotFixture(t)
	manifest, _, _, err := ReadLeanSnapshotManifest(base.ManifestPath, base.Manifest.ImageDigest)
	if err != nil {
		t.Fatalf("ReadLeanSnapshotManifest(recovered fixture) error = %v", err)
	}
	if manifest.SnapshotID != base.Manifest.SnapshotID {
		t.Fatalf("recovered snapshot ID = %q, want %q", manifest.SnapshotID, base.Manifest.SnapshotID)
	}

	var receipt LeanSnapshotBuildReceipt
	var recovery LeanSnapshotBuildRecoveryEvidence
	readJSONTest(t, manifest.BuildReceiptPath, &receipt)
	readJSONTest(t, receipt.RecoveryEvidencePath, &recovery)
	if receipt.BuildExitCode != 1 || receipt.BuildStderrPath == recovery.AttemptBuildLogPath ||
		receipt.BuildStderrSHA256 != recovery.BuildLogSHA256 || recovery.BuildLogSHA256 == recovery.AttemptBuildLogSHA256 {
		t.Fatalf("recovered receipt did not preserve separate wrapper and completed logs: receipt=%+v recovery=%+v", receipt, recovery)
	}
}

func TestRecoveredLeanSnapshotRejectsRelabeledImportScope(t *testing.T) {
	base := newRecoveredLeanSnapshotFixture(t)
	var receipt LeanSnapshotBuildReceipt
	readJSONTest(t, base.Manifest.BuildReceiptPath, &receipt)
	var recovery LeanSnapshotBuildRecoveryEvidence
	readJSONTest(t, receipt.RecoveryEvidencePath, &recovery)
	recovery.AllowedImports = []string{"Mathlib"}
	writeJSONTest(t, receipt.RecoveryEvidencePath, recovery)

	receiptData, err := os.ReadFile(base.Manifest.BuildReceiptPath)
	if err != nil {
		t.Fatal(err)
	}
	if err := json.Unmarshal(receiptData, &receipt); err != nil {
		t.Fatal(err)
	}
	recoveryData, err := os.ReadFile(receipt.RecoveryEvidencePath)
	if err != nil {
		t.Fatal(err)
	}
	receipt.RecoveryEvidenceSHA256 = digestHex(recoveryData)
	writeJSONTest(t, base.Manifest.BuildReceiptPath, receipt)

	manifestData, err := os.ReadFile(base.ManifestPath)
	if err != nil {
		t.Fatal(err)
	}
	var manifest LeanSnapshotManifest
	if err := json.Unmarshal(manifestData, &manifest); err != nil {
		t.Fatal(err)
	}
	receiptData, err = os.ReadFile(base.Manifest.BuildReceiptPath)
	if err != nil {
		t.Fatal(err)
	}
	manifest.BuildReceiptSHA256 = digestHex(receiptData)
	manifest.SnapshotID = ComputeLeanSnapshotID(manifest.SourceManifestSHA256, manifest.BuildReceiptSHA256, manifest.ImageDigest, manifest.ProjectSnapshot.SHA256)
	writeJSONTest(t, base.ManifestPath, manifest)

	if _, _, _, err := ReadLeanSnapshotManifest(base.ManifestPath, base.Manifest.ImageDigest); err == nil {
		t.Fatal("ReadLeanSnapshotManifest(relabeled recovered import scope) = nil, want fail-closed refusal")
	}
}

func newRecoveredLeanSnapshotFixture(t *testing.T) testLeanSnapshot {
	t.Helper()
	base := newTestLeanSnapshot(t)
	receiptBytes, err := os.ReadFile(base.Manifest.BuildReceiptPath)
	if err != nil {
		t.Fatal(err)
	}
	var receipt LeanSnapshotBuildReceipt
	if err := json.Unmarshal(receiptBytes, &receipt); err != nil {
		t.Fatal(err)
	}

	root := filepath.Dir(base.ManifestPath)
	finishedAt := time.Now().UTC().Add(-time.Minute)
	finalLog := []byte("Build completed successfully (3 jobs).\nexporting to image\nnaming to docker.io/mathcase/lean-snapshot:fixture-recovered\n")
	finalLogPath := filepath.Join(root, "completed-build.log")
	if err := os.WriteFile(finalLogPath, finalLog, 0o600); err != nil {
		t.Fatal(err)
	}
	finalLogSHA := digestHex(finalLog)
	imageLabels := testSnapshotImageCheck(base.Manifest).Labels
	inspectionPath := filepath.Join(root, "image-inspect.json")
	inspection, err := json.Marshal([]struct {
		ID     string `json:"Id"`
		Config struct {
			Labels map[string]string `json:"Labels"`
		} `json:"Config"`
	}{{ID: base.Manifest.ImageDigest, Config: struct {
		Labels map[string]string `json:"Labels"`
	}{Labels: imageLabels}}})
	if err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(inspectionPath, inspection, 0o600); err != nil {
		t.Fatal(err)
	}
	postSummaryPath := filepath.Join(root, "post-build-summary.json")
	postSummary, err := json.Marshal(struct {
		SchemaVersion   string              `json:"schema_version"`
		ProjectSnapshot LeanProjectSnapshot `json:"project_snapshot"`
	}{SchemaVersion: LeanSnapshotInventorySchemaVersion, ProjectSnapshot: base.Manifest.ProjectSnapshot})
	if err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(postSummaryPath, postSummary, 0o600); err != nil {
		t.Fatal(err)
	}
	attempt := struct {
		SchemaVersion     string    `json:"schema_version"`
		RunID             string    `json:"run_id"`
		Status            string    `json:"status"`
		SourceManifestSHA string    `json:"source_manifest_sha256"`
		SourceRootSHA     string    `json:"source_root_sha256"`
		RecipeSHA         string    `json:"recipe_sha256"`
		ImageTag          string    `json:"image_tag"`
		BuildExitCode     int       `json:"build_exit_code"`
		BuildStderrPath   string    `json:"build_stderr_path"`
		BuildStderrSHA256 string    `json:"build_stderr_sha256"`
		FinishedAtUTC     time.Time `json:"finished_at_utc"`
	}{
		SchemaVersion: "mathcase-lean-snapshot-attempt-v1", RunID: receipt.RunID, Status: "FAILED",
		SourceManifestSHA: receipt.SourceManifestSHA256, SourceRootSHA: receipt.SourceSnapshot.SHA256,
		RecipeSHA: receipt.RecipeSHA256, ImageTag: "mathcase/lean-snapshot:fixture-recovered",
		BuildExitCode: 1, BuildStderrPath: receipt.BuildStderrPath, BuildStderrSHA256: receipt.BuildStderrSHA256,
		FinishedAtUTC: finishedAt,
	}
	attemptBytes, err := json.Marshal(attempt)
	if err != nil {
		t.Fatal(err)
	}
	attemptPath := filepath.Join(root, "failed-wrapper-attempt.json")
	if err := os.WriteFile(attemptPath, attemptBytes, 0o600); err != nil {
		t.Fatal(err)
	}
	recovery := LeanSnapshotBuildRecoveryEvidence{
		SchemaVersion: "mathcase-lean-snapshot-build-recovery-v1", RunID: receipt.RunID, RecoveredAtUTC: time.Now().UTC(),
		AttemptPath: attemptPath, AttemptSHA256: digestHex(attemptBytes), AttemptStatus: "FAILED", AttemptExitCode: 1,
		AttemptBuildLogPath: receipt.BuildStderrPath, AttemptBuildLogSHA256: receipt.BuildStderrSHA256, AttemptFinishedAtUTC: finishedAt,
		BuildLogPath: finalLogPath, BuildLogSHA256: finalLogSHA, BuildLogExtendedAfterTimeout: true, BuildLogObservedModTimeUTC: finishedAt.Add(time.Second),
		BuildCompletedJobs: 3, ImageTag: attempt.ImageTag, ImageDigest: base.Manifest.ImageDigest,
		ImageInspectionPath: inspectionPath, ImageInspectionSHA256: digestHex(inspection), ImageLabels: imageLabels,
		InventoryPath: base.Manifest.InventoryPath, InventorySHA256: base.Manifest.InventorySHA256,
		PostSummaryPath: postSummaryPath, PostSummarySHA256: digestHex(postSummary),
		PreBuildSummaryPath: receipt.PreBuildSummaryPath, PreBuildSummarySHA256: receipt.PreBuildSummarySHA256,
		SourceManifestSHA256: receipt.SourceManifestSHA256, SourceRootSHA256: receipt.SourceSnapshot.SHA256,
		RecipeSHA256: receipt.RecipeSHA256, BaseImageDigest: receipt.BaseImageDigest, GitToolImageDigest: receipt.GitToolImageDigest,
		BuildTarget: base.Manifest.BuildTarget, ProjectSnapshotSHA256: base.Manifest.ProjectSnapshot.SHA256, AllowedImports: append([]string(nil), base.Manifest.AllowedImports...),
	}
	recoveryPath := filepath.Join(root, "recovery-evidence.json")
	writeJSONTest(t, recoveryPath, recovery)
	recoveryBytes, err := os.ReadFile(recoveryPath)
	if err != nil {
		t.Fatal(err)
	}
	receipt.SchemaVersion = "mathcase-lean-snapshot-build-v2"
	receipt.FinishedAtUTC = time.Now().UTC()
	receipt.BuildStderrPath = finalLogPath
	receipt.BuildStderrSHA256 = finalLogSHA
	receipt.BuildExitCode = 1
	receipt.RecoveryEvidencePath = recoveryPath
	receipt.RecoveryEvidenceSHA256 = digestHex(recoveryBytes)
	writeJSONTest(t, base.Manifest.BuildReceiptPath, receipt)
	updatedReceiptBytes, err := os.ReadFile(base.Manifest.BuildReceiptPath)
	if err != nil {
		t.Fatal(err)
	}
	base.Manifest.BuildReceiptSHA256 = digestHex(updatedReceiptBytes)
	base.Manifest.SnapshotID = ComputeLeanSnapshotID(base.Manifest.SourceManifestSHA256, base.Manifest.BuildReceiptSHA256, base.Manifest.ImageDigest, base.Manifest.ProjectSnapshot.SHA256)
	writeJSONTest(t, base.ManifestPath, base.Manifest)
	manifestBytes, err := os.ReadFile(base.ManifestPath)
	if err != nil {
		t.Fatal(err)
	}
	base.ManifestSHA256 = digestHex(manifestBytes)
	return base
}

func readJSONTest(t *testing.T, path string, output any) {
	t.Helper()
	data, err := os.ReadFile(path)
	if err != nil {
		t.Fatal(err)
	}
	if err := json.Unmarshal(data, output); err != nil {
		t.Fatal(err)
	}
}

func writeJSONTest(t *testing.T, path string, value any) {
	t.Helper()
	data, err := json.MarshalIndent(value, "", "  ")
	if err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(path, append(data, '\n'), 0o600); err != nil {
		t.Fatal(err)
	}
}
