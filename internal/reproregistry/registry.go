// Package reproregistry reads the generated reproduction inventory without
// executing package code. It is the Go-side view of the same registry that
// the Python connector exposes to MCP and the board.
package reproregistry

import (
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"strings"
)

const (
	Schema       = "mathcase-case-registry-v1"
	MaxFileBytes = 64 << 20
)

type Summary struct {
	Packages                      int `json:"packages"`
	Runnable                      int `json:"runnable"`
	Documented                    int `json:"documented"`
	Orphaned                      int `json:"orphaned"`
	Cataloged                     int `json:"cataloged"`
	Indexed                       int `json:"indexed"`
	RunnerWired                   int `json:"runner_wired"`
	PackagesWithoutRootReadme     int `json:"packages_without_root_readme"`
	PackagesWithoutNativeReceipts int `json:"packages_without_native_receipts"`
	ReceiptlessWithEvidence       int `json:"receiptless_with_evidence"`
	ReceiptlessWithoutEvidence    int `json:"receiptless_without_evidence"`
	PackageManifests              int `json:"package_manifests"`
	PackageManifestIDMismatches   int `json:"package_manifest_id_mismatches"`
}

type DuplicateAudit struct {
	HashGroups         int               `json:"hash_groups"`
	ParticipatingFiles int               `json:"participating_files"`
	ExtraFiles         int               `json:"extra_files"`
	Groups             []json.RawMessage `json:"groups"`
}

type Pointers struct {
	Readme        *string       `json:"readme"`
	Entrypoints   []string      `json:"entrypoints"`
	Inputs        []string      `json:"inputs"`
	Receipts      []string      `json:"receipts"`
	Evidence      []string      `json:"evidence"`
	Documentation []string      `json:"documentation"`
	ReplayCommand string        `json:"replay_command"`
	ReceiptFormat ReceiptFormat `json:"receipt_format"`
}

// ReceiptFormat describes the package-native receipt boundary. The Go reader
// carries this metadata but never infers or executes a package schema.
type ReceiptFormat struct {
	Kind         string   `json:"kind"`
	Extensions   []string `json:"extensions"`
	Verification string   `json:"verification"`
}

// PackageContract is the compact package-v1 manifest projection embedded in
// CASE_REGISTRY. Full input/output bindings remain in package-index; this
// record lets Go discovery show the exact manifest identity and checker
// boundary without creating a second registry.
type PackageContract struct {
	Schema             string                 `json:"schema"`
	ManifestPackageID  string                 `json:"manifest_package_id"`
	DirectoryID        string                 `json:"directory_id"`
	IDMatchesDirectory bool                   `json:"id_matches_directory"`
	Version            string                 `json:"version"`
	Path               string                 `json:"path"`
	SHA256             string                 `json:"sha256"`
	ClaimScope         string                 `json:"claim_scope"`
	EvidenceClass      string                 `json:"evidence_class"`
	Checker            PackageContractChecker `json:"checker"`
	InputCount         int                    `json:"input_count"`
	OutputCount        int                    `json:"output_count"`
	ExecutionMode      string                 `json:"execution_mode"`
}

type PackageContractChecker struct {
	Command           []string `json:"command"`
	WorkingDirectory  string   `json:"working_directory,omitempty"`
	Runtime           string   `json:"runtime,omitempty"`
	Version           string   `json:"version,omitempty"`
	ImageDigest       string   `json:"image_digest,omitempty"`
	ExpectedExitCode  *int     `json:"expected_exit_code,omitempty"`
	ExpectedStdoutSHA string   `json:"expected_stdout_sha256,omitempty"`
	ExpectedStderrSHA string   `json:"expected_stderr_sha256,omitempty"`
}

// FormalConjecturesRef names the declaration, in a pinned snapshot of the
// formal-conjectures repository, that a case's statement corresponds to.
type FormalConjecturesRef struct {
	Repository  string `json:"repository"`
	Commit      string `json:"commit"`
	Declaration string `json:"declaration"`
	File        string `json:"file"`
}

