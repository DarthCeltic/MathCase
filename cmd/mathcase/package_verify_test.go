package main

import (
	"bytes"
	"encoding/json"
	"strings"
	"testing"
)

func TestPackageVerifyCommandSupportsBothFlagOrders(t *testing.T) {
	for _, args := range [][]string{
		{"verify", "testdata/package-v1"},
		{"verify", "--run-checker", "testdata/package-v1"},
		{"verify", "testdata/package-v1", "--run-checker"},
	} {
		var stdout, stderr bytes.Buffer
		if code := run(args, &stdout, &stderr); code != 0 {
			t.Fatalf("run(%v) = %d, stderr %q", args, code, stderr.String())
		}
		var result struct {
			Status  string `json:"status"`
			Checker struct {
				Status string `json:"status"`
			} `json:"checker"`
		}
		if err := json.Unmarshal(stdout.Bytes(), &result); err != nil {
			t.Fatalf("run(%v) output %q: %v", args, stdout.String(), err)
		}
		want := "PASS_INTEGRITY"
		if strings.Contains(strings.Join(args, " "), "run-checker") {
			want = "PASS"
			if result.Checker.Status != "PASS" {
				t.Fatalf("run(%v) checker status = %q, want PASS", args, result.Checker.Status)
			}
		}
		if result.Status != want {
			t.Fatalf("run(%v) status = %q, want %q", args, result.Status, want)
		}
	}
}
