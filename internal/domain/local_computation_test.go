package domain

import (
	"strings"
	"testing"
)

func TestLocalComputationSpecUsesCanonicalBoundedIntegers(t *testing.T) {
	valid := LocalComputationSpec{
		ToolID: LocalComputationTwoCongruenceToolID,
		Inputs: map[string]string{"residue1": "1", "modulus1": "6", "residue2": "4", "modulus2": "9"},
	}
	if err := valid.Validate(); err != nil {
		t.Fatalf("valid two-congruence spec rejected: %v", err)
	}
	tests := []struct {
		name   string
		mutate func(*LocalComputationSpec)
	}{
		{name: "zero modulus", mutate: func(spec *LocalComputationSpec) { spec.Inputs["modulus1"] = "0" }},
		{name: "negative modulus", mutate: func(spec *LocalComputationSpec) { spec.Inputs["modulus2"] = "-9" }},
		{name: "leading zero", mutate: func(spec *LocalComputationSpec) { spec.Inputs["residue1"] = "01" }},
		{name: "negative zero", mutate: func(spec *LocalComputationSpec) { spec.Inputs["residue2"] = "-0" }},
		{name: "extra input", mutate: func(spec *LocalComputationSpec) { spec.Inputs["unbounded"] = "1" }},
		{name: "missing input", mutate: func(spec *LocalComputationSpec) { delete(spec.Inputs, "residue2") }},
		{name: "unsupported tool", mutate: func(spec *LocalComputationSpec) { spec.ToolID = "provider-solver" }},
	}
	for _, test := range tests {
		t.Run(test.name, func(t *testing.T) {
			candidate := LocalComputationSpec{ToolID: valid.ToolID, Inputs: make(map[string]string, len(valid.Inputs))}
			for key, value := range valid.Inputs {
				candidate.Inputs[key] = value
			}
			test.mutate(&candidate)
			if err := candidate.Validate(); err == nil {
				t.Fatal("invalid M0 arithmetic spec was accepted")
			}
		})
	}
}

func TestLocalFractionSpecAdmitsInputsWithoutClaimingTheirTruth(t *testing.T) {
	for _, inputs := range []map[string]string{
		{"n": "7", "x": "2", "y": "21", "z": "42"},
		{"n": "40", "x": "20", "y": "30", "z": "60"},
		{"n": "7", "x": "2", "y": "21", "z": "43"}, // A false equality is a valid question, not a checked answer.
		{"n": strings.Repeat("9", 80), "x": "1", "y": "2", "z": "3"},
	} {
		spec := LocalComputationSpec{ToolID: LocalComputationFractionIdentityToolID, Inputs: inputs}
		if err := spec.Validate(); err != nil {
			t.Fatalf("valid question rejected: %v", err)
		}
	}
}
func TestLocalFractionSpecRejectsUnsupportedShapeAndBoundary(t *testing.T) {
	for name, mutate := range map[string]func(map[string]string){
		"zero":         func(m map[string]string) { m["x"] = "0" },
		"negative":     func(m map[string]string) { m["x"] = "-2" },
		"decimal":      func(m map[string]string) { m["n"] = "7.0" },
		"fraction":     func(m map[string]string) { m["n"] = "7/1" },
		"leading-zero": func(m map[string]string) { m["n"] = "07" },
		"past-limit":   func(m map[string]string) { m["n"] = strings.Repeat("9", 81) },
		"too-small-n":  func(m map[string]string) { m["n"] = "1" },
		"duplicate":    func(m map[string]string) { m["y"] = "2" },
		"unordered":    func(m map[string]string) { m["x"] = "42" },
		"missing":      func(m map[string]string) { delete(m, "z") },
		"extra":        func(m map[string]string) { m["command"] = "run" },
	} {
		t.Run(name, func(t *testing.T) {
			inputs := map[string]string{"n": "7", "x": "2", "y": "21", "z": "42"}
			mutate(inputs)
			if err := (LocalComputationSpec{ToolID: LocalComputationFractionIdentityToolID, Inputs: inputs}).Validate(); err == nil {
				t.Fatal("invalid fraction input admitted")
			}
		})
	}
}
