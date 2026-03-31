# Monorepo Refactor Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Restructure the repository into a monorepo with `pedal/`, `backend/`, and `spa/` component directories, moving all existing Python code into `pedal/` without changing any import paths or test behaviour.

**Architecture:** Flat component directories at root. The Python package is moved wholesale — only the directory location changes, nothing inside it. `backend/` and `spa/` are scaffolded as empty stubs ready for Session 2. A top-level `Makefile` delegates to each component.

**Tech Stack:** Python 3.9+ (existing), Go 1.22+ (stub), Node 20+ / pnpm (stub), Make.

---

### Task 1: Move pedal code into `pedal/`

**Files:**
- Create: `pedal/` directory
- Move: `src/` → `pedal/src/`
- Move: `tests/` → `pedal/tests/`
- Move: `pyproject.toml` → `pedal/pyproject.toml`
- Move: `.python-version` → `pedal/.python-version`
- Move: `features/` → `pedal/features/`
- Move: `Makefile` → `pedal/Makefile`

**Step 1: Create the `pedal/` directory and move files**

```bash
mkdir pedal
git mv src pedal/src
git mv tests pedal/tests
git mv pyproject.toml pedal/pyproject.toml
git mv .python-version pedal/.python-version
git mv features pedal/features
git mv Makefile pedal/Makefile
```

**Step 2: Update `pedal/Makefile` — fix venv path**

The current Makefile uses `VENV := musicbyllm` but the actual venv is `.venv`. Update the top of `pedal/Makefile`:

```makefile
VENV := .venv
PYTHON := $(VENV)/bin/python
PIP := $(VENV)/bin/pip
```

Also update the `clean` target to avoid accidentally deleting things above `pedal/`:

```makefile
clean: ## Remove build artifacts
	rm -rf build/ dist/ *.egg-info src/*.egg-info
	find . -maxdepth 4 -type d -name __pycache__ -exec rm -rf {} +
	find . -maxdepth 4 -type f -name '*.pyc' -delete
```

**Step 3: Move the venv**

```bash
mv .venv pedal/.venv
```

> Note: The venv contains absolute paths so it won't work after moving. Recreate it:

```bash
cd pedal
python3 -m venv .venv
.venv/bin/pip install -e ".[dev,pedalboard]"
.venv/bin/pip install ruff mypy
cd ..
```

**Step 4: Verify tests pass**

```bash
cd pedal && .venv/bin/pytest tests/ -v
```

Expected: all tests pass (same count as before the move).

**Step 5: Commit**

```bash
git add pedal/
git add -u   # stage the deletions from old locations
git commit -m "refactor: move pedal code into pedal/ component directory"
```

---

### Task 2: Scaffold `backend/` stub

**Files:**
- Create: `backend/go.mod`
- Create: `backend/main.go`
- Create: `backend/.gitignore`

**Step 1: Create the Go module**

Requires Go 1.22+. Check: `go version`

```bash
mkdir backend
cd backend
go mod init github.com/musicbyllm/backend
cd ..
```

This creates `backend/go.mod`.

**Step 2: Create a minimal `backend/main.go` stub**

```go
package main

import (
	"fmt"
	"log"
	"net/http"
	"os"
)

func main() {
	port := os.Getenv("BACKEND_PORT")
	if port == "" {
		port = "8080"
	}
	http.HandleFunc("/health", func(w http.ResponseWriter, r *http.Request) {
		fmt.Fprintln(w, `{"status":"ok"}`)
	})
	log.Printf("backend listening on :%s", port)
	log.Fatal(http.ListenAndServe(":"+port, nil))
}
```

**Step 3: Verify it compiles**

```bash
cd backend && go build ./... && cd ..
```

Expected: no output (success). A `backend` binary may appear — it's in `.gitignore`.

**Step 4: Create `backend/.gitignore`**

```
backend
*.env
```

**Step 5: Commit**

```bash
git add backend/
git commit -m "feat: scaffold backend Go module stub"
```

---

### Task 3: Scaffold `spa/` stub

**Files:**
- Create: `spa/` (SvelteKit project)

**Step 1: Scaffold SvelteKit**

Requires Node 20+ and pnpm. Check: `node --version && pnpm --version`

If pnpm is not installed: `npm install -g pnpm`

```bash
pnpm create svelte@latest spa
```

When prompted, choose:
- Template: **Skeleton project**
- Type checking: **Yes, using TypeScript syntax**
- Add-ons: **none** (no ESLint, Prettier, Playwright, Vitest for now)

**Step 2: Install dependencies and static adapter**

