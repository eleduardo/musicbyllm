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
