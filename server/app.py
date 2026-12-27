"""OmniGrab Web API — Hardened FastAPI backend for browser downloads (Android & Windows).

Provides real metadata extraction, quality selection, and Content-Disposition: attachment
streaming backed by yt-dlp + FFmpeg, with strict SSRF, CLI-injection, rate-limit, and
temp-file cleanup protections mirroring omnigrab/security.py.
"""

from __future__ import annotations

import asyncio
import ipaddress
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from collections import defaultdict, deque
from pathlib import Path
from typing import Any, Deque, Dict, List, Optional, Tuple
from urllib.parse import quote, urlparse

import httpx
from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel, Field
from starlette.background import BackgroundTask

APP_VERSION = "2.0.0"
MAX_URL_LENGTH = 4096
MAX_FILESIZE_MB = max(10, int(os.getenv("OMNIGRAB_MAX_FILESIZE_MB", "500")))
MAX_FILESIZE_BYTES = MAX_FILESIZE_MB * 1024 * 1024
MAX_CONCURRENT = max(1, int(os.getenv("OMNIGRAB_MAX_CONCURRENT", "3")))
RATE_LIMIT_PER_MIN = max(1, int(os.getenv("OMNIGRAB_RATE_LIMIT_PER_MIN", "12")))
JOB_TIMEOUT_SECS = max(30, int(os.getenv("OMNIGRAB_TIMEOUT_SECS", "240")))
API_KEY = os.getenv("OMNIGRAB_API_KEY", "").strip()

DEFAULT_ORIGINS = [
    "https://omnigrab.bas1cvisuals.online",
    "https://bas1cvisuals.online",
    "http://localhost:8000",
    "http://127.0.0.1:8000",
    "http://localhost:5500",
    "http://127.0.0.1:5500",
]
_raw_origins = os.getenv("OMNIGRAB_ALLOWED_ORIGINS", "").strip()
ALLOWED_ORIGINS = (
    [o.strip() for o in _raw_origins.split(",") if o.strip()]
    if _raw_origins
    else DEFAULT_ORIGINS
)

WINDOWS_RESERVED = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}
DANGEROUS_EXTS = {
    ".exe", ".bat", ".cmd", ".com", ".msi", ".msp", ".ps1", ".psm1", ".psd1",
    ".vbs", ".vbe", ".js", ".jse", ".wsf", ".wsh", ".scr", ".pif", ".hta",
    ".jar", ".reg", ".lnk", ".dll", ".sys", ".scf", ".cpl", ".msc", ".appx",
    ".msix", ".inf", ".gadget", ".apk", ".sh",
}
ALLOWED_PRESETS = {
    "best_mp4", "2160p", "1440p", "1080p", "720p", "480p", "360p",
    "mp3_320", "m4a", "flac", "wav",
}
_CONTROL_RE = re.compile(r"[\x00-\x1f\x7f]")
_FORMAT_ID_RE = re.compile(r"^[A-Za-z0-9._+-]{1,40}$")
_TIMESTAMP_RE = re.compile(r"^\d{1,3}(?::[0-5]\d){0,2}(?:\.\d{1,3})?$")

_semaphore = asyncio.Semaphore(MAX_CONCURRENT)
_rate_buckets: Dict[str, Deque[float]] = defaultdict(deque)
_active_jobs = 0
_cached_ytdlp_version: Optional[str] = None
_cached_ffmpeg_available: Optional[bool] = None


