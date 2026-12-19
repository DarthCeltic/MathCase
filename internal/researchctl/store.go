package researchctl

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"runtime"
	"sort"
	"strconv"
	"strings"
	"sync"
	"time"

	"github.com/DarthCeltic/MathCase/internal/fsutil"
	"github.com/DarthCeltic/MathCase/internal/state"
)

// StoreReceipt pins one committed event file by its content hash.
type StoreReceipt struct {
	CaseID       string `json:"case_id"`
	EventSHA256  string `json:"event_sha256"`
	RelativePath string `json:"relative_path"`
	Size         int64  `json:"size"`
}

const (
	maxEventBytes = 1 << 20
	maxCaseCount  = 100_000
)

// Store persists one immutable file per hash-chained event. Failed attempts
// are never overwritten; malformed history stops reads and writes.
type Store struct {
	root string
	mu   sync.Mutex
}

// NewStore creates an owner-selected private root for immutable event files.
func NewStore(root string) (*Store, error) {
	if strings.TrimSpace(root) == "" {
		return nil, errors.New("researchctl: evidence root is required")
	}
	if err := os.MkdirAll(root, 0o700); err != nil {
		return nil, fmt.Errorf("researchctl: create evidence root: %w", err)
	}
	canonical, err := fsutil.CanonicalPath(root)
	if err != nil {
		return nil, fmt.Errorf("researchctl: resolve evidence root: %w", err)
	}
	info, err := os.Lstat(canonical)
	if err != nil {
		return nil, fmt.Errorf("researchctl: inspect evidence root: %w", err)
	}
	if info.Mode()&os.ModeSymlink != 0 || !info.IsDir() {
		return nil, errors.New("researchctl: evidence root is not a regular directory")
	}
	return &Store{root: canonical}, nil
}

