# VoiceScript — Real-Time Hinglish Speech-to-Text

A full-stack real-time Speech-to-Text (STT) web application built with **FastAPI**, **SQLAlchemy 2.0 + Alembic**, **PostgreSQL / SQLite**, **React + Vite + Tailwind CSS**, and the **Gemini Live API** (with an optional local `faster-whisper` fallback).

Designed specifically to handle **code-mixed Hindi + English (Hinglish)** speech natively—preserving **Devanagari** for Hindi words and **Latin** script for English words without translating.

> **Live Demo:** `[Deployed Frontend URL Placeholder — e.g. https://voicescript.vercel.app]`  
> **API Docs:** `[Deployed Backend URL Placeholder — e.g. https://voicescript-api.onrender.com/docs]`

---

## Architecture

```mermaid
flowchart LR
    Browser["React + Vite Frontend\n(AudioWorklet 16 kHz PCM)"]
    Proxy["Nginx / Vite Dev Proxy"]
    WS["FastAPI WebSocket Proxy\n(/ws/transcribe + Rate Limiter)"]
    REST["FastAPI REST API\n(/api/transcriptions)"]
    Factory["TranscriptionProvider\n(gemini | whisper)"]
    Gemini["Gemini Live API\n(gemini-3.1-flash-live-preview)"]
    Whisper["faster-whisper\n(local fallback)"]
    DB[("PostgreSQL / SQLite\n(SQLAlchemy 2.0 + Alembic)")]

    Browser -- "Binary 16 kHz PCM (ws:// or wss://)" --> Proxy
    Proxy --> WS
    Browser -- "HTTP/JSON CRUD" --> Proxy
    Proxy --> REST
    WS --> Factory
    Factory -- "STT_PROVIDER=gemini" --> Gemini
    Factory -- "STT_PROVIDER=whisper" --> Whisper
    WS -- "Save on Stop" --> DB
    REST --> DB
```

The browser never receives `GEMINI_API_KEY`. All audio is streamed from the browser's `AudioWorklet` to the FastAPI `/ws/transcribe` proxy, which maintains the upstream session with Gemini Live API and persists finalized transcripts to PostgreSQL/SQLite.

---

## Quick Start (Docker Compose)

1. Copy `.env.example` to `.env` and add your free Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey):
   ```bash
   cp .env.example .env
   ```
2. Start PostgreSQL, FastAPI backend, and Nginx-served React frontend:
   ```bash
   docker compose up --build
   ```
3. Open **http://localhost:8080** in your browser.
   - Backend OpenAPI docs: **http://localhost:8001/docs** (mapped to `8001:8000` in `docker-compose.yml`)
   - Health check: **http://localhost:8001/api/health**

---

## Local Development (Without Docker)

### Backend
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate | macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```
Open **http://localhost:5173** (Vite proxies `/api` and `/ws` to `http://localhost:8000`).

---

## Environment Variables

| Variable | Default | Description |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite+aiosqlite:///./stt.db` | Async DB URL (`postgresql+asyncpg://...` or SQLite) |
| `STT_PROVIDER` | `gemini` | Active STT backend: `gemini` or `whisper` |
| `GEMINI_API_KEY` | `""` | Google AI Studio API key (server-side only) |
| `GEMINI_LIVE_MODEL` | `gemini-3.1-flash-live-preview` | Gemini Live native-audio model ID |
| `WHISPER_MODEL_SIZE` | `small` | `faster-whisper` model (`small`, `medium`, etc.) |
| `WHISPER_DEVICE` | `cpu` | Inference device (`cpu` or `cuda`) |
| `WHISPER_COMPUTE_TYPE` | `int8` | CTranslate2 compute type |
| `CORS_ORIGINS` | `http://localhost:5173,...` | Comma-separated allowed origins |
| `WS_RATE_LIMIT_CONNECTIONS` | `10` | Max `/ws/transcribe` connections per IP per window |
| `WS_RATE_LIMIT_WINDOW_SECONDS` | `60` | Sliding window duration in seconds |
| `WS_MAX_SESSION_SECONDS` | `600` | Max single recording duration in seconds |
| `VITE_API_BASE_URL` | `http://localhost:8000` | Frontend REST API base URL (empty for same-origin nginx) |
| `VITE_WS_BASE_URL` | `ws://localhost:8000` | Frontend WebSocket base URL (`wss://` in production) |

---

## API Reference

### REST Endpoints (`/api`)
- `GET /api/health` — Database & active provider health check.
- `GET /api/transcriptions` — Paginated list (`page`, `page_size`, `search`, `language`, `date_from`, `date_to`).
- `POST /api/transcriptions` — Create a new transcription manually.
- `GET /api/transcriptions/{id}` — Retrieve a single transcription by UUID.
- `PUT /api/transcriptions/{id}` — Update title, text, languages, or duration.
- `DELETE /api/transcriptions/{id}` — Delete a transcription.
- Interactive OpenAPI / Swagger UI at `/docs`.

