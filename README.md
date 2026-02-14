# Japa Voice Counter

Mobile-first Progressive Web App (PWA) for iPhone/Safari with voice-assisted mantra counting.

## What is included

- `frontend/`: Installable PWA shell (offline-capable for manual tapping)
- `backend/`: Node.js transcription API (`POST /api/transcribe`) using OpenAI server-side
- Voice counting guardrails: confidence threshold, noise gate, cooldown, per-minute cap, per-chunk cap, optional multi-count
- IndexedDB persistence for runtime state + sessions
- Exports: sessions JSON, sessions CSV, daily totals CSV
- Automated tests for cooldown, 108 rollover, state restore, parsing edge cases

## Folder layout

```text
/frontend
/backend
README.md
```

## Prerequisites

- Node.js 20+ (tested with Node 24)
- OpenAI API key for voice transcription
- HTTPS deployment for microphone access on iPhone

## Local development (copy/paste)

### 1) Backend

Open terminal A:

```powershell
cd C:\Users\dj1je\japa-voice-counter\backend
cmd /c npm install
copy .env.example .env
```

Edit `.env` and set your real key:

```env
OPENAI_API_KEY=YOUR_REAL_KEY
PORT=8787
TRANSCRIBE_MODEL=gpt-4o-mini-transcribe
```

Run backend:

```powershell
cmd /c npm run dev
```

Health check:

```powershell
curl http://localhost:8787/api/health
```

### 2) Frontend (optional separate dev server)

The backend now serves `../frontend` directly, so easiest local URL is:

```text
http://localhost:8787
```

If you still run frontend separately:

```powershell
cd C:\Users\dj1je\japa-voice-counter\frontend
python -m http.server 8080
```

Then set `Backend URL` in Calibration to `http://localhost:8787`.

## Run tests

```powershell
cd C:\Users\dj1je\japa-voice-counter\frontend
cmd /c npm test
```

## iPhone usage

- Open deployed frontend URL in **Safari**.
- Allow microphone permission.
- For install: tap **Share** -> **Add to Home Screen**.
- If not installed/standalone, app shows in-app install instructions.
- Manual `+1` mode works offline.
- Voice mode needs network and shows online/offline status.

## Deployment

## Single-service deploy (recommended)

Deploy the **repo root** as one Node service; backend serves both API + PWA files.

For Render:

1. New Web Service from this project.
2. Root Directory: `backend`
3. Build Command: `npm install`
4. Start Command: `npm start`
5. Env vars: `OPENAI_API_KEY`, optional `TRANSCRIBE_MODEL`
6. Open the Render URL on iPhone (no extra frontend deploy needed).

## Backend-only options

### Render

1. Create a new Web Service from `backend/`.
2. Build command: `npm install`
3. Start command: `npm start`
4. Set env vars: `OPENAI_API_KEY`, optional `TRANSCRIBE_MODEL`.

### Fly.io

- Deploy `backend/` with `fly launch` then `fly deploy`.
- Set secret: `fly secrets set OPENAI_API_KEY=...`.

### Google Cloud Run

- Containerize `backend/` and deploy Cloud Run service.
- Set env var `OPENAI_API_KEY`.

## Frontend-only options

### Cloudflare Pages / Netlify / GitHub Pages

- Publish the `frontend/` directory as static site.
- Set backend URL in app Calibration after opening the site.

## API contract

### `POST /api/transcribe`

- Multipart form-data field: `audio` (blob/file)
- Response JSON:

```json
{
  "transcript": "hare krishna ...",
  "confidence": 0.73,
  "duration": 23.9
}
```

Notes:

- File size limit: 4 MB
- API rate limit: 40 requests/minute per IP
- Confidence is a proxy from segment logprobs when available; fallback heuristic otherwise

## Counting behavior

- Audio recorded in ~24 second chunks while listening
- Increment only when transcript contains configured mantra(s)
- Applies confidence threshold and noise gate
- Cooldown blocks fast repeats (`default 2.5s`)
- Per-minute and per-chunk caps prevent runaway counts
- Multi-count per chunk is optional (`off` by default)
- Evidence log stores timestamp, transcript snippet, confidence, applied increments

## Important iOS/PWA notes

- Web Speech Recognition API is not used.
- Voice mode uses `MediaRecorder` + backend transcription.
- HTTPS is required on iPhone for microphone in production.
