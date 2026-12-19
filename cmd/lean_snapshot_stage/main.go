package main

import (
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"os"
	"path/filepath"
	"time"

	"github.com/DarthCeltic/MathCase/internal/solver"
)

type stageReceipt struct {
	SchemaVersion        string                     `json:"schema_version"`
	RunID                string                     `json:"run_id"`
	Status               string                     `json:"status"`
	SourceRoot           string                     `json:"source_root"`
	SourceManifestPath   string                     `json:"source_manifest_path,omitempty"`
	SourceManifestSHA256 string                     `json:"source_manifest_sha256,omitempty"`
	SourceSnapshot       solver.LeanProjectSnapshot `json:"source_snapshot"`
	DestinationRoot      string                     `json:"destination_root,omitempty"`
	ProjectRoot          string                     `json:"project_root,omitempty"`
	CopiedBytes          int64                      `json:"copied_bytes"`
	CopiedFiles          int64                      `json:"copied_files"`
	ReusedExisting       bool                       `json:"reused_existing_content_addressed_snapshot"`
	StartedAtUTC         time.Time                  `json:"started_at_utc"`
	FinishedAtUTC        time.Time                  `json:"finished_at_utc"`
	Error                string                     `json:"error,omitempty"`
}

func main() {
	if err := run(); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}

func run() error {
	sourceRoot := flag.String("source", "", "pinned first-rung project source path")
	storeRoot := flag.String("store", "", "destination root on the approved storage volume")
	flag.Parse()
	if *sourceRoot == "" || *storeRoot == "" || flag.NArg() != 0 {
		return errors.New("--source and --store are required")
	}
	started := time.Now().UTC()
	runID := started.Format("20060102T150405.000000000Z")
	storeAbs, err := filepath.Abs(*storeRoot)
	if err != nil {
		return err
	}
	sourceAbs, err := filepath.Abs(*sourceRoot)
	if err != nil {
		return err
	}
	manifestRoot := filepath.Join(storeAbs, "manifests")
	if err := os.MkdirAll(manifestRoot, 0o700); err != nil {
		return fmt.Errorf("create manifest directory: %w", err)
	}
	receipt := stageReceipt{SchemaVersion: "mathcase-lean-source-stage-v1", RunID: runID, Status: "SOURCE_INVENTORY_STARTED", SourceRoot: sourceAbs, StartedAtUTC: started}
	sourceSnapshot, sourceEntries, err := solver.BuildLeanSnapshotInventory(sourceAbs, false)
	if err != nil {
		receipt.Status, receipt.Error = "SOURCE_INVENTORY_FAILED", err.Error()
		return writeReceipt(storeAbs, receipt, fmt.Errorf("inventory clean source input: %w", err))
	}
	receipt.SourceSnapshot = sourceSnapshot
	if sourceSnapshot.CompiledArtifactFileCount != 0 {
		receipt.Status, receipt.Error = "SOURCE_INVENTORY_INVALID", "source-only inventory unexpectedly contains compiled artifacts"
		return writeReceipt(storeAbs, receipt, errors.New(receipt.Error))
	}
	derivedRoot := filepath.Join(storeAbs, "derived", "lean-snapshots", "source-"+sourceSnapshot.SHA256)
	projectRoot := filepath.Join(derivedRoot, "project")
	manifestPath := filepath.Join(manifestRoot, "mathcase-lean-source-"+sourceSnapshot.SHA256+"-"+runID+".jsonl")
	manifestSHA, err := solver.WriteLeanSnapshotInventory(manifestPath, sourceSnapshot, sourceEntries)
	if err != nil {
		receipt.Status, receipt.Error = "SOURCE_MANIFEST_FAILED", err.Error()
		return writeReceipt(storeAbs, receipt, fmt.Errorf("publish source inventory: %w", err))
	}
	receipt.SourceManifestPath = manifestPath
	receipt.SourceManifestSHA256 = manifestSHA
	receipt.DestinationRoot = derivedRoot
	receipt.ProjectRoot = projectRoot
	if _, err := os.Lstat(projectRoot); err == nil {
		existing, entries, err := solver.BuildLeanSnapshotInventory(projectRoot, true)
		if err != nil {
			receipt.Status, receipt.Error = "REUSE_REFUSED", err.Error()
		} else if existing.CompiledArtifactFileCount != 0 || existing.FileCount != sourceSnapshot.FileCount {
			receipt.Status = "REUSE_REFUSED"
			receipt.Error = "existing content-addressed folder has compiled or extra files"
		} else if sourceOnly, _, err := solver.BuildLeanSnapshotInventory(projectRoot, false); err != nil || sourceOnly.SHA256 != sourceSnapshot.SHA256 {
			receipt.Status = "REUSE_REFUSED"
			receipt.Error = fmt.Sprintf("existing content-addressed source identity does not match; inventory=%d entries; error=%v", len(entries), err)
		} else {
			receipt.ReusedExisting = true
			receipt.Status = "REUSED_VERIFIED"
			receipt.CopiedBytes = 0
			receipt.CopiedFiles = 0
		}
		if receipt.Status == "REUSE_REFUSED" {
			return writeReceipt(storeAbs, receipt, fmt.Errorf("refuse existing content-addressed snapshot: %s", receipt.Error))
		}
	} else if !errors.Is(err, os.ErrNotExist) {
		return writeReceipt(storeAbs, receipt, fmt.Errorf("inspect content-addressed destination: %w", err))
	} else {
		if err := os.MkdirAll(filepath.Dir(projectRoot), 0o755); err != nil {
			receipt.Status, receipt.Error = "COPY_FAILED", err.Error()
			return writeReceipt(storeAbs, receipt, fmt.Errorf("create source snapshot parent: %w", err))
		}
		copySnapshot, copiedEntries, err := solver.CopyLeanProjectSourceSnapshot(sourceAbs, projectRoot)
		if err != nil {
			receipt.Status, receipt.Error = "COPY_FAILED", err.Error()
			return writeReceipt(storeAbs, receipt, fmt.Errorf("copy clean source snapshot: %w", err))
		}
		if copySnapshot.SHA256 != sourceSnapshot.SHA256 || copySnapshot.FileCount != sourceSnapshot.FileCount || copySnapshot.TotalBytes != sourceSnapshot.TotalBytes || len(copiedEntries) != len(sourceEntries) {
			receipt.Status = "COPY_VERIFICATION_FAILED"
			receipt.Error = "copied source snapshot differs from its prepared inventory"
			return writeReceipt(storeAbs, receipt, errors.New(receipt.Error))
		}
		receipt.Status = "COPIED_AND_VERIFIED"
		receipt.CopiedBytes = copySnapshot.TotalBytes
		receipt.CopiedFiles = copySnapshot.FileCount
	}
	receipt.FinishedAtUTC = time.Now().UTC()
	if err := writeReceipt(storeAbs, receipt, nil); err != nil {
		return err
	}
	fmt.Printf("status=%s source_root_sha256=%s source_manifest_sha256=%s source_bytes=%d source_files=%d copied_bytes=%d copied_files=%d project=%s manifest=%s\n",
		receipt.Status, sourceSnapshot.SHA256, manifestSHA, sourceSnapshot.TotalBytes, sourceSnapshot.FileCount, receipt.CopiedBytes, receipt.CopiedFiles, projectRoot, manifestPath)
	return nil
}

