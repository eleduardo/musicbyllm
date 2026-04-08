package handler

import (
	"context"
	"encoding/json"
	"net/http"

	"github.com/musicbyllm/backend/generator"
	"github.com/musicbyllm/backend/store"
	"github.com/musicbyllm/backend/types"
)

// Handler holds dependencies for HTTP handlers.
type Handler struct {
	store *store.Store
	gen   generator.Generator
}

// New creates a Handler. gen may be nil (for tests that don't exercise GeneratePreset with a real LLM).
func New(s *store.Store, gen generator.Generator) *Handler {
	return &Handler{store: s, gen: gen}
}

func (h *Handler) Health(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Content-Type", "application/json")
	w.Write([]byte(`{"status":"ok"}`))
}

func (h *Handler) CurrentSong(w http.ResponseWriter, r *http.Request) {
	current := h.store.Get()
	if current == nil {
		w.WriteHeader(http.StatusNoContent)
		return
	}
	w.Header().Set("Content-Type", "application/json")
	json.NewEncoder(w).Encode(current)
}

func (h *Handler) GeneratePreset(w http.ResponseWriter, r *http.Request) {
	var req types.GenerateRequest
	if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
		http.Error(w, "invalid request body", http.StatusBadRequest)
		return
	}
	if req.Song == "" || req.Artist == "" {
		http.Error(w, "song and artist are required", http.StatusBadRequest)
		return
	}
	if h.gen == nil {
		http.Error(w, "generator not configured", http.StatusInternalServerError)
		return
	}

	preset, summary, err := h.gen.Generate(context.Background(), req)
	if err != nil {
		http.Error(w, "generation failed: "+err.Error(), http.StatusInternalServerError)
		return
	}

	response := &types.CurrentSongResponse{
		SongName: req.Song + " - " + req.Artist,
		Preset:   preset,
		Summary:  summary,
	}
	h.store.Set(response)

	w.Header().Set("Content-Type", "application/json")
	json.NewEncoder(w).Encode(types.GenerateResponse{
		Preset:  preset,
		Summary: summary,
	})
}
