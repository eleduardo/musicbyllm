# spa

Svelte SPA. A single-page web form that submits a song, artist, and bass type to the backend to generate a Katana Bass 110 preset.

## Local setup

Requires Node.js 18+ and pnpm.

```bash
cd spa
pnpm install
pnpm dev
```

Dev server starts at `http://localhost:5173`. API calls are proxied to the backend at `http://localhost:8080` — make sure the backend is running.

## Environment

By default the SPA targets `http://localhost:8080` via the Vite dev proxy (`vite.config.ts`). For production builds, set the `VITE_API_BASE` environment variable to point at your deployed backend:

```bash
VITE_API_BASE=https://api.example.com pnpm build
```

## Build

```bash
pnpm build      # outputs to dist/
pnpm preview    # preview the production build locally
```

## Stack

- [SvelteKit](https://kit.svelte.dev/) with TypeScript
- Vite for bundling and dev proxy