# ------------------------------------------------------------------ security helpers
def validate_public_url(url: str) -> str:
    """Validate HTTP(S) syntax and block loopback, private, link-local, and metadata hosts."""
    if not isinstance(url, str):
        raise HTTPException(status_code=400, detail="URL must be a string.")
    u = url.strip()
    if not u or len(u) > MAX_URL_LENGTH:
        raise HTTPException(status_code=400, detail="Invalid or overly long URL.")
    if u.startswith("-") or _CONTROL_RE.search(u) or any(ch.isspace() for ch in u):
        raise HTTPException(status_code=400, detail="URL contains invalid characters.")

    try:
        parsed = urlparse(u)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Malformed URL.") from exc

    if parsed.scheme.lower() not in ("http", "https") or not parsed.hostname:
        raise HTTPException(status_code=400, detail="Only http:// and https:// URLs are allowed.")

    host = parsed.hostname.strip().lower()
    if (
        host in ("localhost", "localhost.localdomain", "metadata.google.internal", "169.254.169.254")
        or host.endswith(".local")
    ):
        raise HTTPException(status_code=403, detail="Target host is not permitted.")

    # Direct IP literal check
    try:
        ip = ipaddress.ip_address(host)
        if not ip.is_global:
            raise HTTPException(status_code=403, detail="Private or reserved IP addresses are blocked.")
        return u
    except ValueError:
        pass

    # DNS resolution check (SSRF guard)
    try:
        infos = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise HTTPException(status_code=400, detail="Could not resolve target hostname.") from exc

    if not infos:
        raise HTTPException(status_code=400, detail="Target hostname did not resolve.")
    for info in infos:
        try:
            ip = ipaddress.ip_address(info[4][0])
        except ValueError:
            continue
        if not ip.is_global:
            raise HTTPException(status_code=403, detail="Target resolves to a non-public IP address.")
    return u


def sanitize_filename(name: str, fallback: str = "omnigrab-download") -> str:
    raw = (name or "").replace("\\", "/").split("/")[-1]
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f\x7f]', "_", raw)
    cleaned = cleaned.replace("..", "_").strip(" .")
    if not cleaned:
        cleaned = fallback

    stem = Path(cleaned).stem
    suffix = Path(cleaned).suffix[:16]
    if stem.upper() in WINDOWS_RESERVED:
        stem = f"_{stem}"
    max_stem = max(1, 140 - len(suffix))
    stem = stem[:max_stem].rstrip(" .") or fallback
    return f"{stem}{suffix}"


def content_disposition_attachment(filename: str) -> str:
    safe = sanitize_filename(filename)
    ascii_fallback = safe.encode("ascii", "ignore").decode("ascii").strip() or "omnigrab-download"
    ascii_fallback = ascii_fallback.replace('"', "")
    utf8_quoted = quote(safe, safe="")
    return f'attachment; filename="{ascii_fallback}"; filename*=UTF-8\'\'{utf8_quoted}'


def validate_timestamp(ts: str) -> str:
    s = (ts or "").strip()
    if not s:
        return ""
    if not _TIMESTAMP_RE.match(s):
        raise HTTPException(status_code=400, detail=f"Invalid timestamp '{s}'. Use SS, MM:SS, or HH:MM:SS.")
    return s


def client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    if fwd:
        return fwd.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def check_rate_limit(request: Request) -> None:
    now = time.monotonic()
    bucket = _rate_buckets[client_ip(request)]
    while bucket and (now - bucket[0]) > 60.0:
        bucket.popleft()
    if len(bucket) >= RATE_LIMIT_PER_MIN:
        raise HTTPException(
            status_code=429,
            detail=f"Rate limit exceeded ({RATE_LIMIT_PER_MIN}/min). Please wait a moment and try again.",
        )
    bucket.append(now)


def require_api_key(x_api_key: Optional[str] = Header(default=None)) -> None:
    if not API_KEY:
        return
    if not x_api_key or x_api_key != API_KEY:
        raise HTTPException(status_code=401, detail="Missing or invalid API key.")


def detect_ytdlp() -> List[str]:
    exe = shutil.which("yt-dlp")
    if exe:
        return [exe]
    return [sys.executable, "-m", "yt_dlp"]


