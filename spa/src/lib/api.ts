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
