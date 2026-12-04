package main

import (
	"bytes"
	"crypto/sha256"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"os"
	"strings"

	"github.com/DarthCeltic/MathCase/internal/evidencepkg"
)

func runPackageIndex(args []string, stdout, stderr io.Writer) int {
	flags := flag.NewFlagSet("package-index", flag.ContinueOnError)
	flags.SetOutput(stderr)
	root := flags.String("root", ".", "repository or evidence root to search recursively")
	output := flags.String("output", "", "write the canonical index to FILE instead of stdout")
	check := flags.String("check", "", "verify FILE already contains the canonical index")
	if err := flags.Parse(args); err != nil {
		if errors.Is(err, flag.ErrHelp) {
			return 0
		}
		return 2
	}
	if flags.NArg() != 0 || strings.TrimSpace(*root) == "" {
		fmt.Fprintln(stderr, "package-index accepts --root DIRECTORY, optional --output FILE or --check FILE, and no positional arguments")
		return 2
	}
	if strings.TrimSpace(*output) != "" && strings.TrimSpace(*check) != "" {
		fmt.Fprintln(stderr, "package-index accepts --output or --check, not both")
		return 2
	}
	index, err := evidencepkg.Discover(*root)
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: discover packages: %v\n", err)
		return 1
	}
	encoded, err := json.MarshalIndent(index, "", "  ")
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: encode package index: %v\n", err)
		return 2
	}
	encoded = append(encoded, '\n')
	if strings.TrimSpace(*check) != "" {
		actual, err := os.ReadFile(*check)
		if err != nil {
			fmt.Fprintf(stderr, "mathcase: read package index for check: %v\n", err)
			return 1
		}
		if !bytes.Equal(actual, encoded) {
			want := sha256.Sum256(encoded)
			got := sha256.Sum256(actual)
			fmt.Fprintf(stderr, "mathcase: package index differs: got %x, want %x\n", got, want)
			return 1
		}
		fmt.Fprintf(stdout, "PASS_PACKAGE_INDEX %d packages sha256=%x\n", len(index.Packages), sha256.Sum256(encoded))
		return 0
	}
	if strings.TrimSpace(*output) != "" {
		if err := os.WriteFile(*output, encoded, 0o644); err != nil {
			fmt.Fprintf(stderr, "mathcase: write package index: %v\n", err)
			return 2
		}
		return 0
	}
	if _, err := stdout.Write(encoded); err != nil {
		fmt.Fprintf(stderr, "mathcase: write package index: %v\n", err)
		return 2
	}
	return 0
}
