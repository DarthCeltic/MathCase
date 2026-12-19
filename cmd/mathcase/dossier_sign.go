package main

import (
	"context"
	"crypto/ed25519"
	"encoding/base64"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"strings"
	"time"

	"github.com/DarthCeltic/MathCase/internal/persistence"
)

const (
	signerPrivateKeySchema = "mathcase-signer-private-key-v1"
	dossierSignSchema      = "mathcase-dossier-sign-receipt-v1"
)

// signerPrivateKeyFile is the operator-supplied private key. The command only
// reads it: it never creates, copies, or echoes a key.
type signerPrivateKeyFile struct {
	SchemaVersion    string `json:"schema_version"`
	PrivateKeyBase64 string `json:"private_key_base64"`
}

type dossierSignOutput struct {
	SchemaVersion         string    `json:"schema_version"`
	Status                string    `json:"status"`
	CaseID                string    `json:"case_id"`
	DossierSHA256         string    `json:"dossier_sha256"`
	SignerID              string    `json:"signer_id"`
	SignerKeySHA256       string    `json:"signer_key_sha256"`
	SignedAt              time.Time `json:"signed_at"`
	RelativeSignaturePath string    `json:"relative_signature_path"`
}

// loadSignerPrivateKey reads an Ed25519 key from a strict JSON file holding
// either a 32-byte seed or a 64-byte private key, base64 encoded.
func loadSignerPrivateKey(path string) (ed25519.PrivateKey, error) {
	data, err := readRegularInput(path, "signer private key file", maxSignerKeyFile)
	if err != nil {
		return nil, err
	}
	var file signerPrivateKeyFile
	if err := decodeStrictJSON(data, &file, "signer private key file"); err != nil {
		return nil, err
	}
	if file.SchemaVersion != signerPrivateKeySchema {
		return nil, fmt.Errorf("signer private key file: unsupported schema %q", file.SchemaVersion)
	}
	raw, err := base64.StdEncoding.DecodeString(file.PrivateKeyBase64)
	if err != nil {
		return nil, errors.New("signer private key file: key is not valid base64")
	}
	switch len(raw) {
	case ed25519.SeedSize:
		return ed25519.NewKeyFromSeed(raw), nil
	case ed25519.PrivateKeySize:
		key := ed25519.PrivateKey(append([]byte(nil), raw...))
		if seedKey := ed25519.NewKeyFromSeed(key.Seed()); string(seedKey) != string(key) {
			return nil, errors.New("signer private key file: key halves do not match")
		}
		return key, nil
	default:
		return nil, fmt.Errorf("signer private key file: expected %d or %d key bytes, got %d", ed25519.SeedSize, ed25519.PrivateKeySize, len(raw))
	}
}

// requireTrustedKeyMatch refuses before any evidence is opened when the signer
// has no trusted key or when the supplied private key is not that signer's key.
func requireTrustedKeyMatch(signerID string, key ed25519.PrivateKey, trusted map[string]ed25519.PublicKey) error {
	publicKey, ok := trusted[signerID]
	if !ok {
		return fmt.Errorf("no trusted Ed25519 key is registered for signer %q", signerID)
	}
	derived, ok := key.Public().(ed25519.PublicKey)
	if !ok || !derived.Equal(publicKey) {
		return fmt.Errorf("the private key does not match the trusted public key for signer %q", signerID)
	}
	return nil
}