### WebSocket Endpoint
- `WS /ws/transcribe`
  - **Client → Server:**
    - Binary frames: Raw 16-bit little-endian mono PCM at 16,000 Hz.
    - JSON text frames: `{"type": "stop", "title": "...", "duration_seconds": 12.5, "save": true}` or `{"type": "ping"}`.
  - **Server → Client:**
    - `{"type": "status", "status": "ready", "provider": "gemini"}`
    - `{"type": "interim", "delta": "...", "text": "...", "languages": ["hi", "en"]}`
    - `{"type": "final", "text": "...", "languages": ["hi", "en"], "duration_seconds": 12.5, "saved": {...}}`
    - `{"type": "error", "code": "rate_limited|quota_exceeded|auth_error|...", "message": "..."}`

---

## How Multilingual (Hinglish) Handling Works

1. **Audio Capture:** `frontend/public/pcm-processor.js` runs inside an `AudioWorkletNode`, downsampling microphone audio from the browser's hardware rate (e.g., 48 kHz) to **16 kHz mono 16-bit PCM** and streaming 100 ms chunks over WebSocket.
2. **Gemini Live Prompting & Input Transcription:** `GeminiLiveProvider` connects via `google-genai` (`client.aio.live.connect`) with `input_audio_transcription=AudioTranscriptionConfig()` and a system instruction directing the model to act as a silent verbatim listener that writes Hindi words in **Devanagari** (`आज का meeting`) and English words in **Latin** script without translating.
3. **Script Detection:** `detect_languages()` inspects Unicode ranges (`\u0900-\u097F` for Hindi, `[A-Za-z]` for English) to automatically tag `["hi"]`, `["en"]`, or `["hi", "en"]` on every saved transcript.

---

## Deployment (Render + Vercel / Netlify)

### Backend + PostgreSQL on Render
1. Push this repository to GitHub.
2. In Render, create a **Blueprint** from `render.yaml` (provisions a free PostgreSQL database `voicescript-db` and Python web service `voicescript-api`).
3. Set `GEMINI_API_KEY` in the Render dashboard and update `CORS_ORIGINS` to your deployed frontend URL (e.g. `https://voicescript.vercel.app`).
   - Build command: `pip install -r requirements.txt`
   - Start command: `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`

### Frontend on Vercel or Netlify
1. Set the Root Directory to `frontend`.
2. Set environment variables:
   - `VITE_API_BASE_URL=https://voicescript-api.onrender.com`
   - `VITE_WS_BASE_URL=wss://voicescript-api.onrender.com`
3. Deploy (`npm run build`, output `dist`). `vercel.json` and `netlify.toml` handle SPA routing.
4. **HTTPS & `wss://` Requirement:** Browsers block `navigator.mediaDevices.getUserMedia` on insecure HTTP origins (except `localhost`) and block mixed-content `ws://` connections from `https://` pages. Always serve the frontend over **HTTPS** and connect to the backend over **`wss://`**.

---

## Known Limitations
- **Gemini Free Tier Quotas:** Google AI Studio's free tier enforces rate and token-per-minute limits; hitting them triggers a `quota_exceeded` error banner in the UI.
- **In-Memory Rate Limiter:** `SlidingWindowRateLimiter` stores per-IP counters in process memory (suitable for a single-instance deployment; use Redis for multi-worker horizontal scaling).
- **Whisper Fallback Latency:** When `STT_PROVIDER=whisper`, `faster-whisper` buffers ~1.5 s audio windows on CPU rather than sub-second streaming, and requires installing `faster-whisper` + `numpy`.
- **Render Free Tier Cold Starts:** Render's free web service spins down after 15 minutes of inactivity, so the first WebSocket or API request after idle may take ~30–50 seconds.

---

## Troubleshooting
| Issue | Cause | Fix |
| --- | --- | --- |
| `Failed to fetch` on History tab | Missing or mismatched `CORS_ORIGINS` on Render | Set `CORS_ORIGINS` to your Vercel URL (no trailing slash); `*.vercel.app` HTTPS origins are also matched via regex |
| `relation "transcriptions" does not exist` | Alembic migrations did not run before Uvicorn | Ensure Render Start Command is `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`; `lifespan` also creates missing tables as a fallback |
| Transcription stops after 1 sentence | Single-turn `session.receive()` exit | `GeminiLiveSession.receive()` loops across `turn_complete` boundaries until **Stop & Save** is clicked |
| Port `8000` already allocated locally | Another process listening on `8000` | `docker-compose.yml` maps backend to host port `8001` (`http://localhost:8001`) |