// Create persists the case's initial event and returns its stable identity.
func (s *Store) Create(ctx context.Context, binding CaseBinding, at time.Time) (Record, StoreReceipt, error) {
	if s == nil || s.root == "" || ctx == nil {
		return Record{}, StoreReceipt{}, errors.New("researchctl: store and context are required")
	}
	if err := ctx.Err(); err != nil {
		return Record{}, StoreReceipt{}, err
	}
	record, err := NewRecord(binding, at)
	if err != nil {
		return Record{}, StoreReceipt{}, err
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	caseDir, err := s.ensureCaseDirectory(record.CaseID)
	if err != nil {
		return Record{}, StoreReceipt{}, err
	}
	unlock, err := acquireWriterLock(caseDir)
	if err != nil {
		return Record{}, StoreReceipt{}, err
	}
	defer unlock()
	eventsDir := filepath.Join(caseDir, "events")
	if err := createPrivateDirectory(eventsDir); err != nil {
		return Record{}, StoreReceipt{}, err
	}
	if entries, err := os.ReadDir(eventsDir); err != nil {
		return Record{}, StoreReceipt{}, err
	} else if len(entries) != 0 {
		return Record{}, StoreReceipt{}, errors.New("researchctl: case already has evidence events")
	}
	if err := ctx.Err(); err != nil {
		return Record{}, StoreReceipt{}, err
	}
	receipt, err := s.commitEvent(eventsDir, record.Events[0])
	if err != nil {
		return Record{}, StoreReceipt{}, err
	}
	return record, receipt, nil
}

// Get reopens and verifies the complete case event chain.
func (s *Store) Get(ctx context.Context, caseID string) (Record, error) {
	if s == nil || s.root == "" || ctx == nil {
		return Record{}, errors.New("researchctl: store and context are required")
	}
	if err := state.ValidateIdentifier("research case ID", caseID); err != nil {
		return Record{}, err
	}
	if err := ctx.Err(); err != nil {
		return Record{}, err
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	caseDir, err := s.caseDirectory(caseID)
	if err != nil {
		return Record{}, err
	}
	unlock, err := acquireWriterLock(caseDir)
	if err != nil {
		return Record{}, err
	}
	defer unlock()
	return s.readRecord(ctx, caseDir, caseID)
}

// List reopens and verifies every case in the evidence root. A malformed case,
// unexpected directory entry, or active writer lock fails the whole listing;
// the result never silently omits unreadable evidence.
func (s *Store) List(ctx context.Context) ([]Record, error) {
	if s == nil || s.root == "" || ctx == nil {
		return nil, errors.New("researchctl: store and context are required")
	}
	if err := ctx.Err(); err != nil {
		return nil, err
	}
	s.mu.Lock()
	defer s.mu.Unlock()

	casesDir := filepath.Join(s.root, "cases")
	info, err := os.Lstat(casesDir)
	if errors.Is(err, os.ErrNotExist) {
		return []Record{}, nil
	}
	if err != nil {
		return nil, fmt.Errorf("researchctl: inspect cases directory: %w", err)
	}
	if info.Mode()&os.ModeSymlink != 0 || !info.IsDir() {
		return nil, errors.New("researchctl: cases path is not a regular directory")
	}
	entries, err := os.ReadDir(casesDir)
	if err != nil {
		return nil, fmt.Errorf("researchctl: read cases directory: %w", err)
	}
	if len(entries) > maxCaseCount {
		return nil, errors.New("researchctl: case listing exceeds its bound")
	}
	records := make([]Record, 0, len(entries))
	for _, entry := range entries {
		if err := ctx.Err(); err != nil {
			return nil, err
		}
		caseID := entry.Name()
		if err := state.ValidateIdentifier("research case ID", caseID); err != nil {
			return nil, fmt.Errorf("researchctl: invalid entry in cases directory: %w", err)
		}
		caseDir := filepath.Join(casesDir, caseID)
		if err := requirePrivateDirectory(caseDir); err != nil {
			return nil, fmt.Errorf("researchctl: inspect case %q: %w", caseID, err)
		}
		unlock, err := acquireWriterLock(caseDir)
		if err != nil {
			return nil, fmt.Errorf("researchctl: open case %q for listing: %w", caseID, err)
		}
		record, readErr := s.readRecord(ctx, caseDir, caseID)
		unlock()
		if readErr != nil {
			return nil, fmt.Errorf("researchctl: verify case %q: %w", caseID, readErr)
		}
		records = append(records, record)
	}
	sort.Slice(records, func(i, j int) bool { return records[i].CaseID < records[j].CaseID })
	return records, nil
}

// Append commits exactly one new event after verifying the existing history.
// The proposed record must contain the exact prior event prefix and one new
// valid event, so a failed attempt cannot be rewritten or dropped.
func (s *Store) Append(ctx context.Context, proposed Record) (Record, StoreReceipt, error) {
	if s == nil || s.root == "" || ctx == nil {
		return Record{}, StoreReceipt{}, errors.New("researchctl: store and context are required")
	}
	if err := ctx.Err(); err != nil {
		return Record{}, StoreReceipt{}, err
	}
	if err := proposed.Validate(); err != nil {
		return Record{}, StoreReceipt{}, err
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	caseDir, err := s.caseDirectory(proposed.CaseID)
	if err != nil {
		return Record{}, StoreReceipt{}, err
	}
	unlock, err := acquireWriterLock(caseDir)
	if err != nil {
		return Record{}, StoreReceipt{}, err
	}
	defer unlock()
	current, err := s.readRecord(ctx, caseDir, proposed.CaseID)
	if err != nil {
		return Record{}, StoreReceipt{}, err
	}
	if proposed.Binding != current.Binding {
		return Record{}, StoreReceipt{}, errors.New("researchctl: append changed the case binding")
	}
	if current.SchemaVersion != SchemaVersion || proposed.SchemaVersion != current.SchemaVersion {
		return Record{}, StoreReceipt{}, errors.New("researchctl: legacy evidence records are read-only")
	}
	if len(proposed.Events) != len(current.Events)+1 {
		return Record{}, StoreReceipt{}, errors.New("researchctl: append must add exactly one event")
	}
	for i, event := range current.Events {
		oldBytes, err := json.Marshal(event)
		if err != nil {
			return Record{}, StoreReceipt{}, err
		}
		newBytes, err := json.Marshal(proposed.Events[i])
		if err != nil {
			return Record{}, StoreReceipt{}, err
		}
		if !bytes.Equal(oldBytes, newBytes) {
			return Record{}, StoreReceipt{}, fmt.Errorf("researchctl: append changed historical event %d", i+1)
		}
	}
	if err := ctx.Err(); err != nil {
		return Record{}, StoreReceipt{}, err
	}
	eventsDir := filepath.Join(caseDir, "events")
	receipt, err := s.commitEvent(eventsDir, proposed.Events[len(proposed.Events)-1])
	if err != nil {
		return Record{}, StoreReceipt{}, err
	}
	return proposed, receipt, nil
}

func (s *Store) ensureCaseDirectory(caseID string) (string, error) {
	if err := state.ValidateIdentifier("research case ID", caseID); err != nil {
		return "", err
	}
	base := filepath.Join(s.root, "cases")
	if err := createPrivateDirectory(base); err != nil {
		return "", err
	}
	caseDir := filepath.Join(base, caseID)
	if err := createPrivateDirectory(caseDir); err != nil {
		return "", err
	}
	return caseDir, nil
}

func (s *Store) caseDirectory(caseID string) (string, error) {
	if err := state.ValidateIdentifier("research case ID", caseID); err != nil {
		return "", err
	}
	caseDir := filepath.Join(s.root, "cases", caseID)
	if err := requirePrivateDirectory(caseDir); err != nil {
		return "", err
	}
	return caseDir, nil
}

func (s *Store) readRecord(ctx context.Context, caseDir, caseID string) (Record, error) {
	eventsDir := filepath.Join(caseDir, "events")
	if err := requirePrivateDirectory(eventsDir); err != nil {
		return Record{}, err
	}
	entries, err := os.ReadDir(eventsDir)
	if err != nil {
		return Record{}, fmt.Errorf("researchctl: read event directory: %w", err)
	}
	if len(entries) == 0 || len(entries) > maxEventCount {
		return Record{}, errors.New("researchctl: event history is empty or exceeds its bound")
	}
	events := make([]Event, 0, len(entries))
	for _, entry := range entries {
		if err := ctx.Err(); err != nil {
			return Record{}, err
		}
		if entry.IsDir() || strings.HasPrefix(entry.Name(), ".") {
			return Record{}, fmt.Errorf("researchctl: unexpected entry in event history: %s", entry.Name())
		}
		sequence, digest, ok := parseEventFilename(entry.Name())
		if !ok {
			return Record{}, fmt.Errorf("researchctl: unexpected event filename %q", entry.Name())
		}
		path := filepath.Join(eventsDir, entry.Name())
		info, err := os.Lstat(path)
		if err != nil || info.Mode()&os.ModeSymlink != 0 || !info.Mode().IsRegular() || info.Size() <= 0 || info.Size() > maxEventBytes {
			return Record{}, fmt.Errorf("researchctl: event file %q is not a bounded regular file", entry.Name())
		}
		file, err := os.Open(path)
		if err != nil {
			return Record{}, fmt.Errorf("researchctl: open event file: %w", err)
		}
		data, readErr := io.ReadAll(io.LimitReader(file, maxEventBytes+1))
		closeErr := file.Close()
		if readErr != nil || closeErr != nil || len(data) > maxEventBytes {
			return Record{}, errors.New("researchctl: event file read failed or exceeded its bound")
		}
		var event Event
		if err := decodeStrict(data, &event); err != nil {
			return Record{}, fmt.Errorf("researchctl: decode event %q: %w", entry.Name(), err)
		}
		canonical, err := json.Marshal(event)
		if err != nil || !bytes.Equal(data, canonical) {
			return Record{}, fmt.Errorf("researchctl: event file %q is not canonical or its bytes changed", entry.Name())
		}
		if event.Sequence != sequence || event.EventHash != digest {
			return Record{}, fmt.Errorf("researchctl: event filename does not bind its record: %s", entry.Name())
		}
		events = append(events, event)
	}
	sort.Slice(events, func(i, j int) bool { return events[i].Sequence < events[j].Sequence })
	for i, event := range events {
		if event.Sequence != uint64(i+1) {
			return Record{}, errors.New("researchctl: event sequence is forked or incomplete")
		}
	}
	var created createdPayload
	if err := decodePayload(events[0].Payload, &created); err != nil {
		return Record{}, err
	}
	if derived, err := created.Binding.CaseID(); err != nil || derived != caseID {
		return Record{}, errors.New("researchctl: stored case binding does not match its case ID")
	}
	record := Record{SchemaVersion: events[0].SchemaVersion, CaseID: caseID, Binding: created.Binding, Events: events}
	if err := record.Validate(); err != nil {
		return Record{}, err
	}
	return record, nil
}

func (s *Store) commitEvent(eventsDir string, event Event) (StoreReceipt, error) {
	if err := requirePrivateDirectory(eventsDir); err != nil {
		return StoreReceipt{}, err
	}
	body, err := json.Marshal(event)
	if err != nil {
		return StoreReceipt{}, err
	}
	if len(body) == 0 || len(body) > maxEventBytes {
		return StoreReceipt{}, errors.New("researchctl: event size is invalid")
	}
	name := eventFilename(event.Sequence, event.EventHash)
	target := filepath.Join(eventsDir, name)
	temp, err := os.CreateTemp(eventsDir, ".event-*.tmp")
	if err != nil {
		return StoreReceipt{}, fmt.Errorf("researchctl: create event temporary file: %w", err)
	}
	tempPath := temp.Name()
	defer func() { _ = os.Remove(tempPath) }()
	if err := temp.Chmod(0o600); err != nil {
		_ = temp.Close()
		return StoreReceipt{}, err
	}
	if err := writeAll(temp, body); err != nil {
		_ = temp.Close()
		return StoreReceipt{}, err
	}
	if err := temp.Sync(); err != nil {
		_ = temp.Close()
		return StoreReceipt{}, err
	}
	if err := temp.Close(); err != nil {
		return StoreReceipt{}, err
	}
	if err := os.Link(tempPath, target); err != nil {
		return StoreReceipt{}, fmt.Errorf("researchctl: commit immutable event: %w", err)
	}
	if err := os.Remove(tempPath); err != nil {
		return StoreReceipt{}, fmt.Errorf("researchctl: remove event temp link: %w", err)
	}
	if runtime.GOOS != "windows" {
		directory, err := os.Open(eventsDir)
		if err != nil {
			return StoreReceipt{}, err
		}
		syncErr := directory.Sync()
		closeErr := directory.Close()
		if syncErr != nil || closeErr != nil {
			return StoreReceipt{}, errors.New("researchctl: sync committed event directory failed")
		}
	}
	relative, err := filepath.Rel(s.root, target)
	if err != nil {
		return StoreReceipt{}, err
	}
	return StoreReceipt{CaseID: event.CaseID, EventSHA256: event.EventHash, RelativePath: filepath.ToSlash(relative), Size: int64(len(body))}, nil
}

func acquireWriterLock(caseDir string) (func(), error) {
	lockPath := filepath.Join(caseDir, ".writer.lock")
	lock, err := os.OpenFile(lockPath, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o600)
	if err != nil {
		if errors.Is(err, os.ErrExist) {
			return nil, errors.New("researchctl: writer lock exists; inspect the prior writer before resuming")
		}
		return nil, fmt.Errorf("researchctl: acquire writer lock: %w", err)
	}
	if err := lock.Sync(); err != nil {
		_ = lock.Close()
		_ = os.Remove(lockPath)
		return nil, err
	}
	if err := lock.Close(); err != nil {
		_ = os.Remove(lockPath)
		return nil, err
	}
	return func() { _ = os.Remove(lockPath) }, nil
}

func createPrivateDirectory(path string) error {
	if err := os.Mkdir(path, 0o700); err != nil && !errors.Is(err, os.ErrExist) {
		return fmt.Errorf("researchctl: create directory: %w", err)
	}
	return requirePrivateDirectory(path)
}

func requirePrivateDirectory(path string) error {
	info, err := os.Lstat(path)
	if err != nil {
		return fmt.Errorf("researchctl: inspect directory: %w", err)
	}
	if info.Mode()&os.ModeSymlink != 0 || !info.IsDir() {
		return fmt.Errorf("researchctl: path is not a regular directory: %s", path)
	}
	return nil
}

func eventFilename(sequence uint64, digest string) string {
	return fmt.Sprintf("%020d-%s.json", sequence, digest)
}

func parseEventFilename(name string) (uint64, string, bool) {
	if len(name) != 20+1+64+5 || name[20] != '-' || !strings.HasSuffix(name, ".json") {
		return 0, "", false
	}
	sequence, err := strconv.ParseUint(name[:20], 10, 64)
	if err != nil || sequence == 0 || fmt.Sprintf("%020d", sequence) != name[:20] {
		return 0, "", false
	}
	digest := name[21 : 21+64]
	if !validSHA256(digest) {
		return 0, "", false
	}
	return sequence, digest, true
}

func decodeStrict(data []byte, target any) error {
	decoder := json.NewDecoder(bytes.NewReader(data))
	decoder.DisallowUnknownFields()
	if err := decoder.Decode(target); err != nil {
		return err
	}
	if err := decoder.Decode(new(any)); !errors.Is(err, io.EOF) {
		return errors.New("trailing JSON data")
	}
	return nil
}

func writeAll(writer io.Writer, data []byte) error {
	for len(data) > 0 {
		written, err := writer.Write(data)
		if err != nil {
			return err
		}
		if written == 0 {
			return io.ErrShortWrite
		}
		data = data[written:]
	}
	return nil
}
