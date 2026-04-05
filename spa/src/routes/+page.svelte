<script lang="ts">
  import { generatePreset, type GenerateResponse } from '$lib/api';

  let song = $state('');
  let artist = $state('');
  let bassType = $state('');

  type State = 'idle' | 'loading' | 'success' | 'error';
  let state = $state<State>('idle');
  let result = $state<GenerateResponse | null>(null);
  let errorMessage = $state('');

  async function handleSubmit(e: SubmitEvent) {
    e.preventDefault();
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

    <form onsubmit={handleSubmit}>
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
