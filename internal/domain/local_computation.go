package domain

import (
	"errors"
	"fmt"
	"math/big"
	"regexp"
)

const (
	LocalComputationTwoCongruenceToolID        = "two-congruence"
	LocalComputationFractionIdentityToolID     = "egyptian-fraction-identity"
	LocalComputationFractionIdentityInputLimit = 80
	LocalComputationTwoCongruenceToolVersion   = "v1"
	LocalComputationTwoCongruenceInputLimit    = 100
)

var localComputationIntegerPattern = regexp.MustCompile(`^-?(0|[1-9][0-9]*)$`)
var localComputationNaturalPattern = regexp.MustCompile(`^(0|[1-9][0-9]*)$`)

// LocalComputationSpec binds a finite arithmetic tool to the exact inputs in
// the admitted M0 problem. Editing inputs requires a new case identity.
type LocalComputationSpec struct {
	ToolID string            `json:"tool_id"`
	Inputs map[string]string `json:"inputs"`
}

func (spec LocalComputationSpec) Validate() error {
	if spec.ToolID == LocalComputationFractionIdentityToolID {
		return spec.validateFractionIdentityInputs()
	}
	if spec.ToolID != LocalComputationTwoCongruenceToolID {
		return fmt.Errorf("local computation: unsupported tool %q", spec.ToolID)
	}
	if len(spec.Inputs) != 4 {
		return errors.New("local computation: two-congruence inputs require exactly two residues and two moduli")
	}
	for _, key := range []string{"residue1", "residue2"} {
		value := spec.Inputs[key]
		if !localComputationIntegerPattern.MatchString(value) || digitCount(value) > LocalComputationTwoCongruenceInputLimit {
			return fmt.Errorf("local computation: %s must be a canonical signed integer of at most %d digits", key, LocalComputationTwoCongruenceInputLimit)
		}
		parsed, ok := new(big.Int).SetString(value, 10)
		if !ok || parsed.String() != value {
			return fmt.Errorf("local computation: %s is not a decimal integer", key)
		}
	}
	for _, key := range []string{"modulus1", "modulus2"} {
		value := spec.Inputs[key]
		if !localComputationNaturalPattern.MatchString(value) || digitCount(value) > LocalComputationTwoCongruenceInputLimit {
			return fmt.Errorf("local computation: %s must be a canonical positive integer of at most %d digits", key, LocalComputationTwoCongruenceInputLimit)
		}
		modulus, ok := new(big.Int).SetString(value, 10)
		if !ok || modulus.Sign() <= 0 {
			return fmt.Errorf("local computation: %s must be greater than zero", key)
		}
	}
	for key := range spec.Inputs {
		if key != "residue1" && key != "modulus1" && key != "residue2" && key != "modulus2" {
			return fmt.Errorf("local computation: unsupported input %q", key)
		}
	}
	return nil
}

func digitCount(value string) int {
	if len(value) > 0 && value[0] == '-' {
		return len(value) - 1
	}
	return len(value)
}

// validateFractionIdentityInputs admits an exact supplied identity, not a proof
// that it is true. The registered fraction checker must still check the equality.
// Route and caller identity are separate from these canonical shared inputs.
func (spec LocalComputationSpec) validateFractionIdentityInputs() error {
	if len(spec.Inputs) != 4 {
		return errors.New("local computation: fraction identity requires n, x, y and z")
	}
	values := make(map[string]*big.Int, 4)
	for _, key := range []string{"n", "x", "y", "z"} {
		text := spec.Inputs[key]
		if !localComputationNaturalPattern.MatchString(text) || len(text) > LocalComputationFractionIdentityInputLimit {
			return fmt.Errorf("local computation: %s must be a positive canonical integer of at most 80 digits", key)
		}
		number, ok := new(big.Int).SetString(text, 10)
		if !ok || number.Sign() <= 0 || number.String() != text {
			return fmt.Errorf("local computation: %s must be positive", key)
		}
		values[key] = number
	}
	if values["n"].Cmp(big.NewInt(2)) < 0 {
		return errors.New("local computation: fraction identity requires n at least 2")
	}
	if values["x"].Cmp(values["y"]) >= 0 || values["y"].Cmp(values["z"]) >= 0 {
		return errors.New("local computation: fraction identity requires distinct ordered denominators x < y < z")
	}
	return nil
}
