package store_test

import (
	"testing"

	"github.com/musicbyllm/backend/store"
	"github.com/musicbyllm/backend/types"
)

func TestStoreGetBeforeSet(t *testing.T) {
	s := store.New("")
	r := s.Get()
	if r != nil {
		t.Errorf("expected nil before any set, got %v", r)
	}
}

func TestStoreSetAndGet(t *testing.T) {
	s := store.New("")
	response := &types.CurrentSongResponse{
		SongName: "Hysteria",
		Summary:  "Aggressive tone",
		Preset:   &types.Preset{Name: "Hysteria"},
	}
	s.Set(response)

	got := s.Get()
	if got == nil {
		t.Fatal("expected non-nil after set")
	}
	if got.SongName != "Hysteria" {
		t.Errorf("expected SongName=Hysteria, got %s", got.SongName)
	}
}

func TestStorePersistence(t *testing.T) {
	path := t.TempDir() + "/current.json"
	s1 := store.New(path)
	s1.Set(&types.CurrentSongResponse{
		SongName: "Hysteria",
		Preset:   &types.Preset{Name: "Hysteria"},
		Summary:  "test",
	})

	// New store instance loading from same file
	s2 := store.New(path)
	got := s2.Get()
	if got == nil {
		t.Fatal("expected loaded from file")
	}
	if got.SongName != "Hysteria" {
		t.Errorf("expected SongName=Hysteria after reload, got %s", got.SongName)
	}
}