def get_ytdlp_version() -> str:
    global _cached_ytdlp_version
    if _cached_ytdlp_version is not None:
        return _cached_ytdlp_version
    try:
        proc = subprocess.run(
            [*detect_ytdlp(), "--version"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        _cached_ytdlp_version = (proc.stdout or proc.stderr or "unknown").strip().splitlines()[0]
    except Exception:
        _cached_ytdlp_version = "unavailable"
    return _cached_ytdlp_version


def is_ffmpeg_available() -> bool:
    global _cached_ffmpeg_available
    if _cached_ffmpeg_available is None:
        _cached_ffmpeg_available = shutil.which("ffmpeg") is not None
    return _cached_ffmpeg_available


def cleanup_dir(path: str) -> None:
    shutil.rmtree(path, ignore_errors=True)


def run_subprocess_sync(cmd: List[str], timeout: int) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


# ------------------------------------------------------------------ models
class AnalyzeRequest(BaseModel):
    url: str = Field(..., max_length=MAX_URL_LENGTH)


class DownloadRequest(BaseModel):
    url: str = Field(..., max_length=MAX_URL_LENGTH)
    preset: str = Field(default="best_mp4")
    format_id: Optional[str] = Field(default=None, max_length=40)
    trim_start: str = Field(default="", max_length=20)
    trim_end: str = Field(default="", max_length=20)
    embed_subs: bool = False
    embed_metadata: bool = True
    sponsorblock: bool = False


# ------------------------------------------------------------------ app setup
app = FastAPI(
    title="OmniGrab Web API",
    version=APP_VERSION,
    docs_url="/docs",
    redoc_url=None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "X-API-Key"],
    expose_headers=["Content-Disposition", "Content-Length", "X-OmniGrab-Title"],
)


def build_format_selector(preset: str, format_id: Optional[str]) -> Tuple[List[str], Optional[str]]:
    if format_id:
        if not _FORMAT_ID_RE.match(format_id):
            raise HTTPException(status_code=400, detail="Invalid format_id.")
        return ["-f", f"{format_id}+bestaudio/{format_id}/best", "--merge-output-format", "mp4"], None

    if preset == "mp3_320":
        return ["-f", "bestaudio/best", "-x", "--audio-format", "mp3", "--audio-quality", "320K"], "mp3"
    if preset == "m4a":
        return ["-f", "bestaudio/best", "-x", "--audio-format", "m4a"], "m4a"
    if preset == "flac":
        return ["-f", "bestaudio/best", "-x", "--audio-format", "flac"], "flac"
    if preset == "wav":
        return ["-f", "bestaudio/best", "-x", "--audio-format", "wav"], "wav"

    if preset.endswith("p") and preset[:-1].isdigit():
        h = int(preset[:-1])
        selector = (
            f"bv*[height<={h}][ext=mp4]+ba[ext=m4a]/"
            f"bv*[height<={h}]+ba/"
            f"b[height<={h}]/best"
        )
        return ["-f", selector, "--merge-output-format", "mp4"], "mp4"

    return (
        [
            "-f",
            "bv*[ext=mp4]+ba[ext=m4a]/bv*+ba/b[ext=mp4]/best",
            "--merge-output-format",
            "mp4",
        ],
        "mp4",
    )


def summarize_formats(info: Dict[str, Any]) -> List[Dict[str, Any]]:
    raw_formats = info.get("formats") or []
    best_by_height: Dict[int, Dict[str, Any]] = {}
    for fmt in raw_formats:
        vcodec = fmt.get("vcodec") or "none"
        height = fmt.get("height")
        if vcodec == "none" or not isinstance(height, int) or height < 144:
            continue
        size = fmt.get("filesize") or fmt.get("filesize_approx") or 0
        prev = best_by_height.get(height)
        score = (1 if fmt.get("ext") == "mp4" else 0, fmt.get("fps") or 0, size)
        if prev is None or score > prev["_score"]:
            best_by_height[height] = {
                "preset": (
                    "2160p" if height >= 2160 else
                    "1440p" if height >= 1440 else
                    "1080p" if height >= 1080 else
                    "720p" if height >= 720 else
                    "480p" if height >= 480 else
                    "360p"
                ),
                "format_id": str(fmt.get("format_id", "")),
                "label": f"{height}p {str(fmt.get('ext', 'mp4')).upper()}",
                "height": height,
                "fps": fmt.get("fps"),
                "ext": fmt.get("ext") or "mp4",
                "filesize_approx": size or None,
                "kind": "video",
                "_score": score,
            }

    out = [
        {k: v for k, v in item.items() if k != "_score"}
        for _, item in sorted(best_by_height.items(), key=lambda kv: kv[0], reverse=True)
    ]
    return out[:6]


def parse_clean_error(stderr: str) -> str:
    lines = [ln.strip() for ln in (stderr or "").splitlines() if ln.strip()]
    for ln in reversed(lines):
        if "ERROR:" in ln:
            return ln.split("ERROR:", 1)[1].strip()[:260]
    return (lines[-1] if lines else "Could not extract media from this URL.")[:260]


# ------------------------------------------------------------------ routes
@app.api_route("/", methods=["GET", "HEAD"])
async def root() -> Dict[str, Any]:
    return {
        "service": "OmniGrab Web API",
        "version": APP_VERSION,
        "status": "ok",
        "docs": "/docs",
        "health": "/health",
    }


@app.on_event("startup")
async def _warm_versions() -> None:
    await asyncio.to_thread(get_ytdlp_version)
    is_ffmpeg_available()


@app.api_route("/health", methods=["GET", "HEAD"])
async def health() -> Dict[str, Any]:
    return {
        "ok": True,
        "version": APP_VERSION,
        "ytdlp_version": _cached_ytdlp_version or "loading",
        "ffmpeg_available": bool(_cached_ffmpeg_available) if _cached_ffmpeg_available is not None else False,
        "active_jobs": _active_jobs,
        "max_concurrent": MAX_CONCURRENT,
        "max_filesize_mb": MAX_FILESIZE_MB,
    }


@app.post("/api/analyze", dependencies=[Depends(require_api_key)])
async def analyze(payload: AnalyzeRequest, request: Request) -> JSONResponse:
    check_rate_limit(request)
    url = validate_public_url(payload.url)

    cmd = [
        *detect_ytdlp(),
        "--ignore-config",
        "--no-playlist",
        "--no-warnings",
        "--no-color",
        "--dump-single-json",
        "--skip-download",
        "--socket-timeout", "20",
        "--",
        url,
    ]
    try:
        proc = await asyncio.to_thread(run_subprocess_sync, cmd, 60)
    except subprocess.TimeoutExpired as exc:
        raise HTTPException(status_code=504, detail="Metadata extraction timed out.") from exc

    if proc.returncode != 0 or not proc.stdout.strip():
        raise HTTPException(status_code=422, detail=parse_clean_error(proc.stderr))

    try:
        info = json.loads(proc.stdout.strip().splitlines()[-1])
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=502, detail="Extractor returned invalid metadata.") from exc

    return JSONResponse({
        "ok": True,
        "title": info.get("title") or "Untitled media",
        "uploader": info.get("uploader") or info.get("channel") or "",
        "duration": info.get("duration"),
        "thumbnail": info.get("thumbnail") or "",
        "extractor": info.get("extractor_key") or info.get("extractor") or "",
        "webpage_url": info.get("webpage_url") or url,
        "is_live": bool(info.get("is_live")),
        "formats": summarize_formats(info),
    })


