import { describe, it, expect, vi, beforeEach } from 'vitest';
import { generatePreset } from './api';

const mockPresetResponse = {
  summary: 'Warm, punchy tone with mild overdrive',
  preset: {
    name: 'Hysteria',
    amp: { amp_type: 'BASS_CLEAN', gain: 60, volume: 80 },
    drive: { drive_type: 'MILD_OD', amount: 40 },
    eq: { bass: 65, treble: 50 },
  },
};

describe('generatePreset', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('POSTs to /presets and returns parsed JSON on success', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(JSON.stringify(mockPresetResponse), { status: 200 })
    );

    const result = await generatePreset({ song: 'Hysteria', artist: 'Muse', bass_type: 'active' });

    expect(fetch).toHaveBeenCalledWith('http://localhost:8080/presets', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ song: 'Hysteria', artist: 'Muse', bass_type: 'active' }),
    });
    expect(result).toEqual(mockPresetResponse);
  });

  it('throws an error with the response body text when the server returns non-ok', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response('invalid request', { status: 400 })
    );

    await expect(generatePreset({ song: 'X', artist: 'Y', bass_type: '' })).rejects.toThrow(
      'invalid request'
    );
  });

  it('throws a fallback error message when non-ok response body is empty', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response('', { status: 500 })
    );

    await expect(generatePreset({ song: 'X', artist: 'Y', bass_type: '' })).rejects.toThrow(
      'Server error 500'
    );
  });
});
