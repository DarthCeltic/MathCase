package main

import (
	"encoding/json"
	"flag"
	"fmt"
	"os"
	"path/filepath"
	"strings"

	"github.com/DarthCeltic/MathCase/internal/solver"
)

type summary struct {
	SchemaVersion                    string                     `json:"schema_version"`
	InventorySHA256                  string                     `json:"inventory_sha256,omitempty"`
	ProjectBuildArtifactFileCount    int64                      `json:"project_build_artifact_file_count"`
	DependencyBuildArtifactFileCount int64                      `json:"dependency_build_artifact_file_count"`
	ProjectSnapshot                  solver.LeanProjectSnapshot `json:"project_snapshot"`
}

func main() {
	root := flag.String("root", "", "project tree to inventory")
	inventory := flag.String("inventory", "", "new inventory JSONL path outside root")
	summaryPath := flag.String("summary", "", "new inventory summary JSON path outside root")
	includeCompiled := flag.Bool("include-compiled", true, "include build outputs and compiled artifacts")
	requireNoCompiled := flag.Bool("require-no-compiled", false, "refuse if any compiled output exists in the inventoried root")
	flag.Parse()
	if *root == "" || *summaryPath == "" || (*inventory == "" && !*requireNoCompiled) || flag.NArg() != 0 {
		fail("root and summary are required; inventory is required unless only checking for compiled outputs")
	}
	rootAbs, err := filepath.Abs(*root)
	if err != nil {
		fail("resolve root: %v", err)
	}
	for _, output := range []string{*inventory, *summaryPath} {
		if output == "" {
			continue
		}
		outputAbs, err := filepath.Abs(output)
		if err != nil {
			fail("resolve output: %v", err)
		}
		if within(rootAbs, outputAbs) {
			fail("inventory outputs must be outside the inventoried project root")
		}
	}
	project, entries, err := solver.BuildLeanSnapshotInventory(rootAbs, *includeCompiled)
	if err != nil {
		fail("build project inventory: %v", err)
	}
	projectArtifacts, dependencyArtifacts := compiledBuildArtifactCounts(entries)
	if *requireNoCompiled && (projectArtifacts != 0 || dependencyArtifacts != 0) {
		fail("clean build preflight found project artifacts=%d dependency artifacts=%d", projectArtifacts, dependencyArtifacts)
	}
	digest := ""
	if *inventory != "" {
		digest, err = solver.WriteLeanSnapshotInventory(*inventory, project, entries)
		if err != nil {
			fail("write project inventory: %v", err)
		}
	}
	data, err := json.MarshalIndent(summary{
		SchemaVersion:                    solver.LeanSnapshotInventorySchemaVersion,
		InventorySHA256:                  digest,
		ProjectBuildArtifactFileCount:    projectArtifacts,
		DependencyBuildArtifactFileCount: dependencyArtifacts,
		ProjectSnapshot:                  project,
	}, "", "  ")
	if err != nil {
		fail("encode summary: %v", err)
	}
	data = append(data, '\n')
	if err := os.MkdirAll(filepath.Dir(*summaryPath), 0o700); err != nil {
		fail("create summary directory: %v", err)
	}
	file, err := os.OpenFile(*summaryPath, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0o600)
	if err != nil {
		fail("create summary: %v", err)
	}
	if _, err := file.Write(data); err != nil {
		_ = file.Close()
		fail("write summary: %v", err)
	}
	if err := file.Sync(); err != nil {
		_ = file.Close()
		fail("sync summary: %v", err)
	}
	if err := file.Close(); err != nil {
		fail("close summary: %v", err)
	}
	fmt.Printf("inventory_sha256=%s\n", digest)
	fmt.Printf("root_sha256=%s files=%d lean_sources=%d compiled_artifacts=%d bytes=%d\n",
		project.SHA256, project.FileCount, project.LeanSourceFileCount, project.CompiledArtifactFileCount, project.TotalBytes)
}

func compiledBuildArtifactCounts(entries []solver.LeanSnapshotInventoryEntry) (project, dependency int64) {
	for _, entry := range entries {
		if entry.Role != "COMPILED_ARTIFACT" {
			continue
		}
		path := "/" + filepath.ToSlash(entry.Path) + "/"
		if strings.Contains(path, "/.lake/packages/") {
			dependency++
		} else {
			project++
		}
	}
	return project, dependency
}

func within(root, path string) bool {
	relative, err := filepath.Rel(root, path)
	return err == nil && relative != ".." && !filepath.IsAbs(relative) && !startsWithParent(relative)
}

func startsWithParent(path string) bool {
	return path == ".." || len(path) > 2 && path[:3] == ".."+string(filepath.Separator)
}

func fail(format string, args ...any) {
	fmt.Fprintf(os.Stderr, format+"\n", args...)
	os.Exit(1)
}