// ExternalIDs is the read-only crosswalk from a case to the same problem
// elsewhere. It records which statement a case checks and nothing about
// whether a problem is open or solved.
type ExternalIDs struct {
	ErdosProblem      *int                 `json:"erdos_problem"`
	FormalConjectures FormalConjecturesRef `json:"formal_conjectures"`
	Arxiv             []string             `json:"arxiv"`
	OEIS              []string             `json:"oeis"`
	Relation          string               `json:"relation"`
}

type Entry struct {
	ID              string           `json:"id"`
	Path            string           `json:"path"`
	Title           string           `json:"title"`
	Purpose         string           `json:"purpose"`
	Status          string           `json:"status"`
	Capability      string           `json:"capability"`
	EvidenceClass   []string         `json:"evidence_class"`
	ClaimClass      string           `json:"claim_class"`
	CheckClass      string           `json:"check_class"`
	Cataloged       bool             `json:"cataloged"`
	Indexed         bool             `json:"indexed"`
	RunnerWired     bool             `json:"runner_wired"`
	PackageContract *PackageContract `json:"package_contract"`
	ExternalIDs     *ExternalIDs     `json:"external_ids,omitempty"`
	Pointers        Pointers         `json:"pointers"`
}

type Registry struct {
	Schema               string            `json:"schema"`
	Project              string            `json:"project"`
	SourceRevision       string            `json:"source_revision"`
	StatusVocabulary     map[string]string `json:"status_vocabulary"`
	CapabilityVocabulary map[string]string `json:"capability_vocabulary"`
	Summary              Summary           `json:"summary"`
	ReferenceFiles       []string          `json:"reference_files"`
	OrphanPackages       []string          `json:"orphan_packages"`
	DuplicateAudit       DuplicateAudit    `json:"duplicate_audit"`
	Entries              []Entry           `json:"entries"`
}

// Load reads a committed registry and verifies its internal counts and
// orphan/status partition. It deliberately does not inspect or execute the
// package entrypoints listed in the file.
func Load(path string) (Registry, error) {
	if strings.TrimSpace(path) == "" {
		return Registry{}, errors.New("reproduction registry path is required")
	}
	file, err := os.Open(filepath.Clean(path))
	if err != nil {
		return Registry{}, fmt.Errorf("open reproduction registry: %w", err)
	}
	defer file.Close()
	decoder := json.NewDecoder(io.LimitReader(file, MaxFileBytes+1))
	decoder.DisallowUnknownFields()
	var registry Registry
	if err := decoder.Decode(&registry); err != nil {
		return Registry{}, fmt.Errorf("decode reproduction registry: %w", err)
	}
	var trailing any
	if err := decoder.Decode(&trailing); err != io.EOF {
		if err == nil {
			return Registry{}, errors.New("reproduction registry contains trailing JSON")
		}
		return Registry{}, fmt.Errorf("read reproduction registry trailer: %w", err)
	}
	if err := registry.Validate(); err != nil {
		return Registry{}, err
	}
	return registry, nil
}

