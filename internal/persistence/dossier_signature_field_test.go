package persistence

import (
	"context"
	"crypto/ed25519"
	"crypto/rand"
	jsonv1 "encoding/json"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

// A signature is over the canonical digest of the whole dossier, so changing any
// one field of a signed copy must be refused, while the unchanged copy verifies.
// This exercises the same canonical digest and VerifyDigest that VerifyReadyDossier
// and dossier-verify use, without needing a delivery-ready fixture.
func TestSignedCopyWithOneChangedFieldIsRefusedAndTheUnchangedCopyVerifies(t *testing.T) {
	publicKey, privateKey, err := ed25519.GenerateKey(rand.Reader)
	if err != nil {
		t.Fatal(err)
	}
	trusted := map[string]ed25519.PublicKey{"reviewer-test": publicKey}
	original := minimalDossier()
	digest, err := canonicalDossierSHA256(original)
	if err != nil {
		t.Fatal(err)
	}
	signature, err := signDigest(original.Case.ID, digest, "reviewer-test", time.Date(2026, time.December, 17, 10, 0, 0, 0, time.UTC), privateKey)
	if err != nil {
		t.Fatal(err)
	}

	// The store addresses a dossier by the same canonical digest.
	store, err := NewDossierStore(filepath.Join(t.TempDir(), "store"))
	if err != nil {
		t.Fatal(err)
	}
	stored, err := store.Put(context.Background(), original)
	if err != nil {
		t.Fatal(err)
	}
	if stored.ContentSHA256 != digest {
		t.Fatalf("stored digest %s differs from the canonical signing digest %s", stored.ContentSHA256, digest)
	}

	// An unchanged copy (a separate value, round-tripped through JSON) verifies.
	encoded, err := jsonv1.Marshal(original)
	if err != nil {
		t.Fatal(err)
	}
	copyOfOriginal := original
	if err := jsonv1.Unmarshal(encoded, &copyOfOriginal); err != nil {
		t.Fatal(err)
	}
	copyDigest, err := canonicalDossierSHA256(copyOfOriginal)
	if err != nil || copyDigest != digest {
		t.Fatalf("unchanged copy digest = %q, err = %v; want %s", copyDigest, err, digest)
	}
	if err := VerifyDigest(copyOfOriginal.Case.ID, copyDigest, signature, trusted); err != nil {
		t.Fatalf("unchanged copy was refused: %v", err)
	}

	// Change one field in a copy: the digest changes and the original signature is refused by name.
	changed := original
	changed.Problem.Statement = original.Problem.Statement + " (edited)"
	changedDigest, err := canonicalDossierSHA256(changed)
	if err != nil {
		t.Fatal(err)
	}
	if changedDigest == digest {
		t.Fatal("changing a field did not change the canonical digest")
	}
	err = VerifyDigest(changed.Case.ID, changedDigest, signature, trusted)
	if err == nil || !strings.Contains(err.Error(), "dossier signature does not bind to this case and digest") {
		t.Fatalf("changed copy verified against the original signature: %v", err)
	}

	// Rewriting the digest inside the signature to match the changed copy does not help: the signed bytes differ.
	forged := signature
	forged.DossierSHA256 = changedDigest
	err = VerifyDigest(changed.Case.ID, changedDigest, forged, trusted)
	if err == nil || !strings.Contains(err.Error(), "dossier signature verification failed") {
		t.Fatalf("forged signature digest verified: %v", err)
	}

	// The same holds for a field of a different kind.
	renamed := original
	renamed.Case.Question = original.Case.Question + "?"
	renamedDigest, err := canonicalDossierSHA256(renamed)
	if err != nil {
		t.Fatal(err)
	}
	if err := VerifyDigest(renamed.Case.ID, renamedDigest, signature, trusted); err == nil {
		t.Fatal("a changed case question verified against the original signature")
	}
	// And the original is still accepted afterwards.
	if err := VerifyDigest(original.Case.ID, digest, signature, trusted); err != nil {
		t.Fatalf("original no longer verifies: %v", err)
	}
}
