package main

import (
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"strings"

	"github.com/DarthCeltic/MathCase/internal/reproregistry"
)

type reproductionRegistryOutput struct {
	Schema         string                       `json:"schema"`
	Status         string                       `json:"status"`
	SourceRevision string                       `json:"source_revision"`
	Summary        reproregistry.Summary        `json:"summary"`
	OrphanPackages []string                     `json:"orphan_packages"`
	DuplicateAudit reproductionDuplicateSummary `json:"duplicate_audit"`
}

type reproductionDuplicateSummary struct {
	HashGroups         int `json:"hash_groups"`
	ParticipatingFiles int `json:"participating_files"`
	ExtraFiles         int `json:"extra_files"`
}

func runReproductionRegistryValidate(args []string, stdout, stderr io.Writer) int {
	flags := flag.NewFlagSet("registry-validate", flag.ContinueOnError)
	flags.SetOutput(stderr)
	path := flags.String("registry", "reproduction/CASE_REGISTRY.json", "committed MathCase reproduction registry")
	if err := flags.Parse(args); err != nil {
		if errors.Is(err, flag.ErrHelp) {
			return 0
		}
		return 2
	}
	if flags.NArg() != 0 || strings.TrimSpace(*path) == "" {
		fmt.Fprintln(stderr, "registry-validate accepts --registry FILE and no positional arguments")
		return 2
	}
	registry, err := reproregistry.Load(*path)
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: validate reproduction registry: %v\n", err)
		return 2
	}
	encoded, err := json.Marshal(reproductionRegistryOutput{
		Schema: registry.Schema, Status: "VALIDATED", SourceRevision: registry.SourceRevision,
		Summary: registry.Summary, OrphanPackages: registry.OrphanPackages,
		DuplicateAudit: reproductionDuplicateSummary{
			HashGroups:         registry.DuplicateAudit.HashGroups,
			ParticipatingFiles: registry.DuplicateAudit.ParticipatingFiles,
			ExtraFiles:         registry.DuplicateAudit.ExtraFiles,
		},
	})
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: encode reproduction registry result: %v\n", err)
		return 2
	}
	if _, err := stdout.Write(append(encoded, '\n')); err != nil {
		fmt.Fprintf(stderr, "mathcase: write reproduction registry result: %v\n", err)
		return 2
	}
	return 0
}