func (r Registry) Validate() error {
	if r.Schema != Schema {
		return fmt.Errorf("reproduction registry: unsupported schema %q", r.Schema)
	}
	if strings.TrimSpace(r.Project) == "" || strings.TrimSpace(r.SourceRevision) == "" {
		return errors.New("reproduction registry: project and source revision are required")
	}
	if len(r.Entries) == 0 {
		return errors.New("reproduction registry: entries are required")
	}
	counts := Summary{}
	seen := make(map[string]struct{}, len(r.Entries))
	orphans := make([]string, 0)
	for _, entry := range r.Entries {
		if strings.TrimSpace(entry.ID) == "" || strings.TrimSpace(entry.Title) == "" || strings.TrimSpace(entry.Path) == "" {
			return errors.New("reproduction registry: each entry needs id, title, and path")
		}
		switch entry.ClaimClass {
		case "lean_kernel_checked", "bounded_computation":
		default:
			return fmt.Errorf("reproduction registry: entry %q has unsupported claim class %q", entry.ID, entry.ClaimClass)
		}
		switch entry.CheckClass {
		case "independently_recomputed", "historical_saved_receipt", "recorded_not_checked":
		default:
			return fmt.Errorf("reproduction registry: entry %q has unsupported check class %q", entry.ID, entry.CheckClass)
		}
		if _, ok := seen[entry.ID]; ok {
			return fmt.Errorf("reproduction registry: duplicate entry %q", entry.ID)
		}
		seen[entry.ID] = struct{}{}
		normalizedPath := filepath.ToSlash(entry.Path)
		if !strings.HasPrefix(normalizedPath, "reproduction/") || strings.Contains(normalizedPath, "../") {
			return fmt.Errorf("reproduction registry: entry %q has unsafe path %q", entry.ID, entry.Path)
		}
		switch entry.Status {
		case "runnable":
			counts.Runnable++
		case "documented":
			counts.Documented++
		case "orphaned":
			counts.Orphaned++
			orphans = append(orphans, entry.ID)
		default:
			return fmt.Errorf("reproduction registry: entry %q has unsupported status %q", entry.ID, entry.Status)
		}
		switch entry.Capability {
		case "top-level-check", "package-replay", "explain-only", "archive-candidate":
		default:
			return fmt.Errorf("reproduction registry: entry %q has unsupported capability %q", entry.ID, entry.Capability)
		}
		counts.Packages++
		if entry.Cataloged {
			counts.Cataloged++
		}
		if entry.Indexed {
			counts.Indexed++
		}
		if entry.RunnerWired {
			counts.RunnerWired++
		}
		if entry.PackageContract != nil {
			counts.PackageManifests++
			if !entry.PackageContract.IDMatchesDirectory {
				counts.PackageManifestIDMismatches++
			}
			if entry.PackageContract.Schema != "mathcase-package-v1" || entry.PackageContract.DirectoryID != entry.ID ||
				strings.TrimSpace(entry.PackageContract.ManifestPackageID) == "" || strings.TrimSpace(entry.PackageContract.Version) == "" ||
				!strings.HasPrefix(filepath.ToSlash(entry.PackageContract.Path), "reproduction/") || len(entry.PackageContract.SHA256) != 64 ||
				entry.PackageContract.InputCount < 1 || entry.PackageContract.OutputCount < 1 || len(entry.PackageContract.Checker.Command) == 0 {
				return fmt.Errorf("reproduction registry: entry %q has invalid package contract", entry.ID)
			}
			if entry.PackageContract.IDMatchesDirectory != (entry.PackageContract.ManifestPackageID == entry.ID) {
				return fmt.Errorf("reproduction registry: entry %q has inconsistent package ID binding", entry.ID)
			}
		}
		if entry.Pointers.Readme == nil || filepath.Base(filepath.FromSlash(*entry.Pointers.Readme)) != "README.md" {
			counts.PackagesWithoutRootReadme++
		}
		if len(entry.Pointers.Receipts) == 0 {
			counts.PackagesWithoutNativeReceipts++
			if len(entry.Pointers.Evidence) > 0 {
				counts.ReceiptlessWithEvidence++
			} else {
				counts.ReceiptlessWithoutEvidence++
			}
		}
	}
	if counts != r.Summary {
		return fmt.Errorf("reproduction registry: summary does not match entries: got %#v, recorded %#v", counts, r.Summary)
	}
	if len(orphans) != len(r.OrphanPackages) {
		return fmt.Errorf("reproduction registry: orphan list count %d does not match entries %d", len(r.OrphanPackages), len(orphans))
	}
	for i, id := range orphans {
		if r.OrphanPackages[i] != id {
			return fmt.Errorf("reproduction registry: orphan list differs at index %d", i)
		}
	}
	if r.DuplicateAudit.HashGroups < 0 || r.DuplicateAudit.ParticipatingFiles < 0 || r.DuplicateAudit.ExtraFiles < 0 {
		return errors.New("reproduction registry: duplicate audit counts cannot be negative")
	}
	return nil
}
