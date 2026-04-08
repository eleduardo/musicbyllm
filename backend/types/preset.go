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
