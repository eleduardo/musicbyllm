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

	if raw["song_name"] != "Hysteria" {
		t.Errorf("expected song_name field, got %v", raw)
	}
	if raw["preset"] == nil {
		t.Error("expected preset field")
	}
}
