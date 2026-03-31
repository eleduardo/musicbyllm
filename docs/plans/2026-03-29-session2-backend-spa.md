# Backend + SPA Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build a Go HTTP backend that accepts natural-language preset requests from a Svelte SPA, calls Claude to generate a Katana Bass 110 preset, stores it, and serves it to the pedal.

**Architecture:** Go backend with `net/http` stdlib — no framework. Three packages: `types` (shared structs), `store` (in-memory + file persistence), `generator` (LLM abstraction). A single Svelte page with a form. The JSON contract between backend and pedal is fixed by the existing `BackendPoller` and `KatanaPreset.from_json()` in the Python pedal — do not change it.

**Tech Stack:** Go 1.22+ (`net/http`, `encoding/json`, `sync`, `os`), `github.com/anthropics/anthropic-sdk-go`, SvelteKit (static adapter), Google Fonts (Inter + Space Grotesk), custom CSS (~120 lines).

---

## Part 1: Go Backend

### Task 1: Preset types

The Go structs must produce JSON that `KatanaPreset.from_json()` in Python can parse. Field names must match exactly.

**Files:**
- Create: `backend/types/preset.go`
- Create: `backend/types/preset_test.go`

**Step 1: Write the failing test**

Create `backend/types/preset_test.go`:

```go
package types_test

import (
	"encoding/json"
	"testing"

	"github.com/musicbyllm/backend/types"
)

func TestPresetRoundTrip(t *testing.T) {
	p := types.Preset{
		Name: "Hysteria",
		Amp:  types.AmpConfig{AmpType: "MODERN", Gain: 72, Volume: 80},
		EQ:   types.EQConfig{Bass: 60, LowMid: 50, HighMid: 50, Treble: 65, LowMidFreq: 14, HighMidFreq: 21},
		Compressor: types.CompressorConfig{
			Mode: "COMP", CompType: "BOSS_COMP",
			Sustain: 50, Attack: 50, Tone: 0, Level: 50,
		},
		Drive: types.DriveConfig{
			DriveType: "BLUES_OD", Amount: 55, Bottom: 50,
			Tone: 0, Level: 50, DirectMix: 50,
		},
	}

	b, err := json.Marshal(p)
	if err != nil {
		t.Fatal(err)
	}

	// Verify key JSON field names match what Python KatanaPreset.from_json() expects
	var raw map[string]any
	if err := json.Unmarshal(b, &raw); err != nil {
		t.Fatal(err)
	}

	amp := raw["amp"].(map[string]any)
	if amp["amp_type"] != "MODERN" {
		t.Errorf("expected amp_type=MODERN, got %v", amp["amp_type"])
	}
	eq := raw["eq"].(map[string]any)
	if _, ok := eq["low_mid"]; !ok {
		t.Error("expected eq.low_mid field")
	}
	drive := raw["drive"].(map[string]any)
	if drive["drive_type"] != "BLUES_OD" {
		t.Errorf("expected drive_type=BLUES_OD, got %v", drive["drive_type"])
	}
	if _, ok := drive["direct_mix"]; !ok {
		t.Error("expected drive.direct_mix field")
	}
}

func TestCurrentSongResponseFields(t *testing.T) {
	r := types.CurrentSongResponse{
		SongName: "Hysteria",
		Preset:   &types.Preset{Name: "Hysteria"},
		Summary:  "Aggressive modern tone",
	}
	b, _ := json.Marshal(r)
	var raw map[string]any
	json.Unmarshal(b, &raw)

	// BackendPoller reads data.get("song_name") and data.get("preset")
	if raw["song_name"] != "Hysteria" {
		t.Errorf("expected song_name field, got %v", raw)
	}
	if raw["preset"] == nil {
		t.Error("expected preset field")
	}
}
```

**Step 2: Run test to verify it fails**

```bash
cd backend && go test ./types/... -v 2>&1 | head -20
```

Expected: compile error — `types` package does not exist yet.

**Step 3: Create `backend/types/preset.go`**

