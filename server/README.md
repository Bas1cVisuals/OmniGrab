# OmniGrab Web API (Backend for Android & Windows Browsers)

This lightweight, security-hardened **FastAPI + `yt-dlp` + `FFmpeg`** server powers **real 1-click video & audio downloads** on [`omnigrab.bas1cvisuals.online`](https://omnigrab.bas1cvisuals.online/) across both **Android** and **Windows** browsers.

Because GitHub Pages serves static HTML/CSS/JS only, deploying this backend once gives the Web Studio full live extraction, quality selection, and `Content-Disposition: attachment` streaming (so browsers actually **save** the file instead of just opening it in a tab).

---

## Endpoints

| Method | Path | Purpose |
| :--- | :--- | :--- |
| `GET` | `/health` | Service health, `yt-dlp` version, FFmpeg availability & active jobs |
| `POST` | `/api/analyze` | Returns title, uploader, duration, thumbnail & available MP4 quality options |
| `POST` | `/api/download` | Downloads, merges (`FFmpeg`), and streams the file with `attachment` headers, then deletes temp files |
| `GET` | `/api/proxy-download` | SSRF-guarded streaming attachment proxy for direct HTTP media URLs |

---

## Option 1: Deploy on Render (Free Blueprint)

1. Push this repo (already contains `server/render.yaml` & `server/Dockerfile`).
2. Go to [render.com](https://render.com/) → **New** → **Blueprint** → select `Bas1cVisuals/OmniGrab`.
3. Render builds `server/Dockerfile` automatically and gives you an HTTPS URL like:
   `https://omnigrab-web-api.onrender.com`
4. Verify it works by opening `https://omnigrab-web-api.onrender.com/health`.

## Option 2: Deploy on Railway / Fly.io / VPS (Docker)

```bash
cd server
docker build -t omnigrab-web-api .
docker run -p 8000:8000 \
  -e OMNIGRAB_ALLOWED_ORIGINS="https://omnigrab.bas1cvisuals.online,https://bas1cvisuals.online" \
  omnigrab-web-api
```

For **Railway**, point a new service's Root Directory to `server` (`railway.json` is preconfigured).

## Option 3: Local Test (Windows / Linux)

```powershell
cd server
pip install -r requirements.txt
uvicorn app:app --host 127.0.0.1 --port 8000
```

Then check `http://127.0.0.1:8000/health`.

---

## Connect to `omnigrab.bas1cvisuals.online`

### For everyone (recommended after deploying):
Edit `docs/assets/ads-config.js` and set:

```js
window.OMNIGRAB_API = {
  defaultBaseUrl: "https://omnigrab-web-api.onrender.com",
};
```

Push to GitHub and every Android & Windows visitor gets **real 1-click browser downloads** automatically.

### For just your own browser:
Open `https://omnigrab.bas1cvisuals.online/#studio` → **Self-Hosted API & Setup** tab → paste your API base URL → **Save Endpoint**.

---

## Environment Variables

| Variable | Default | Description |
| :--- | :--- | :--- |
| `OMNIGRAB_ALLOWED_ORIGINS` | `https://omnigrab.bas1cvisuals.online,https://bas1cvisuals.online,http://localhost:8000,...` | Comma-separated CORS allowlist |
| `OMNIGRAB_MAX_FILESIZE_MB` | `500` | Maximum download size per request |
| `OMNIGRAB_MAX_CONCURRENT` | `3` | Concurrent `yt-dlp` jobs allowed |
| `OMNIGRAB_RATE_LIMIT_PER_MIN` | `12` | Requests per minute per client IP |
| `OMNIGRAB_TIMEOUT_SECS` | `240` | Per-download subprocess timeout |
| `OMNIGRAB_API_KEY` | *(empty)* | Optional `X-API-Key` secret for private deployments |

---

## Security Notes

- Every URL is validated for `http`/`https` scheme and resolved via DNS to block private, loopback, link-local, and cloud metadata IPs (`169.254.169.254`).
- `yt-dlp` runs with `--ignore-config`, `--no-playlist`, `--max-filesize`, and a mandatory `--` separator before the URL (no flag injection, no shell invocation).
- Dangerous executable extensions (`.exe`, `.bat`, `.ps1`, `.sh`, `.apk`, etc.) are blocked.
- Temporary files live inside an isolated per-request `TemporaryDirectory` deleted automatically after streaming completes.
- Some platforms (notably YouTube) occasionally challenge datacenter IP addresses. If a cloud host gets bot-checked, running this server on your own PC via a Cloudflare Tunnel avoids datacenter blocks completely.