```bash
cd spa
pnpm install
pnpm add -D @sveltejs/adapter-static
cd ..
```

**Step 3: Configure static adapter in `spa/svelte.config.js`**

Replace the generated `svelte.config.js` with:

```js
import adapter from '@sveltejs/adapter-static';
import { vitePreprocess } from '@sveltejs/vite-plugin-svelte';

/** @type {import('@sveltejs/kit').Config} */
const config = {
  preprocess: vitePreprocess(),
  kit: {
    adapter: adapter({
      pages: 'build',
      assets: 'build',
      fallback: 'index.html',
      precompress: false,
      strict: true
    })
  }
};

export default config;
```

**Step 4: Add `spa/src/routes/+layout.ts` to enable static rendering**

Create `spa/src/routes/+layout.ts`:

```ts
export const prerender = true;
export const ssr = false;
```

**Step 5: Verify it builds**

```bash
cd spa && pnpm build && cd ..
```

Expected: `spa/build/` directory created with `index.html`.

**Step 6: Add `spa/.gitignore` entries**

Append to `spa/.gitignore` (it will already exist after scaffold):

```
.env
.env.local
.env.*.local
```

**Step 7: Commit**

```bash
git add spa/
git commit -m "feat: scaffold spa SvelteKit stub with static adapter"
```

---

### Task 4: Top-level Makefile

**Files:**
- Create: `Makefile` (at repo root)

**Step 1: Write the top-level `Makefile`**

```makefile
.PHONY: pedal-test pedal-check backend-build backend-test spa-dev spa-build help

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

pedal-test: ## Run pedal Python tests
	cd pedal && .venv/bin/pytest tests/ -v

pedal-check: ## Run pedal lint, typecheck, and tests
	cd pedal && $(MAKE) check

backend-build: ## Build the Go backend binary
	cd backend && go build -o bin/backend ./...

backend-test: ## Run Go backend tests
	cd backend && go test ./...

spa-dev: ## Start the SPA dev server
	cd spa && pnpm dev

spa-build: ## Build the SPA for production
	cd spa && pnpm build
```

**Step 2: Verify top-level targets work**

```bash
make pedal-test
```

Expected: all pedal tests pass.

```bash
make backend-build
```

Expected: `backend/bin/backend` binary created (or no error if you adjust the output path).

**Step 3: Commit**

```bash
git add Makefile
git commit -m "feat: add top-level Makefile delegating to pedal/backend/spa"
```

---

### Task 5: Update `CLAUDE.md` and `README.md`

**Files:**
- Modify: `CLAUDE.md`
- Modify: `README.md`

**Step 1: Update `CLAUDE.md` — Repository Structure section**

Replace the existing `## Repository Structure` section with:

```markdown
## Repository Structure

- `pedal/` — Python package for the Katana Bass 110 CLI and Raspberry Pi pedalboard daemon.
  - `pedal/src/katana_bass/` — core Python package (MIDI, SysEx builder, presets, pedalboard daemon)
  - `pedal/tests/` — unit tests (run with `pytest` from `pedal/`)
  - `pedal/features/` — feature documentation for the Katana Bass 110
- `backend/` — Go HTTP API. Accepts preset generation requests from the SPA, calls an LLM, stores the result, and serves it to the pedal via `GET /current-song`.
- `spa/` — Svelte SPA. Single-page form that submits song/artist/bass type to the backend to generate a preset.
- `messages/katana/bass110/` — Reverse-engineered MIDI SysEx message definitions for the Katana Bass 110.
- `docs/plans/` — design documents and implementation plans.
```

**Step 2: Update `README.md` — Installation section**

Add a new **Monorepo** section near the top, and update the installation instructions to reference `pedal/`:

Replace any references to `src/`, `tests/`, or root-level `pyproject.toml` with `pedal/src/`, `pedal/tests/`, `pedal/pyproject.toml`.

The venv setup becomes:
```bash
cd pedal
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev,pedalboard]"
```

**Step 3: Commit**

```bash
git add CLAUDE.md README.md
git commit -m "docs: update CLAUDE.md and README for monorepo structure"
```

---

### Task 6: Final verification

**Step 1: Run full pedal test suite from repo root**

```bash
make pedal-test
```

Expected: all tests pass.

**Step 2: Verify backend builds**

```bash
make backend-build
```

Expected: no errors.

**Step 3: Verify SPA builds**

```bash
make spa-build
```

Expected: `spa/build/` directory exists with `index.html`.

**Step 4: Check git status is clean**

```bash
git status
```

Expected: `nothing to commit, working tree clean`
