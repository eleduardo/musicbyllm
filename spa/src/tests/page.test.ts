import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import Page from '../routes/+page.svelte';

vi.mock('$lib/api', () => ({
  generatePreset: vi.fn(),
}));

import { generatePreset } from '$lib/api';
const mockGeneratePreset = vi.mocked(generatePreset);

const mockResponse = {
  summary: 'Warm punchy tone',
  preset: {
    name: 'Test Preset',
    amp: { amp_type: 'BASS_CLEAN', gain: 60, volume: 80 },
    drive: { drive_type: 'MILD_OD', amount: 40 },
    eq: { bass: 65, treble: 50 },
  },
};

describe('+page.svelte', () => {
  beforeEach(() => {
    vi.resetAllMocks();
  });

  it('renders all form fields and a disabled submit button', () => {
    render(Page);

    expect(screen.getByLabelText('Song')).toBeInTheDocument();
    expect(screen.getByLabelText('Artist')).toBeInTheDocument();
    expect(screen.getByLabelText('Bass type')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /generate preset/i })).toBeDisabled();
  });

  it('enables the submit button when song and artist are filled', async () => {
    const user = userEvent.setup();
    render(Page);

    await user.type(screen.getByLabelText('Song'), 'Hysteria');
    await user.type(screen.getByLabelText('Artist'), 'Muse');

    expect(screen.getByRole('button', { name: /generate preset/i })).not.toBeDisabled();
  });

  it('keeps the button disabled if only song is filled', async () => {
    const user = userEvent.setup();
    render(Page);

    await user.type(screen.getByLabelText('Song'), 'Hysteria');

    expect(screen.getByRole('button', { name: /generate preset/i })).toBeDisabled();
  });

  it('shows success result after a successful submission', async () => {
    mockGeneratePreset.mockResolvedValueOnce(mockResponse);
    const user = userEvent.setup();
    render(Page);

    await user.type(screen.getByLabelText('Song'), 'Hysteria');
    await user.type(screen.getByLabelText('Artist'), 'Muse');
    await user.click(screen.getByRole('button', { name: /generate preset/i }));

    await waitFor(() => {
      expect(screen.getByText('Warm punchy tone')).toBeInTheDocument();
    });

    expect(screen.getByText('BASS_CLEAN')).toBeInTheDocument();
    expect(screen.getByText(/MILD_OD/)).toBeInTheDocument();
  });

  it('shows an error message when the API call fails', async () => {
    mockGeneratePreset.mockRejectedValueOnce(new Error('Server error 500'));
    const user = userEvent.setup();
    render(Page);

    await user.type(screen.getByLabelText('Song'), 'Hysteria');
    await user.type(screen.getByLabelText('Artist'), 'Muse');
    await user.click(screen.getByRole('button', { name: /generate preset/i }));

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent('Server error 500');
    });
  });

  it('calls generatePreset with the correct payload', async () => {
    mockGeneratePreset.mockResolvedValueOnce(mockResponse);
    const user = userEvent.setup();
    render(Page);

    await user.type(screen.getByLabelText('Song'), 'Hysteria');
    await user.type(screen.getByLabelText('Artist'), 'Muse');
    await user.type(screen.getByLabelText('Bass type'), 'active');
    await user.click(screen.getByRole('button', { name: /generate preset/i }));

    await waitFor(() => {
      expect(mockGeneratePreset).toHaveBeenCalledWith({
        song: 'Hysteria',
        artist: 'Muse',
        bass_type: 'active',
      });
    });
  });
});