```go
package types

// Preset matches the JSON shape expected by KatanaPreset.from_json() in the Python pedal.
// Field names and enum string values must not be changed without updating the pedal code.
type Preset struct {
	Name         string           `json:"name"`
	Amp          AmpConfig        `json:"amp"`
	EQ           EQConfig         `json:"eq"`
	Compressor   CompressorConfig `json:"compressor"`
	Drive        DriveConfig      `json:"drive"`
	Padding      bool             `json:"padding"`
	ShapeEnabled bool             `json:"shape_enabled"`
}

type AmpConfig struct {
	// Valid values: "VINTAGE", "FLAT", "MODERN"
	AmpType string `json:"amp_type"`
	Gain    int    `json:"gain"`
	Volume  int    `json:"volume"`
}

type EQConfig struct {
	Bass        int `json:"bass"`
	LowMid      int `json:"low_mid"`
	HighMid     int `json:"high_mid"`
	Treble      int `json:"treble"`
	LowMidFreq  int `json:"low_mid_freq"`
	HighMidFreq int `json:"high_mid_freq"`
}

type CompressorConfig struct {
	// Mode: "COMP" or "LIMITER"
	Mode string `json:"mode"`
	// CompType: "BOSS_COMP","HI_BAND","LIGHT","DIGITAL_COMP","ORANGE","FAT","MILD"
	CompType string `json:"comp_type"`
	Sustain  int    `json:"sustain"`
	Attack   int    `json:"attack"`
	Tone     int    `json:"tone"` // -50 to 50
	Level    int    `json:"level"`
}

type DriveConfig struct {
	// DriveType: "BLUES_OD","NATURAL","GUV","METAL_ZONE","MUFF_FUZZ","BOOSTER",
	//            "OVERDRIVE","DISTORTION","BASS_MT","BASS_FUZZ","HI_BAND_DRV","BASS_DRV","BASS_DI"
	DriveType string `json:"drive_type"`
	Amount    int    `json:"amount"`
	Bottom    int    `json:"bottom"`
	Tone      int    `json:"tone"` // -50 to 50
	Level     int    `json:"level"`
	DirectMix int    `json:"direct_mix"`
}

// CurrentSongResponse is returned by GET /current-song.
// The pedal's BackendPoller reads song_name and preset from this response.
type CurrentSongResponse struct {
	SongName string  `json:"song_name"`
	Preset   *Preset `json:"preset,omitempty"`
	Summary  string  `json:"summary"`
}

// GenerateRequest is the body for POST /presets from the SPA.
type GenerateRequest struct {
	Song     string `json:"song"`
	Artist   string `json:"artist"`
	BassType string `json:"bass_type"`
}

// GenerateResponse is returned by POST /presets to the SPA.
type GenerateResponse struct {
	Preset  *Preset `json:"preset"`
	Summary string  `json:"summary"`
}
```

**Step 4: Run test to verify it passes**

```bash
cd backend && go test ./types/... -v
```

Expected: `PASS`

**Step 5: Commit**

```bash
cd backend && git add types/ && git commit -m "feat: add backend preset types matching Python KatanaPreset JSON contract"
```

---

### Task 2: In-memory store

**Files:**
- Create: `backend/store/store.go`
- Create: `backend/store/store_test.go`

**Step 1: Write the failing test**

Create `backend/store/store_test.go`:

```go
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
```

**Step 2: Run test to verify it fails**

```bash
cd backend && go test ./store/... -v 2>&1 | head -10
```

Expected: compile error — `store` package does not exist.

**Step 3: Create `backend/store/store.go`**

```go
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
```

**Step 4: Run test to verify it passes**

```bash
cd backend && go test ./store/... -v
```

Expected: all three tests pass.

**Step 5: Commit**

```bash
git add backend/store/ && git commit -m "feat: add backend in-memory store with optional file persistence"
```

---

### Task 3: LLM generator

**Files:**
- Create: `backend/generator/generator.go`
- Create: `backend/generator/anthropic.go`
- Create: `backend/generator/generator_test.go`

**Step 1: Add the Anthropic SDK dependency**

```bash
cd backend && go get github.com/anthropics/anthropic-sdk-go
```

**Step 2: Write the failing test**

Create `backend/generator/generator_test.go`:

```go
package generator_test

import (
	"strings"
	"testing"

	"github.com/musicbyllm/backend/generator"
	"github.com/musicbyllm/backend/types"
)

func TestBuildPrompt(t *testing.T) {
	req := types.GenerateRequest{
		Song:     "Hysteria",
		Artist:   "Muse",
		BassType: "active",
	}
	prompt := generator.BuildPrompt(req)

	for _, want := range []string{"Hysteria", "Muse", "active", "VINTAGE", "FLAT", "MODERN", "BLUES_OD", "amp_type", "drive_type"} {
		if !strings.Contains(prompt, want) {
			t.Errorf("prompt missing %q", want)
		}
	}
}

func TestParseGeneratorResponse_Valid(t *testing.T) {
	raw := `{
		"preset": {
			"name": "Hysteria",
			"amp": {"amp_type": "MODERN", "gain": 70, "volume": 75},
			"eq": {"bass": 60, "low_mid": 50, "high_mid": 50, "treble": 65, "low_mid_freq": 14, "high_mid_freq": 21},
			"compressor": {"mode": "COMP", "comp_type": "BOSS_COMP", "sustain": 50, "attack": 50, "tone": 0, "level": 50},
			"drive": {"drive_type": "BASS_DRV", "amount": 60, "bottom": 50, "tone": 5, "level": 55, "direct_mix": 50},
			"padding": false,
			"shape_enabled": false
		},
		"summary": "Aggressive modern tone for Hysteria"
	}`

	preset, summary, err := generator.ParseResponse(raw)
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if preset.Amp.AmpType != "MODERN" {
		t.Errorf("expected amp_type=MODERN, got %s", preset.Amp.AmpType)
	}
	if summary != "Aggressive modern tone for Hysteria" {
		t.Errorf("unexpected summary: %s", summary)
	}
}

func TestParseGeneratorResponse_InvalidJSON(t *testing.T) {
	_, _, err := generator.ParseResponse("not json")
	if err == nil {
		t.Error("expected error for invalid JSON")
	}
}
```

**Step 3: Run test to verify it fails**

```bash
cd backend && go test ./generator/... -v 2>&1 | head -10
```

Expected: compile error — `generator` package does not exist.

**Step 4: Create `backend/generator/generator.go`**

```go
package generator

import (
	"context"
	"encoding/json"
	"fmt"

	"github.com/musicbyllm/backend/types"
)

// Generator generates a preset from a natural language request.
type Generator interface {
	Generate(ctx context.Context, req types.GenerateRequest) (*types.Preset, string, error)
}

// BuildPrompt returns the user message sent to the LLM.
// Exported so it can be tested without making real API calls.
func BuildPrompt(req types.GenerateRequest) string {
	return fmt.Sprintf(`You are a bass tone engineer for the Boss Katana Bass 110 amplifier.
Generate a preset for the following:
- Song: %s
- Artist: %s
- Bass type: %s

The preset must match this exact JSON schema. Use ONLY the listed enum values.

{
  "preset": {
    "name": "<song> - <artist>",
    "amp": {
      "amp_type": "<VINTAGE|FLAT|MODERN>",
      "gain": <0-100>,
      "volume": <0-100>
    },
    "eq": {
      "bass": <0-100>,
      "low_mid": <0-100>,
      "high_mid": <0-100>,
      "treble": <0-100>,
      "low_mid_freq": <0-21>,
      "high_mid_freq": <0-21>
    },
    "compressor": {
      "mode": "<COMP|LIMITER>",
      "comp_type": "<BOSS_COMP|HI_BAND|LIGHT|DIGITAL_COMP|ORANGE|FAT|MILD>",
      "sustain": <0-100>,
      "attack": <0-100>,
      "tone": <-50 to 50>,
      "level": <0-100>
    },
    "drive": {
      "drive_type": "<BLUES_OD|NATURAL|GUV|METAL_ZONE|MUFF_FUZZ|BOOSTER|OVERDRIVE|DISTORTION|BASS_MT|BASS_FUZZ|HI_BAND_DRV|BASS_DRV|BASS_DI>",
      "amount": <0-100>,
      "bottom": <0-100>,
      "tone": <-50 to 50>,
      "level": <0-100>,
      "direct_mix": <0-100>
    },
    "padding": false,
    "shape_enabled": false
  },
  "summary": "<one sentence describing the tone>"
}