@app.post("/api/download", dependencies=[Depends(require_api_key)])
async def download(payload: DownloadRequest, request: Request):
    global _active_jobs
    check_rate_limit(request)
    url = validate_public_url(payload.url)

    preset = (payload.preset or "best_mp4").strip().lower()
    if preset not in ALLOWED_PRESETS:
        raise HTTPException(status_code=400, detail=f"Unsupported preset '{preset}'.")
    t_start = validate_timestamp(payload.trim_start)
    t_end = validate_timestamp(payload.trim_end)

    fmt_args, _ = build_format_selector(preset, payload.format_id)
    tmp_dir = tempfile.mkdtemp(prefix="omnigrab_web_")
    out_template = os.path.join(tmp_dir, "%(title).120B [%(id)s].%(ext)s")

    cmd = [
        *detect_ytdlp(),
        "--ignore-config",
        "--no-playlist",
        "--no-warnings",
        "--no-color",
        "--no-part",
        "--max-filesize", f"{MAX_FILESIZE_MB}M",
        "--socket-timeout", "25",
        "--windows-filenames",
        "-o", out_template,
        *fmt_args,
    ]
    if payload.embed_metadata:
        cmd.append("--embed-metadata")
    if payload.embed_subs:
        cmd.extend(["--write-subs", "--write-auto-subs", "--embed-subs", "--sub-langs", "en.*"])
    if payload.sponsorblock:
        cmd.extend(["--sponsorblock-remove", "default"])
    if t_start or t_end:
        cmd.extend(["--download-sections", f"*{t_start or '0:00'}-{t_end or 'inf'}"])

    cmd.extend(["--", url])

    try:
        async with _semaphore:
            _active_jobs += 1
            try:
                proc = await asyncio.to_thread(run_subprocess_sync, cmd, JOB_TIMEOUT_SECS)
            finally:
                _active_jobs = max(0, _active_jobs - 1)
    except subprocess.TimeoutExpired as exc:
        cleanup_dir(tmp_dir)
        raise HTTPException(status_code=504, detail="Download timed out on server.") from exc
    except Exception:
        cleanup_dir(tmp_dir)
        raise

    if proc.returncode != 0:
        cleanup_dir(tmp_dir)
        raise HTTPException(status_code=422, detail=parse_clean_error(proc.stderr))

    files = [
        p for p in Path(tmp_dir).iterdir()
        if p.is_file() and not p.name.endswith(".part")
    ]
    if not files:
        cleanup_dir(tmp_dir)
        raise HTTPException(
            status_code=422,
            detail=f"No output file created (file may exceed the {MAX_FILESIZE_MB} MB server limit).",
        )

    target = max(files, key=lambda p: p.stat().st_size)
    if target.suffix.lower() in DANGEROUS_EXTS:
        cleanup_dir(tmp_dir)
        raise HTTPException(status_code=403, detail="Executable file types are blocked for safety.")
    if target.stat().st_size > MAX_FILESIZE_BYTES:
        cleanup_dir(tmp_dir)
        raise HTTPException(status_code=413, detail=f"File exceeds {MAX_FILESIZE_MB} MB limit.")

    safe_name = sanitize_filename(target.name)
    return FileResponse(
        path=str(target),
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": content_disposition_attachment(safe_name),
            "X-OmniGrab-Title": quote(safe_name, safe=""),
            "Cache-Control": "no-store",
        },
        background=BackgroundTask(cleanup_dir, tmp_dir),
    )


