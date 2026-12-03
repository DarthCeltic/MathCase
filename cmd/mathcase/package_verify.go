package main

import (
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"strings"
	"time"

	"github.com/DarthCeltic/MathCase/internal/evidencepkg"
)

func runPackageVerify(args []string, stdout, stderr io.Writer) int {
	flags := flag.NewFlagSet("verify", flag.ContinueOnError)
	flags.SetOutput(stderr)
	runChecker := flags.Bool("run-checker", false, "run the package's recorded checker after verifying bound files")
	timeout := flags.Duration("timeout", 30*time.Second, "maximum checker runtime when --run-checker is set")
	orderedArgs, err := reorderVerifyArgs(args)
	if err != nil {
		fmt.Fprintln(stderr, err)
		return 2
	}
	if err := flags.Parse(orderedArgs); err != nil {
		if errors.Is(err, flag.ErrHelp) {
			return 0
		}
		return 2
	}
	if flags.NArg() != 1 || strings.TrimSpace(flags.Arg(0)) == "" || *timeout <= 0 || *timeout > 10*time.Minute {
		fmt.Fprintln(stderr, "verify requires PACKAGE_DIR (or mathcase-package.json), accepts --run-checker, and limits --timeout to 1ns..10m")
		return 2
	}
	result, err := evidencepkg.Verify(flags.Arg(0), evidencepkg.Options{RunChecker: *runChecker, Timeout: *timeout})
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: verify package: %v\n", err)
		return 1
	}
	encoder := json.NewEncoder(stdout)
	encoder.SetIndent("", "  ")
	if err := encoder.Encode(result); err != nil {
		fmt.Fprintf(stderr, "mathcase: write package verification: %v\n", err)
		return 2
	}
	return 0
}

// Go's flag package stops parsing at the first positional argument. Keep the
// copy-paste-friendly `verify PACKAGE --run-checker` form equivalent to the
// conventional `verify --run-checker PACKAGE` form.
func reorderVerifyArgs(args []string) ([]string, error) {
	flags := make([]string, 0, len(args))
	positionals := make([]string, 0, 1)
	for index := 0; index < len(args); index++ {
		arg := args[index]
		switch {
		case arg == "--run-checker" || arg == "-run-checker" || arg == "--help" || arg == "-h":
			flags = append(flags, arg)
		case arg == "--timeout" || arg == "-timeout":
			if index+1 >= len(args) {
				return nil, fmt.Errorf("%s requires a duration", arg)
			}
			flags = append(flags, arg, args[index+1])
			index++
		case strings.HasPrefix(arg, "--timeout=") || strings.HasPrefix(arg, "-timeout="):
			flags = append(flags, arg)
		case strings.HasPrefix(arg, "-"):
			flags = append(flags, arg)
		default:
			positionals = append(positionals, arg)
		}
	}
	return append(flags, positionals...), nil
}