Respond ONLY with the JSON object above. No markdown, no explanation.`,
		req.Song, req.Artist, req.BassType)
}

// ParseResponse parses the raw LLM text response into a Preset and summary.
// Exported for testing without real API calls.
func ParseResponse(raw string) (*types.Preset, string, error) {
	var wrapper struct {
		Preset  *types.Preset `json:"preset"`
		Summary string        `json:"summary"`
	}
	if err := json.Unmarshal([]byte(raw), &wrapper); err != nil {
		return nil, "", fmt.Errorf("failed to parse LLM response: %w", err)
	}
	if wrapper.Preset == nil {
		return nil, "", fmt.Errorf("LLM response missing preset field")
	}
	return wrapper.Preset, wrapper.Summary, nil
}
```

**Step 5: Create `backend/generator/anthropic.go`**

```go
package generator

import (
	"context"
	"fmt"

	"github.com/anthropics/anthropic-sdk-go"
	"github.com/musicbyllm/backend/types"
)

// AnthropicGenerator calls the Anthropic Claude API to generate presets.
type AnthropicGenerator struct {
	client *anthropic.Client
	model  string
}

// NewAnthropic creates an AnthropicGenerator. The API key is read from ANTHROPIC_API_KEY env var by the SDK.
func NewAnthropic() *AnthropicGenerator {
	return &AnthropicGenerator{
		client: anthropic.NewClient(),
		model:  anthropic.ModelClaude3_5HaikuLatest, // fast and cheap for structured output
	}
}

func (g *AnthropicGenerator) Generate(ctx context.Context, req types.GenerateRequest) (*types.Preset, string, error) {
	prompt := BuildPrompt(req)

	msg, err := g.client.Messages.New(ctx, anthropic.MessageNewParams{
		Model:     g.model,
		MaxTokens: 1024,
		Messages: []anthropic.MessageParam{
			anthropic.NewUserMessage(anthropic.NewTextBlock(prompt)),
		},
	})
	if err != nil {
		return nil, "", fmt.Errorf("anthropic API error: %w", err)
	}

	if len(msg.Content) == 0 {
		return nil, "", fmt.Errorf("empty response from LLM")
	}

	rawText := msg.Content[0].Text
	return ParseResponse(rawText)
}
```

**Step 6: Run test to verify it passes**

```bash
cd backend && go test ./generator/... -v
```

Expected: `TestBuildPrompt`, `TestParseGeneratorResponse_Valid`, `TestParseGeneratorResponse_InvalidJSON` all pass.

**Step 7: Commit**

```bash
git add backend/generator/ && git add backend/go.mod backend/go.sum && git commit -m "feat: add LLM generator with Anthropic implementation and prompt builder"
```

---

### Task 4: HTTP handlers

**Files:**
- Create: `backend/handler/handler.go`
- Create: `backend/handler/handler_test.go`

**Step 1: Write the failing test**

Create `backend/handler/handler_test.go`:

```go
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
```

**Step 2: Run test to verify it fails**

```bash
cd backend && go test ./handler/... -v 2>&1 | head -10
```

Expected: compile error — `handler` package does not exist.

**Step 3: Create `backend/handler/handler.go`**

```go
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
```

**Step 4: Run test to verify it passes**

```bash
cd backend && go test ./handler/... -v
```

Expected: all 4 tests pass. `TestGeneratePresetBadBody` passes because `gen` is nil but the request fails validation before reaching the generator.

**Step 5: Commit**

```bash
git add backend/handler/ && git commit -m "feat: add HTTP handlers for health, current-song, and generate-preset"
```

---

### Task 5: Server wiring and CORS middleware

**Files:**
- Modify: `backend/main.go`
- Create: `backend/middleware/cors.go`

**Step 1: Create `backend/middleware/cors.go`**

