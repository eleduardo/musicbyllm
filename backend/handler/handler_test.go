package handler_test

import (
	"bytes"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"testing"

	"github.com/musicbyllm/backend/handler"
	"github.com/musicbyllm/backend/store"
	"github.com/musicbyllm/backend/types"
)

func TestHealthHandler(t *testing.T) {
	h := handler.New(store.New(""), nil)
	req := httptest.NewRequest(http.MethodGet, "/health", nil)
	w := httptest.NewRecorder()
	h.Health(w, req)

	if w.Code != http.StatusOK {
		t.Errorf("expected 200, got %d", w.Code)
	}
}

func TestCurrentSongEmpty(t *testing.T) {
	h := handler.New(store.New(""), nil)
	req := httptest.NewRequest(http.MethodGet, "/current-song", nil)
	w := httptest.NewRecorder()
	h.CurrentSong(w, req)

	if w.Code != http.StatusNoContent {
		t.Errorf("expected 204, got %d", w.Code)
	}
}

func TestCurrentSongWithPreset(t *testing.T) {
	s := store.New("")
	s.Set(&types.CurrentSongResponse{
		SongName: "Hysteria",
		Preset:   &types.Preset{Name: "Hysteria"},
		Summary:  "Test tone",
	})

	h := handler.New(s, nil)
	req := httptest.NewRequest(http.MethodGet, "/current-song", nil)
	w := httptest.NewRecorder()
	h.CurrentSong(w, req)

	if w.Code != http.StatusOK {
		t.Errorf("expected 200, got %d", w.Code)
	}
	var resp types.CurrentSongResponse
	if err := json.NewDecoder(w.Body).Decode(&resp); err != nil {
		t.Fatal(err)
	}
	if resp.SongName != "Hysteria" {
		t.Errorf("expected SongName=Hysteria, got %s", resp.SongName)
	}
}

func TestGeneratePresetBadBody(t *testing.T) {
	h := handler.New(store.New(""), nil)
	req := httptest.NewRequest(http.MethodPost, "/presets", bytes.NewBufferString("not json"))
	w := httptest.NewRecorder()
	h.GeneratePreset(w, req)

	if w.Code != http.StatusBadRequest {
		t.Errorf("expected 400, got %d", w.Code)
	}
}

func TestGeneratePresetNilGenerator(t *testing.T) {
	h := handler.New(store.New(""), nil)
	body := `{"song":"Hysteria","artist":"Muse","bass_type":"active"}`
	req := httptest.NewRequest(http.MethodPost, "/presets", bytes.NewBufferString(body))
	w := httptest.NewRecorder()
	h.GeneratePreset(w, req)

	if w.Code != http.StatusInternalServerError {
		t.Errorf("expected 500, got %d", w.Code)
	}
}