func writeReceipt(storeRoot string, receipt stageReceipt, cause error) error {
	if cause != nil {
		receipt.FinishedAtUTC = time.Now().UTC()
	}
	path := filepath.Join(storeRoot, "manifests", "mathcase-lean-source-stage-"+receipt.RunID+".json")
	data, err := json.MarshalIndent(receipt, "", "  ")
	if err != nil {
		return errors.Join(cause, err)
	}
	data = append(data, '\n')
	file, err := os.OpenFile(path, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0o600)
	if err != nil {
		return errors.Join(cause, fmt.Errorf("write source staging receipt %q: %w", path, err))
	}
	if _, err := file.Write(data); err != nil {
		_ = file.Close()
		return errors.Join(cause, fmt.Errorf("write source staging receipt %q: %w", path, err))
	}
	if err := file.Sync(); err != nil {
		_ = file.Close()
		return errors.Join(cause, fmt.Errorf("sync source staging receipt %q: %w", path, err))
	}
	if err := file.Close(); err != nil {
		return errors.Join(cause, fmt.Errorf("close source staging receipt %q: %w", path, err))
	}
	if cause != nil {
		return fmt.Errorf("%w (receipt: %s)", cause, path)
	}
	fmt.Printf("stage_receipt=%s\n", path)
	return nil
}