```go
package middleware

import "net/http"

// CORS wraps a handler and adds CORS headers for the configured origin.
func CORS(origin string, next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Access-Control-Allow-Origin", origin)
		w.Header().Set("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
		w.Header().Set("Access-Control-Allow-Headers", "Content-Type")
		if r.Method == http.MethodOptions {
			w.WriteHeader(http.StatusNoContent)
			return
		}
		next.ServeHTTP(w, r)
	})
}
```

**Step 2: Rewrite `backend/main.go`**

```go
package main

import (
	"log"
	"net/http"
	"os"

	"github.com/musicbyllm/backend/generator"
	"github.com/musicbyllm/backend/handler"
	"github.com/musicbyllm/backend/middleware"
	"github.com/musicbyllm/backend/store"
)

func main() {
	port := getenv("BACKEND_PORT", "8080")
	corsOrigin := getenv("CORS_ORIGIN", "*")
	presetFile := os.Getenv("PRESET_FILE") // empty = no persistence

	s := store.New(presetFile)
	gen := generator.NewAnthropic()
	h := handler.New(s, gen)

	mux := http.NewServeMux()
	mux.HandleFunc("GET /health", h.Health)
	mux.HandleFunc("GET /current-song", h.CurrentSong)
	mux.HandleFunc("POST /presets", h.GeneratePreset)

	log.Printf("backend listening on :%s (CORS origin: %s)", port, corsOrigin)
	log.Fatal(http.ListenAndServe(":"+port, middleware.CORS(corsOrigin, mux)))
}

func getenv(key, fallback string) string {
	if v := os.Getenv(key); v != "" {
		return v
	}
	return fallback
}
```

> Note: The `GET /health` and `POST /presets` route syntax with method prefix requires Go 1.22+.

**Step 3: Verify the whole backend compiles and all tests pass**

```bash
cd backend && go build ./... && go test ./... -v
```

Expected: no build errors, all tests pass.

**Step 4: Smoke test locally (optional)**

```bash
cd backend
ANTHROPIC_API_KEY=<your-key> go run . &
curl http://localhost:8080/health
# → {"status":"ok"}
curl http://localhost:8080/current-song
# → 204 No Content (empty store)
```

**Step 5: Commit**

```bash
git add backend/ && git commit -m "feat: wire backend server with CORS middleware and all routes"
```

---

## Part 2: Svelte SPA

All commands in this section run from `spa/`.

### Task 6: Font and global CSS setup

**Files:**
- Modify: `spa/src/app.html`
- Create: `spa/src/app.css`
- Modify: `spa/src/routes/+layout.svelte`

**Step 1: Add Google Fonts to `spa/src/app.html`**

In the `<head>` block, add before the closing `</head>` tag:

```html
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Space+Grotesk:wght@600;700&display=swap" rel="stylesheet">
```

**Step 2: Create `spa/src/app.css`**

```css
*, *::before, *::after {
  box-sizing: border-box;
  margin: 0;
  padding: 0;
}

:root {
  --color-bg: #ffffff;
  --color-surface: #f7f7f7;
  --color-border: #e0e0e0;
  --color-text: #111111;
  --color-text-muted: #666666;
  --color-accent: #111111;
  --color-accent-text: #ffffff;
  --color-error: #cc0000;
  --color-success-bg: #f0f0f0;
  --radius: 4px;
  --font-heading: 'Space Grotesk', sans-serif;
  --font-body: 'Inter', sans-serif;
}

body {
  font-family: var(--font-body);
  background: var(--color-bg);
  color: var(--color-text);
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 2rem 1rem;
  -webkit-font-smoothing: antialiased;
}

input, button {
  font-family: var(--font-body);
  font-size: 1rem;
}
```

**Step 3: Create or replace `spa/src/routes/+layout.svelte`**

```svelte
<script>
  import '../app.css';
</script>

<slot />
```

**Step 4: Verify dev server still starts**

```bash
cd spa && pnpm dev
```

Open `http://localhost:5173` — should show the default SvelteKit skeleton with the fonts loaded.

**Step 5: Commit**

```bash
git add spa/src/app.html spa/src/app.css spa/src/routes/+layout.svelte
git commit -m "feat: add global CSS and Google Fonts to SPA"
```

---

### Task 7: Main page — form and API wiring

