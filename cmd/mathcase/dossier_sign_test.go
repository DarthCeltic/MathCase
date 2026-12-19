package main

import (
	"bytes"
	"context"
	"crypto/ed25519"
	"crypto/rand"
	"encoding/base64"
	"encoding/json"
	"os"
	"path/filepath"
	"strings"
	"testing"

	"github.com/DarthCeltic/MathCase/internal/persistence"
)

// signFixture holds test-only keys generated in memory and written under the
// test's own temporary directory. Nothing here is kept after the test ends.
type signFixture struct {
	storeRoot, caseID, digest string
	keyPath, keyringPath      string
	privateKey                ed25519.PrivateKey
}

func writeJSONFileForSignTest(t *testing.T, name string, value any) string {
	t.Helper()
	encoded, err := json.Marshal(value)
	if err != nil {
		t.Fatal(err)
	}
	path := filepath.Join(t.TempDir(), name)
	if err := os.WriteFile(path, encoded, 0o600); err != nil {
		t.Fatal(err)
	}
	return path
}

func newSignFixture(t *testing.T) signFixture {
	t.Helper()
	publicKey, privateKey, err := ed25519.GenerateKey(rand.Reader)
	if err != nil {
		t.Fatal(err)
	}
	storeRoot := filepath.Join(t.TempDir(), "store")
	store, err := persistence.NewDossierStore(storeRoot)
	if err != nil {
		t.Fatal(err)
	}
	receipt, err := store.Put(context.Background(), minimalDossierForCLI())
	if err != nil {
		t.Fatal(err)
	}
	return signFixture{
		storeRoot: storeRoot, caseID: receipt.CaseID, digest: receipt.ContentSHA256, privateKey: privateKey,
		keyPath:     writeSignerKeyForTest(t, privateKey),
		keyringPath: writeKeyringForSignTest(t, "reviewer-test", publicKey),
	}
}

func writeSignerKeyForTest(t *testing.T, key ed25519.PrivateKey) string {
	return writeJSONFileForSignTest(t, "signer-key.json", signerPrivateKeyFile{
		SchemaVersion: signerPrivateKeySchema, PrivateKeyBase64: base64.StdEncoding.EncodeToString(key),
	})
}

func writeKeyringForSignTest(t *testing.T, signerID string, publicKey ed25519.PublicKey) string {
	return writeJSONFileForSignTest(t, "trusted-signers.json", trustedSignerKeyringFile{
		SchemaVersion: "mathcase-trusted-signers-v1",
		Signers: []trustedSignerKeyFile{{
			SignerID: signerID, PublicKeyBase64: base64.StdEncoding.EncodeToString(publicKey),
		}},
	})
}

func (f signFixture) args(t *testing.T, extra ...string) []string {
	t.Helper()
	args := []string{
		"dossier-sign", "--store-root", f.storeRoot, "--case-id", f.caseID, "--dossier-sha256", f.digest,
		"--signer-id", "reviewer-test", "--private-key", f.keyPath, "--trusted-signers", f.keyringPath,
		"--evidence-root", filepath.Join(t.TempDir(), "missing-evidence"),
		"--lean-receipt-root", filepath.Join(t.TempDir(), "missing-lean-receipts"),
		"--catalog-snapshot", filepath.Join(t.TempDir(), "missing-catalog.json"),
		"--signed-at", "2026-12-17T10:00:00Z",
	}
	return append(args, extra...)
}

func (f signFixture) signatureFiles(t *testing.T) []string {
	t.Helper()
	files, err := filepath.Glob(filepath.Join(f.storeRoot, "cases", f.caseID, "*.sig.json"))
	if err != nil {
		t.Fatal(err)
	}
	return files
}

func requireSignRefusal(t *testing.T, f signFixture, args []string, code int, want string) {
	t.Helper()
	var stdout, stderr bytes.Buffer
	if got := run(args, &stdout, &stderr); got != code || stdout.Len() != 0 || !strings.Contains(stderr.String(), want) {
		t.Fatalf("dossier-sign exit=%d stdout=%q stderr=%q; want exit %d refusing with %q", got, stdout.String(), stderr.String(), code, want)
	}
	if strings.Contains(stderr.String(), base64.StdEncoding.EncodeToString(f.privateKey)) || strings.Contains(stderr.String(), base64.StdEncoding.EncodeToString(f.privateKey.Seed())) {
		t.Fatal("dossier-sign printed key material")
	}
	if files := f.signatureFiles(t); len(files) != 0 {
		t.Fatalf("refused signing left signature files: %v", files)
	}
}

func TestDossierSignRefusesAWrongKeyBeforeOpeningAnyEvidence(t *testing.T) {
	f := newSignFixture(t)
	_, otherKey, err := ed25519.GenerateKey(rand.Reader)
	if err != nil {
		t.Fatal(err)
	}
	args := f.args(t, "--private-key", writeSignerKeyForTest(t, otherKey))
	// The store root is also wrong: the key check must come first.
	args = append(args, "--store-root", filepath.Join(t.TempDir(), "no-such-store"))
	var stdout, stderr bytes.Buffer
	if code := run(args, &stdout, &stderr); code != 2 || stdout.Len() != 0 || !strings.Contains(stderr.String(), "does not match the trusted public key") {
		t.Fatalf("exit=%d stdout=%q stderr=%q; want wrong-key refusal before the store is opened", code, stdout.String(), stderr.String())
	}
}

