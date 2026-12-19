// Command m7tasksetcheck reopens and validates the local, frozen M7 calibration
// task set, answer keys, qualification receipts, and protocol-freeze hashes.
// It performs no Lean execution and never dispatches provider calls.
package main

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io/fs"
	"os"
	"path/filepath"

	"github.com/DarthCeltic/MathCase/internal/domain"
	"github.com/DarthCeltic/MathCase/internal/expositor"
)

type freeze struct {
	Status                string `json:"status"`
	DispatchAuthorization struct {
		Enabled bool `json:"enabled"`
	} `json:"dispatch_authorization"`
	Protocol struct {
		TaskSetPath            string `json:"task_set_path"`
		TaskSetFileSHA256      string `json:"task_set_file_sha256"`
		TaskSetCanonicalSHA256 string `json:"task_set_canonical_sha256"`
		AnswerKeyCheckPath     string `json:"answer_key_check_path"`
		AnswerKeyCheckSHA256   string `json:"answer_key_check_sha256"`
	} `json:"protocol"`
	ActualCalls                 int   `json:"actual_calls"`
	ActualProviderSpendMicrousd int64 `json:"actual_provider_spend_microusd"`
}

func main() {
	root := "data/local/verification/m7-prime-sqrt2-bachelor-calibration-r1"
	if len(os.Args) == 2 {
		root = os.Args[1]
	} else if len(os.Args) > 2 {
		fail(errors.New("usage: m7tasksetcheck [calibration-directory]"))
	}
	taskPath := filepath.Join(root, "task-set.json")
	taskBytes, err := os.ReadFile(taskPath)
	fail(err)
	var taskSet domain.M7StudentTaskSetV1
	fail(json.Unmarshal(taskBytes, &taskSet))
	digest, err := taskSet.Digest()
	fail(err)
	fail(expositor.ValidateM7StudentTaskSetSources(os.DirFS(root), taskSet))
	freezeBytes, err := os.ReadFile(filepath.Join(root, "protocol-freeze.json"))
	fail(err)
	var frozen freeze
	fail(json.Unmarshal(freezeBytes, &frozen))
	if frozen.Status != "FROZEN_NOT_DISPATCHED_OWNER_AUTHORIZATION_REQUIRED" || frozen.DispatchAuthorization.Enabled ||
		frozen.ActualCalls != 0 || frozen.ActualProviderSpendMicrousd != 0 {
		fail(errors.New("task set checker: protocol freeze does not preserve the no-dispatch, zero-spend hold"))
	}
	if frozen.Protocol.TaskSetPath != "task-set.json" || frozen.Protocol.TaskSetCanonicalSHA256 != digest ||
		frozen.Protocol.TaskSetFileSHA256 != sha256Hex(taskBytes) {
		fail(fmt.Errorf("task set checker: task-set digest does not match the local freeze (canonical=%s, file=%s)", digest, sha256Hex(taskBytes)))
	}
	checkBytes, err := fs.ReadFile(os.DirFS(root), frozen.Protocol.AnswerKeyCheckPath)
	fail(err)
	if frozen.Protocol.AnswerKeyCheckSHA256 != sha256Hex(checkBytes) || frozen.Protocol.AnswerKeyCheckPath != taskSet.AnswerKeyCheckPath {
		fail(errors.New("task set checker: answer-key check record does not match the local freeze"))
	}
	fmt.Printf("TASK_SET_SOURCE_AND_KEY_RECEIPTS=PASS\nTASK_SET_FILE_SHA256=%s\nTASK_SET_CANONICAL_SHA256=%s\nANSWER_KEY_CHECK_SHA256=%s\nLEARNER_CALLS=0\nPROVIDER_SPEND_MICROUSD=0\n", sha256Hex(taskBytes), digest, sha256Hex(checkBytes))
}

func sha256Hex(value []byte) string {
	digest := sha256.Sum256(value)
	return hex.EncodeToString(digest[:])
}

func fail(err error) {
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
