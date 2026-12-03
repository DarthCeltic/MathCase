package evidencepkg

import (
	"errors"
	"fmt"
	"io/fs"
	"os"
	"path/filepath"
	"sort"
	"strings"
)

// PackageIndexSchema is the read-only discovery format for portable evidence
// packages. It deliberately describes recorded checker commands; it never
// executes them.
const PackageIndexSchema = "mathcase-package-index-v1"

// LoadedManifest is a validated manifest together with the exact bytes used
// to identify it. The package root is local-only and must not be serialized
// into a public index.
type LoadedManifest struct {
	Manifest       Manifest
	ManifestPath   string
	PackageRoot    string
	ManifestSHA256 string
}

// PackageIndex is deterministic and safe to generate from a clean checkout.
// Every entry has passed the same integrity verifier used by `mathcase verify`.
type PackageIndex struct {
	Schema   string          `json:"schema"`
	Packages []PackageRecord `json:"packages"`
}

// PackageRecord exposes the package's claim and replay boundary without
// implying that its recorded checker has just run.
type PackageRecord struct {
	PackageID       string        `json:"package_id"`
	Version         string        `json:"version"`
	Statement       string        `json:"statement"`
	ClaimScope      string        `json:"claim_scope"`
	EvidenceClass   string        `json:"evidence_class"`
	PackagePath     string        `json:"package_path"`
	ManifestPath    string        `json:"manifest_path"`
	ManifestSHA256  string        `json:"manifest_sha256"`
	IntegrityStatus string        `json:"integrity_status"`
	ExecutionMode   string        `json:"execution_mode"`
	Checker         Checker       `json:"checker"`
	Inputs          []FileBinding `json:"inputs"`
	Outputs         []FileBinding `json:"outputs"`
}

// LoadManifest reads and validates one manifest without executing its checker.
// Call Verify when the bound input/output bytes must also be checked.
func LoadManifest(packagePath string) (LoadedManifest, error) {
	manifestPath, root, err := resolveManifest(packagePath)
	if err != nil {
		return LoadedManifest{}, err
	}
	manifestBytes, err := readBoundFile(manifestPath, maxManifestBytes)
	if err != nil {
		return LoadedManifest{}, fmt.Errorf("read package manifest: %w", err)
	}
	var manifest Manifest
	if err := decodeStrict(manifestBytes, &manifest); err != nil {
		return LoadedManifest{}, fmt.Errorf("decode package manifest: %w", err)
	}
	if err := validateManifest(manifest); err != nil {
		return LoadedManifest{}, err
	}
	return LoadedManifest{
		Manifest:       manifest,
		ManifestPath:   manifestPath,
		PackageRoot:    root,
		ManifestSHA256: digest(manifestBytes),
	}, nil
}

// Discover walks root for package manifests, verifies every bound file, and
// returns records sorted by package ID and package path. It skips only common
// generated/dependency directories so a repository checkout remains cheap.
func Discover(root string) (PackageIndex, error) {
	rootAbs, err := filepath.Abs(root)
	if err != nil {
		return PackageIndex{}, fmt.Errorf("resolve package index root: %w", err)
	}
	info, err := os.Stat(rootAbs)
	if err != nil {
		return PackageIndex{}, fmt.Errorf("inspect package index root: %w", err)
	}
	if !info.IsDir() {
		return PackageIndex{}, errors.New("package index root must be a directory")
	}

	entries := make([]PackageRecord, 0)
	seenIDs := make(map[string]string)
	err = filepath.WalkDir(rootAbs, func(path string, entry fs.DirEntry, walkErr error) error {
		if walkErr != nil {
			return walkErr
		}
		if entry.IsDir() {
			if path != rootAbs && skippedDiscoveryDir(entry.Name()) {
				return fs.SkipDir
			}
			return nil
		}
		if entry.Name() != "mathcase-package.json" {
			return nil
		}
		loaded, err := LoadManifest(path)
		if err != nil {
			return fmt.Errorf("load %s: %w", path, err)
		}
		verification, err := Verify(path, Options{})
		if err != nil {
			return fmt.Errorf("verify %s: %w", path, err)
		}
		packagePath, err := filepath.Rel(rootAbs, loaded.PackageRoot)
		if err != nil {
			return fmt.Errorf("relativize package %s: %w", path, err)
		}
		manifestRel, err := filepath.Rel(rootAbs, path)
		if err != nil {
			return fmt.Errorf("relativize manifest %s: %w", path, err)
		}
		packagePath = filepath.ToSlash(packagePath)
		manifestRel = filepath.ToSlash(manifestRel)
		if packagePath == "." || manifestRel == "mathcase-package.json" {
			return errors.New("package manifest must be below the discovery root")
		}
		if previous, exists := seenIDs[loaded.Manifest.PackageID]; exists {
			return fmt.Errorf("duplicate package_id %q at %s and %s", loaded.Manifest.PackageID, previous, packagePath)
		}
		seenIDs[loaded.Manifest.PackageID] = packagePath
		entries = append(entries, PackageRecord{
			PackageID:       loaded.Manifest.PackageID,
			Version:         loaded.Manifest.Version,
			Statement:       loaded.Manifest.Statement,
			ClaimScope:      loaded.Manifest.ClaimScope,
			EvidenceClass:   loaded.Manifest.EvidenceClass,
			PackagePath:     packagePath,
			ManifestPath:    manifestRel,
			ManifestSHA256:  loaded.ManifestSHA256,
			IntegrityStatus: verification.Status,
			ExecutionMode:   "EXPLICIT_OPT_IN_RECORDED_CHECKER",
			Checker:         loaded.Manifest.Checker,
			Inputs:          append([]FileBinding(nil), loaded.Manifest.Inputs...),
			Outputs:         append([]FileBinding(nil), loaded.Manifest.Outputs...),
		})
		return nil
	})
	if err != nil {
		return PackageIndex{}, err
	}
	sort.Slice(entries, func(i, j int) bool {
		if entries[i].PackageID != entries[j].PackageID {
			return entries[i].PackageID < entries[j].PackageID
		}
		return entries[i].PackagePath < entries[j].PackagePath
	})
	return PackageIndex{Schema: PackageIndexSchema, Packages: entries}, nil
}

func skippedDiscoveryDir(name string) bool {
	switch strings.ToLower(name) {
	case ".git", ".lake", "node_modules", ".venv", "venv", "__pycache__", "testdata", "tests", "fixtures":
		return true
	default:
		return false
	}
}
