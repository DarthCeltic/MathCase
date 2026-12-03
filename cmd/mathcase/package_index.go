package main

import (
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"strings"

	"github.com/DarthCeltic/MathCase/internal/evidencepkg"
)

func runPackageIndex(args []string, stdout, stderr io.Writer) int {
	flags := flag.NewFlagSet("package-index", flag.ContinueOnError)
	flags.SetOutput(stderr)
	root := flags.String("root", ".", "repository or evidence root to search recursively")
	if err := flags.Parse(args); err != nil {
		if errors.Is(err, flag.ErrHelp) {
			return 0
		}
		return 2
	}
	if flags.NArg() != 0 || strings.TrimSpace(*root) == "" {
		fmt.Fprintln(stderr, "package-index accepts --root DIRECTORY and no positional arguments")
		return 2
	}
	index, err := evidencepkg.Discover(*root)
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: discover packages: %v\n", err)
		return 1
	}
	encoder := json.NewEncoder(stdout)
	encoder.SetIndent("", "  ")
	if err := encoder.Encode(index); err != nil {
		fmt.Fprintf(stderr, "mathcase: write package index: %v\n", err)
		return 2
	}
	return 0
}