@app.get("/api/proxy-download", dependencies=[Depends(require_api_key)])
async def proxy_download(
    request: Request,
    url: str = Query(..., max_length=MAX_URL_LENGTH),
    name: str = Query(default="", max_length=160),
):
    """Stream a direct public HTTP media URL with Content-Disposition: attachment (SSRF-guarded)."""
    check_rate_limit(request)
    current = validate_public_url(url)

    # Validate redirects manually to prevent SSRF via 3xx hop to private IPs
    async def iter_stream():
        async with httpx.AsyncClient(follow_redirects=False, timeout=httpx.Timeout(30.0, read=120.0)) as client:
            hop = current
            for _ in range(5):
                async with client.stream("GET", hop, headers={"User-Agent": "OmniGrab-Web/2.0"}) as resp:
                    if resp.status_code in (301, 302, 303, 307, 308):
                        loc = resp.headers.get("location", "")
                        if not loc:
                            raise HTTPException(status_code=502, detail="Redirect missing Location header.")
                        hop = validate_public_url(str(httpx.URL(hop).join(loc)))
                        continue
                    if resp.status_code >= 400:
                        raise HTTPException(status_code=resp.status_code, detail=f"Upstream returned HTTP {resp.status_code}.")
                    cl = resp.headers.get("content-length")
                    if cl and cl.isdigit() and int(cl) > MAX_FILESIZE_BYTES:
                        raise HTTPException(status_code=413, detail=f"File exceeds {MAX_FILESIZE_MB} MB limit.")
                    total = 0
                    async for chunk in resp.aiter_bytes(chunk_size=65536):
                        total += len(chunk)
                        if total > MAX_FILESIZE_BYTES:
                            break
                        yield chunk
                    return

    # Quick pre-check filename before streaming
    guessed = name.strip() or Path(urlparse(current).path).name or "omnigrab-file"
    safe_name = sanitize_filename(guessed)
    if Path(safe_name).suffix.lower() in DANGEROUS_EXTS:
        raise HTTPException(status_code=403, detail="Executable file types are blocked for safety.")

    return StreamingResponse(
        iter_stream(),
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": content_disposition_attachment(safe_name),
            "Cache-Control": "no-store",
        },
    )
