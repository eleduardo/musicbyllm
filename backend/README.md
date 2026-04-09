# backend

Go HTTP API. Accepts preset generation requests from the SPA, calls Claude to generate a Boss Katana Bass 110 preset, stores it in memory (or on disk), and serves it to the pedalboard daemon.

## Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/health` | Liveness check — returns `200 OK` |
| `POST` | `/presets` | Generate a preset from song/artist/bass type |
| `GET` | `/current-song` | Return the last generated preset (`204` if none) |

### `POST /presets`

```json
{
  "song": "Hysteria",
  "artist": "Muse",
  "bass_type": "active"
}
```

Response:

```json
{
  "song_name": "Hysteria",
  "summary": "Aggressive, distorted tone with scooped mids...",
  "preset": {
    "name": "Hysteria - Muse",
    "amp": { "amp_type": "MODERN", "gain": 80, "volume": 70, ... },
    "drive": { "drive_type": "BLUES_OD", "amount": 60, ... },
    ...
  }
}
```

## Local setup

```bash
cd backend
export ANTHROPIC_API_KEY=sk-ant-...
go run ./...
```

Server starts on `http://localhost:8080`.

## Environment variables

| Variable | Default | Description |
|----------|---------|-------------|
| `ANTHROPIC_API_KEY` | — | Required. Used by the Anthropic SDK automatically |
| `BACKEND_PORT` | `8080` | Port to listen on |
| `CORS_ORIGIN` | `*` | Value for the `Access-Control-Allow-Origin` header |
| `PRESET_FILE` | _(none)_ | If set, the current preset is persisted to this JSON file and reloaded on startup |

## Tests

```bash
go test ./...
```

## Build

```bash
go build -o bin/backend ./...
./bin/backend
```