func runDossierSign(args []string, stdout, stderr io.Writer) int {
	flags := flag.NewFlagSet("dossier-sign", flag.ContinueOnError)
	flags.SetOutput(stderr)
	storeRoot := flags.String("store-root", "", "existing immutable dossier store root")
	caseID := flags.String("case-id", "", "case identity in the immutable dossier store")
	dossierSHA256 := flags.String("dossier-sha256", "", "canonical SHA-256 digest of the stored dossier to sign")
	signerID := flags.String("signer-id", "", "signer identity; must be present in --trusted-signers")
	privateKeyPath := flags.String("private-key", "", "signer private key file (mathcase-signer-private-key-v1); only read")
	trustedSignersPath := flags.String("trusted-signers", "", "JSON file containing trusted Ed25519 public keys; must hold this signer's key")
	signedAtText := flags.String("signed-at", "", "RFC 3339 signing time; defaults to the current UTC time")
	costLedgerPath := flags.String("cost-ledger", "", "append-only JSONL cost ledger used to reconcile the M7 accounting receipt")
	agentRunLedgerPath := flags.String("agent-run-ledger", "", "append-only JSONL A1.1 run-receipt ledger used to reconcile quota-funded M7 author calls")
	evidenceRootPath := flags.String("evidence-root", "", "directory containing hash-pinned V3-V7 evidence artifacts")
	reviewerTrustPath := flags.String("reviewer-trust", "", "independently controlled pinned reviewer-attestation registry")
	leanReceiptRootPath := flags.String("lean-receipt-root", "", "directory containing execution-bound M4 Lean verification receipts")
	formalizerArtifactRootPath := flags.String("formalizer-artifact-root", "", "existing directory containing content-addressed formalizer candidate artifacts")
	m7EvidenceRootPath := flags.String("m7-evidence-root", "", "directory containing raw M7 inputs, run receipts, outputs, and five tier manifests")
	m7IdentityTrustPath := flags.String("m7-identity-trust", "", "host-controlled registry pinning exact M7 run receipts to independently reviewed principals")
	catalogSnapshotPath := flags.String("catalog-snapshot", "", "exact validated M0 catalog snapshot pinned by the dossier")
	if err := flags.Parse(args); err != nil {
		if errors.Is(err, flag.ErrHelp) {
			return 0
		}
		return 2
	}
	if flags.NArg() != 0 || strings.TrimSpace(*storeRoot) == "" || strings.TrimSpace(*caseID) == "" || strings.TrimSpace(*dossierSHA256) == "" ||
		strings.TrimSpace(*signerID) == "" || strings.TrimSpace(*privateKeyPath) == "" || strings.TrimSpace(*trustedSignersPath) == "" ||
		strings.TrimSpace(*leanReceiptRootPath) == "" || strings.TrimSpace(*catalogSnapshotPath) == "" {
		fmt.Fprintln(stderr, "dossier-sign requires --store-root, --case-id, --dossier-sha256, --signer-id, --private-key, --trusted-signers, --lean-receipt-root, and --catalog-snapshot and accepts no positional arguments")
		return 2
	}
	signedAt := time.Now().UTC()
	if strings.TrimSpace(*signedAtText) != "" {
		parsed, err := time.Parse(time.RFC3339Nano, *signedAtText)
		if err != nil {
			fmt.Fprintf(stderr, "mathcase: --signed-at must be RFC 3339: %v\n", err)
			return 2
		}
		signedAt = parsed.UTC()
	}
	privateKey, err := loadSignerPrivateKey(*privateKeyPath)
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: load signer private key: %v\n", err)
		return 2
	}
	trusted, err := loadTrustedSigners(*trustedSignersPath)
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: load trusted signers: %v\n", err)
		return 2
	}
	if err := requireTrustedKeyMatch(*signerID, privateKey, trusted); err != nil {
		fmt.Fprintf(stderr, "mathcase: refuse to sign: %v\n", err)
		return 2
	}
	m7IdentityTrust, err := loadOptionalM7IdentityTrustRegistry(*m7IdentityTrustPath)
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: load M7 identity trust registry: %v\n", err)
		return 2
	}
	verifyReviewer, _, err := loadReviewerVerifier(*reviewerTrustPath, *evidenceRootPath)
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: load reviewer trust registry: %v\n", err)
		return 2
	}
	store, err := openDossierStore(*storeRoot)
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: open dossier store: %v\n", err)
		return 2
	}
	ctx := context.Background()
	dossier, err := store.Get(ctx, *caseID, *dossierSHA256)
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: load dossier to sign: %v\n", err)
		return 2
	}
	// The same evidence reopening that dossier-verify performs: a dossier whose
	// evidence does not reopen cannot be signed.
	readiness, err := persistence.VerifyDossierEvidence(dossier, persistence.DossierEvidencePaths{
		GateEvidenceRoot: *evidenceRootPath, LeanReceiptRoot: *leanReceiptRootPath,
		FormalizerArtifactRoot:  *formalizerArtifactRootPath,
		M7EvidenceRoot:          *m7EvidenceRootPath,
		M7IdentityTrustRegistry: m7IdentityTrust,
		CatalogSnapshotPath:     *catalogSnapshotPath,
		CostLedgerPath:          *costLedgerPath, AgentRunLedgerPath: *agentRunLedgerPath,
		ReviewerVerifier: verifyReviewer,
	})
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: refuse to sign: dossier evidence does not reopen: %v\n", err)
		return 2
	}
	signature, err := persistence.SignReadyDossier(dossier, *signerID, signedAt, privateKey, readiness)
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: refuse to sign: %v\n", err)
		return 2
	}
	if signature.DossierSHA256 != *dossierSHA256 {
		fmt.Fprintln(stderr, "mathcase: refuse to sign: the canonical dossier digest differs from --dossier-sha256")
		return 2
	}
	receipt, err := store.PutSigned(ctx, dossier, signature, trusted, readiness)
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: store signature: %v\n", err)
		return 1
	}
	encoded, err := json.Marshal(dossierSignOutput{
		SchemaVersion: dossierSignSchema, Status: "SIGNED_AND_STORED",
		CaseID: signature.CaseID, DossierSHA256: signature.DossierSHA256,
		SignerID: signature.SignerID, SignerKeySHA256: signature.SignerKeySHA256,
		SignedAt: signature.SignedAt, RelativeSignaturePath: receipt.RelativeSignaturePath,
	})
	if err != nil {
		fmt.Fprintf(stderr, "mathcase: encode signing receipt: %v\n", err)
		return 2
	}
	if _, err := stdout.Write(append(encoded, '\n')); err != nil {
		fmt.Fprintf(stderr, "mathcase: write signing receipt: %v\n", err)
		return 2
	}
	return 0
}
