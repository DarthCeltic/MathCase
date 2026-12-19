//go:build windows

package main

import (
	"fmt"
	"path/filepath"
	"strings"
	"syscall"
	"unsafe"
)

var (
	evidenceCreateFileW               = syscall.NewLazyDLL("kernel32.dll").NewProc("CreateFileW")
	evidenceGetFinalPathNameByHandleW = syscall.NewLazyDLL("kernel32.dll").NewProc("GetFinalPathNameByHandleW")
)

const (
	evidenceFileShareRead           = 0x00000001
	evidenceFileShareWrite          = 0x00000002
	evidenceFileShareDelete         = 0x00000004
	evidenceOpenExisting            = 3
	evidenceFileFlagBackupSemantics = 0x02000000
)

func canonicalEvidencePath(path string) (string, error) {
	absolute, err := filepath.Abs(path)
	if err != nil {
		return "", err
	}
	pathPointer, err := syscall.UTF16PtrFromString(absolute)
	if err != nil {
		return "", err
	}
	handleValue, _, callErr := evidenceCreateFileW.Call(
		uintptr(unsafe.Pointer(pathPointer)),
		0,
		evidenceFileShareRead|evidenceFileShareWrite|evidenceFileShareDelete,
		0,
		evidenceOpenExisting,
		evidenceFileFlagBackupSemantics,
		0,
	)
	if handleValue == ^uintptr(0) {
		return "", fmt.Errorf("open path for final-path resolution: %w", callErr)
	}
	handle := syscall.Handle(handleValue)
	defer syscall.CloseHandle(handle)

	buffer := make([]uint16, 32768)
	length, _, callErr := evidenceGetFinalPathNameByHandleW.Call(
		uintptr(handle),
		uintptr(unsafe.Pointer(&buffer[0])),
		uintptr(len(buffer)),
		0,
	)
	if length == 0 {
		return "", fmt.Errorf("query final path for evidence handle: %w", callErr)
	}
	if length >= uintptr(len(buffer)) {
		return "", fmt.Errorf("resolved evidence path exceeds the Windows path limit")
	}
	resolved := syscall.UTF16ToString(buffer[:length])
	switch {
	case strings.HasPrefix(resolved, `\\?\UNC\`):
		resolved = `\\` + resolved[8:]
	case strings.HasPrefix(resolved, `\\?\`):
		resolved = resolved[4:]
	}
	return filepath.Clean(resolved), nil
}
