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

func TestParseGeneratorResponse_WithCodeFence(t *testing.T) {
	raw := "```json\n" + `{
		"preset": {
			"name": "Test",
			"amp": {"amp_type": "FLAT", "gain": 50, "volume": 50},
			"eq": {"bass": 50, "low_mid": 50, "high_mid": 50, "treble": 50, "low_mid_freq": 14, "high_mid_freq": 21},
			"compressor": {"mode": "COMP", "comp_type": "BOSS_COMP", "sustain": 50, "attack": 50, "tone": 0, "level": 50},
			"drive": {"drive_type": "BLUES_OD", "amount": 50, "bottom": 50, "tone": 0, "level": 50, "direct_mix": 50},
			"padding": false,
			"shape_enabled": false
		},
		"summary": "Flat tone"
	}` + "\n```"

	preset, summary, err := generator.ParseResponse(raw)
	if err != nil {
		t.Fatalf("expected no error with code fence, got: %v", err)
	}
	if preset.Amp.AmpType != "FLAT" {
		t.Errorf("expected FLAT, got %s", preset.Amp.AmpType)
	}
	if summary != "Flat tone" {
		t.Errorf("expected 'Flat tone', got %s", summary)
	}
}