func TestDossierSignRefusesAWrongSignerID(t *testing.T) {
	f := newSignFixture(t)
	args := f.args(t, "--signer-id", "someone-else")
	requireSignRefusal(t, f, args, 2, `no trusted Ed25519 key is registered for signer "someone-else"`)
}

func TestDossierSignRefusesAnUnreadyDossierAndWritesNoSignature(t *testing.T) {
	f := newSignFixture(t)
	requireSignRefusal(t, f, f.args(t), 2, "refuse to sign: dossier evidence does not reopen")
}

func TestDossierSignRefusesAChangedStoredDossier(t *testing.T) {
	f := newSignFixture(t)
	path := filepath.Join(f.storeRoot, "cases", f.caseID, f.digest+".json")
	original, err := os.ReadFile(path)
	if err != nil {
		t.Fatalf("locate stored dossier: %v", err)
	}
	changed := bytes.Replace(original, []byte("A draft statement."), []byte("A drafT statement."), 1)
	if bytes.Equal(original, changed) {
		t.Fatal("fixture field was not changed")
	}
	if err := os.WriteFile(path, changed, 0o600); err != nil {
		t.Fatal(err)
	}
	requireSignRefusal(t, f, f.args(t), 2, "load dossier to sign")
}

func TestDossierSignRefusesADigestThatNamesNoStoredDossier(t *testing.T) {
	f := newSignFixture(t)
	requireSignRefusal(t, f, f.args(t, "--dossier-sha256", strings.Repeat("a", 64)), 2, "load dossier to sign")
}

func TestDossierSignRefusesMalformedKeyFiles(t *testing.T) {
	f := newSignFixture(t)
	good := base64.StdEncoding.EncodeToString(f.privateKey)
	mismatched := append(ed25519.PrivateKey(nil), f.privateKey...)
	mismatched[40] ^= 0xff
	cases := []struct {
		name, body, want string
	}{
		{"wrong schema", `{"schema_version":"other","private_key_base64":"` + good + `"}`, "unsupported schema"},
		{"unknown field", `{"schema_version":"` + signerPrivateKeySchema + `","private_key_base64":"` + good + `","note":"x"}`, "signer private key file"},
		{"not base64", `{"schema_version":"` + signerPrivateKeySchema + `","private_key_base64":"@@@"}`, "not valid base64"},
		{"wrong length", `{"schema_version":"` + signerPrivateKeySchema + `","private_key_base64":"` + base64.StdEncoding.EncodeToString([]byte("short")) + `"}`, "expected 32 or 64 key bytes"},
		{"halves disagree", `{"schema_version":"` + signerPrivateKeySchema + `","private_key_base64":"` + base64.StdEncoding.EncodeToString(mismatched) + `"}`, "key halves do not match"},
	}
	for _, tc := range cases {
		path := filepath.Join(t.TempDir(), "key.json")
		if err := os.WriteFile(path, []byte(tc.body), 0o600); err != nil {
			t.Fatal(err)
		}
		t.Run(tc.name, func(t *testing.T) {
			requireSignRefusal(t, f, f.args(t, "--private-key", path), 2, tc.want)
		})
	}
}

func TestDossierSignAcceptsASeedOrAFullPrivateKey(t *testing.T) {
	_, key, err := ed25519.GenerateKey(rand.Reader)
	if err != nil {
		t.Fatal(err)
	}
	for name, raw := range map[string][]byte{"seed": key.Seed(), "full key": key} {
		path := filepath.Join(t.TempDir(), "key.json")
		body, _ := json.Marshal(signerPrivateKeyFile{SchemaVersion: signerPrivateKeySchema, PrivateKeyBase64: base64.StdEncoding.EncodeToString(raw)})
		if err := os.WriteFile(path, body, 0o600); err != nil {
			t.Fatal(err)
		}
		loaded, err := loadSignerPrivateKey(path)
		if err != nil || !loaded.Equal(key) {
			t.Fatalf("%s: loaded key = %v, err = %v; want the same key", name, loaded.Equal(key), err)
		}
	}
}

func TestDossierSignRequiresItsFlagsAndRejectsABadSigningTime(t *testing.T) {
	f := newSignFixture(t)
	var stdout, stderr bytes.Buffer
	if code := run([]string{"dossier-sign", "--store-root", f.storeRoot}, &stdout, &stderr); code != 2 || !strings.Contains(stderr.String(), "dossier-sign requires") {
		t.Fatalf("exit=%d stderr=%q; want a flags-required refusal", code, stderr.String())
	}
	requireSignRefusal(t, f, f.args(t, "--signed-at", "yesterday"), 2, "--signed-at must be RFC 3339")
	requireSignRefusal(t, f, f.args(t, "extra"), 2, "dossier-sign requires")
}

func TestDossierSignHelpIsReadOnlyAndListedInUsage(t *testing.T) {
	var stdout, stderr bytes.Buffer
	if code := run([]string{"dossier-sign", "-h"}, &stdout, &stderr); code != 0 || stdout.Len() != 0 {
		t.Fatalf("help exit=%d stdout=%q", code, stdout.String())
	}
	stderr.Reset()
	if code := run([]string{"no-such-command"}, &stdout, &stderr); code != 2 || !strings.Contains(stderr.String(), "|dossier-sign>") {
		t.Fatalf("usage exit=%d stderr=%q; want dossier-sign listed", code, stderr.String())
	}
}
