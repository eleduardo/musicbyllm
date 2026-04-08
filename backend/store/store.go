package store

import (
	"encoding/json"
	"log"
	"os"
	"sync"

	"github.com/musicbyllm/backend/types"
)

// Store holds the current preset in memory and optionally persists to a JSON file.
type Store struct {
	mu      sync.RWMutex
	current *types.CurrentSongResponse
	path    string // empty = no persistence
}

// New creates a Store. If path is non-empty, it tries to load an existing state from that file.
func New(path string) *Store {
	s := &Store{path: path}
	if path != "" {
		s.load()
	}
	return s
}

// Get returns the current response, or nil if nothing has been set yet.
func (s *Store) Get() *types.CurrentSongResponse {
	s.mu.RLock()
	defer s.mu.RUnlock()
	return s.current
}

// Set stores a new response and persists it if a file path was configured.
func (s *Store) Set(r *types.CurrentSongResponse) {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.current = r
	if s.path != "" {
		s.save(r)
	}
}

func (s *Store) load() {
	b, err := os.ReadFile(s.path)
	if err != nil {
		return // file doesn't exist yet — that's fine
	}
	var r types.CurrentSongResponse
	if err := json.Unmarshal(b, &r); err != nil {
		log.Printf("store: failed to load %s: %v", s.path, err)
		return
	}
	s.current = &r
}

func (s *Store) save(r *types.CurrentSongResponse) {
	b, err := json.MarshalIndent(r, "", "  ")
	if err != nil {
		log.Printf("store: marshal failed: %v", err)
		return
	}
	if err := os.WriteFile(s.path, b, 0644); err != nil {
		log.Printf("store: write failed: %v", err)
	}
}
