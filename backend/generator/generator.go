package generator

import (
	"context"
	"encoding/json"
	"fmt"
	"strings"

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

// stripFences removes markdown code fences that LLMs sometimes add despite instructions not to.
func stripFences(s string) string {
	s = strings.TrimSpace(s)
	if strings.HasPrefix(s, "```") {
		// Remove opening fence line (e.g. "```json" or "```")
		if idx := strings.Index(s, "\n"); idx != -1 {
			s = s[idx+1:]
		}
		// Remove closing fence
		if idx := strings.LastIndex(s, "```"); idx != -1 {
			s = s[:idx]
		}
	}
	return strings.TrimSpace(s)
}

// ParseResponse parses the raw LLM text response into a Preset and summary.
// Exported for testing without real API calls.
func ParseResponse(raw string) (*types.Preset, string, error) {
	raw = stripFences(raw)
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