**Files:**
- Create: `spa/src/lib/api.ts`
- Modify: `spa/src/routes/+page.svelte`

**Step 1: Create `spa/src/lib/api.ts`**

```ts
import { PUBLIC_BACKEND_URL } from '$env/static/public';

export interface GenerateRequest {
  song: string;
  artist: string;
  bass_type: string;
}

export interface GenerateResponse {
  summary: string;
  preset: {
    name: string;
    amp: { amp_type: string; gain: number; volume: number };
    drive: { drive_type: string; amount: number };
    eq: { bass: number; treble: number };
  };
}

export async function generatePreset(req: GenerateRequest): Promise<GenerateResponse> {
  const res = await fetch(`${PUBLIC_BACKEND_URL}/presets`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(req),
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `Server error ${res.status}`);
  }
  return res.json();
}
```

**Step 2: Replace `spa/src/routes/+page.svelte`**

```svelte
<script lang="ts">
  import { generatePreset, type GenerateResponse } from '$lib/api';

  let song = '';
  let artist = '';
  let bassType = '';

  type State = 'idle' | 'loading' | 'success' | 'error';
  let state: State = 'idle';
  let result: GenerateResponse | null = null;
  let errorMessage = '';

  async function handleSubmit() {
    if (!song.trim() || !artist.trim()) return;
    state = 'loading';
    errorMessage = '';
    result = null;

    try {
      result = await generatePreset({ song, artist, bass_type: bassType });
      state = 'success';
    } catch (err) {
      errorMessage = err instanceof Error ? err.message : 'Something went wrong';
      state = 'error';
    }
  }
</script>

<main>
  <div class="card">
    <header>
      <h1>musicbyllm</h1>
      <p class="subtitle">Generate your bass tone</p>
    </header>

    <form on:submit|preventDefault={handleSubmit}>
      <div class="field">
        <label for="song">Song</label>
        <input id="song" type="text" bind:value={song} placeholder="e.g. Hysteria" autocomplete="off" />
      </div>

      <div class="field">
        <label for="artist">Artist</label>
        <input id="artist" type="text" bind:value={artist} placeholder="e.g. Muse" autocomplete="off" />
      </div>

      <div class="field">
        <label for="bass-type">Bass type</label>
        <input id="bass-type" type="text" bind:value={bassType} placeholder="e.g. active, passive, fretless" autocomplete="off" />
      </div>

      <button type="submit" disabled={state === 'loading' || !song.trim() || !artist.trim()}>
        {#if state === 'loading'}
          <span class="spinner" aria-hidden="true"></span>
          Generating…
        {:else}
          Generate Preset
        {/if}
      </button>
    </form>

    {#if state === 'success' && result}
      <div class="result" role="status">
        <p class="summary">{result.summary}</p>
        <dl>
          <div><dt>Amp</dt><dd>{result.preset.amp.amp_type}</dd></div>
          <div><dt>Drive</dt><dd>{result.preset.drive.drive_type} · {result.preset.drive.amount}</dd></div>
          <div><dt>Gain</dt><dd>{result.preset.amp.gain}</dd></div>
          <div><dt>Volume</dt><dd>{result.preset.amp.volume}</dd></div>
        </dl>
      </div>
    {/if}

    {#if state === 'error'}
      <p class="error" role="alert">{errorMessage}</p>
    {/if}
  </div>
</main>

<style>
  main {
    width: 100%;
    max-width: 480px;
    margin: 0 auto;
  }

  .card {
    background: #fff;
    border: 1px solid var(--color-border);
    border-radius: var(--radius);
    padding: 2.5rem 2rem;
    box-shadow: 0 2px 16px rgba(0,0,0,0.06);
  }

  header {
    margin-bottom: 2rem;
  }

  h1 {
    font-family: var(--font-heading);
    font-size: 2rem;
    font-weight: 700;
    letter-spacing: -0.02em;
    line-height: 1;
  }

  .subtitle {
    color: var(--color-text-muted);
    font-size: 0.95rem;
    margin-top: 0.4rem;
  }

  form {
    display: flex;
    flex-direction: column;
    gap: 1.25rem;
  }

  .field {
    display: flex;
    flex-direction: column;
    gap: 0.4rem;
  }

  label {
    font-size: 0.85rem;
    font-weight: 500;
    letter-spacing: 0.02em;
    text-transform: uppercase;
    color: var(--color-text-muted);
  }

  input {
    width: 100%;
    padding: 0.75rem 1rem;
    border: 1px solid var(--color-border);
    border-radius: var(--radius);
    background: var(--color-surface);
    color: var(--color-text);
    transition: border-color 0.15s;
  }

  input:focus {
    outline: none;
    border-color: var(--color-accent);
  }

  button {
    margin-top: 0.5rem;
    padding: 0.875rem 1rem;
    background: var(--color-accent);
    color: var(--color-accent-text);
    border: none;
    border-radius: var(--radius);
    font-weight: 600;
    cursor: pointer;
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 0.5rem;
    transition: opacity 0.15s;
  }

  button:disabled {
    opacity: 0.45;
    cursor: not-allowed;
  }

  button:not(:disabled):hover {
    opacity: 0.85;
  }

  .spinner {
    width: 16px;
    height: 16px;
    border: 2px solid rgba(255,255,255,0.3);
    border-top-color: #fff;
    border-radius: 50%;
    animation: spin 0.7s linear infinite;
    display: inline-block;
  }

  @keyframes spin {
    to { transform: rotate(360deg); }
  }

  .result {
    margin-top: 1.75rem;
    padding: 1.25rem;
    background: var(--color-surface);
    border-radius: var(--radius);
    border-left: 3px solid var(--color-accent);
  }

  .summary {
    font-size: 0.95rem;
    line-height: 1.5;
    margin-bottom: 1rem;
  }

  dl {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 0.5rem 1rem;
  }

  dl div {
    display: flex;
    flex-direction: column;
    gap: 0.1rem;
  }

  dt {
    font-size: 0.75rem;
    font-weight: 500;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: var(--color-text-muted);
  }

  dd {
    font-weight: 500;
    font-size: 0.9rem;
  }

  .error {
    margin-top: 1rem;
    color: var(--color-error);
    font-size: 0.9rem;
  }
</style>
```

**Step 3: Add `PUBLIC_BACKEND_URL` to `.env` for local dev**

Create `spa/.env`:

```
PUBLIC_BACKEND_URL=http://localhost:8080
```

> Note: `.env` is already in `spa/.gitignore`. Add `spa/.env.example` with a placeholder for documentation:

Create `spa/.env.example`:
```
PUBLIC_BACKEND_URL=http://localhost:8080
```

**Step 4: Verify the SPA builds**

```bash
cd spa && pnpm build
```

Expected: `spa/build/` contains `index.html`. No TypeScript errors.

**Step 5: Smoke test the UI**

```bash
cd spa && pnpm dev
```

Open `http://localhost:5173`. You should see:
- "musicbyllm" heading in Space Grotesk
- Form with Song / Artist / Bass type fields
- Black "Generate Preset" button (disabled until Song + Artist filled)

**Step 6: Commit**

```bash
git add spa/src/ spa/.env.example
git commit -m "feat: add SPA form with API wiring and black/white styling"
```

---

### Task 8: Final end-to-end smoke test

**Step 1: Start the backend**

```bash
cd backend
ANTHROPIC_API_KEY=<your-key> CORS_ORIGIN=http://localhost:5173 go run .
```

Expected: `backend listening on :8080`

**Step 2: Start the SPA**

In a second terminal:

```bash
cd spa && pnpm dev
```

**Step 3: Test the flow**

1. Open `http://localhost:5173`
2. Fill in Song: "Hysteria", Artist: "Muse", Bass type: "active"
3. Click Generate Preset
4. Verify spinner shows, then result appears with amp type, drive, gain, volume
5. In a third terminal, verify the pedal contract:

```bash
curl http://localhost:8080/current-song | python3 -m json.tool
```

Expected: JSON with `song_name`, `preset` (matching `KatanaPreset.from_json()` structure), and `summary`.

**Step 4: Commit**

```bash
git add -A && git commit -m "docs: add .env.example and verify end-to-end flow"
```
