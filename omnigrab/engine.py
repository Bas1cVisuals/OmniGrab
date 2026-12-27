"""Hardened media engine wrapping yt-dlp, ffmpeg, and safe direct HTTP fallback."""

from __future__ import annotations

import json
import mimetypes
import os
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path
from typing import Callable, List, Optional, Tuple
from urllib.parse import unquote, urljoin, urlparse

import requests

from .config import (
    PRESET_BY_ID,
    AppSettings,
    find_ffmpeg,
    find_ytdlp,
    format_bytes,
    format_eta,
)
from .models import DownloadTask, FormatOption, MediaInfo
from .security import (
    MAX_CLIPBOARD_SCAN,
    ensure_within_directory,
    filter_extra_args,
    is_safe_redirect_target,
    redact_command,
    redact_url,
    sanitize_filename,
    strip_ansi,
    validate_filename_template,
    validate_proxy_url,
    validate_rate_limit,
    validate_timestamp,
    validate_url,
)

URL_REGEX = re.compile(r"https?://[^\s<>\"'`]+", re.IGNORECASE)
_FORMAT_ID_RE = re.compile(r"^[A-Za-z0-9._+-]{1,64}$")
_SAFE_SUB_LANG_RE = re.compile(r"^[A-Za-z0-9.*,_-]{1,64}$")

DIRECT_MEDIA_EXTS = {
    ".mp4", ".mkv", ".webm", ".mov", ".avi", ".flv", ".wmv", ".m4v", ".ts",
    ".mp3", ".m4a", ".aac", ".flac", ".wav", ".ogg", ".opus", ".wma",
    ".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".avif",
    ".zip", ".rar", ".7z", ".pdf",
}

CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0
MAX_REDIRECTS = 8
MAX_FILE_BYTES_DEFAULT = 25 * 1024 * 1024 * 1024  # 25 GB safety ceiling


def _subprocess_kwargs() -> dict:
    kwargs: dict = {"shell": False}
    if os.name == "nt":
        kwargs["creationflags"] = CREATE_NO_WINDOW
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = 0
        kwargs["startupinfo"] = si
    return kwargs


def extract_urls(text: str, max_chars: int = 200_000) -> List[str]:
    """Extract unique validated HTTP(S) URLs from pasted text or file contents."""
    if not text:
        return []
    sample = text[:max_chars]
    seen = set()
    urls: List[str] = []
    for match in URL_REGEX.findall(sample):
        cleaned = match.rstrip(".,;:!)]}>\"'")
        if cleaned and cleaned not in seen and validate_url(cleaned):
            seen.add(cleaned)
            urls.append(cleaned)
    return urls


def extract_single_clipboard_url(text: str) -> Optional[str]:
    if not text or len(text) > MAX_CLIPBOARD_SCAN:
        return None
    urls = extract_urls(text, max_chars=MAX_CLIPBOARD_SCAN)
    return urls[0] if len(urls) == 1 else None


def is_valid_url(text: str) -> bool:
    return validate_url(text)


def is_likely_direct_file(url: str) -> bool:
    if not validate_url(url):
        return False
    try:
        path = unquote(urlparse(url).path).lower()
        return any(path.endswith(ext) for ext in DIRECT_MEDIA_EXTS)
    except Exception:
        return False


def _safe_http_request(
    method: str,
    url: str,
    *,
    headers: dict,
    timeout: int = 20,
    stream: bool = False,
    proxies: Optional[dict] = None,
    block_private: bool = False,
) -> requests.Response:
    """Perform HTTP request with manual redirect validation against SSRF/scheme downgrade."""
    current = url
    for _ in range(MAX_REDIRECTS + 1):
        if not is_safe_redirect_target(current, block_private=block_private):
            raise ValueError(f"Blocked unsafe URL or redirect target: {redact_url(current)}")
        resp = requests.request(
            method,
            current,
            headers=headers,
            timeout=timeout,
            stream=stream,
            proxies=proxies,
            allow_redirects=False,
        )
        if resp.status_code in (301, 302, 303, 307, 308):
            loc = resp.headers.get("Location")
            resp.close()
            if not loc:
                raise ValueError("Redirect response missing Location header.")
            current = urljoin(current, loc)
            continue
        return resp
    raise ValueError("Too many HTTP redirects.")


def _filename_from_response(url: str, resp: requests.Response) -> str:
    cd = resp.headers.get("Content-Disposition", "")
    if cd:
        match = re.search(r"filename\*=UTF-8''([^;\r\n]+)", cd, re.IGNORECASE)
        if match:
            return sanitize_filename(unquote(match.group(1)))
        match = re.search(r'filename="?([^";\r\n]+)"?', cd, re.IGNORECASE)
        if match:
            return sanitize_filename(match.group(1))
    path_name = unquote(Path(urlparse(url).path).name)
    if path_name and "." in path_name:
        return sanitize_filename(path_name)
    ctype = (resp.headers.get("Content-Type") or "").split(";")[0].strip().lower()
    ext = mimetypes.guess_extension(ctype) or ".bin"
    if not ext.startswith("."):
        ext = f".{ext}"
    base = sanitize_filename(path_name or urlparse(url).netloc or "download")
    return base if base.lower().endswith(ext.lower()) else sanitize_filename(f"{base}{ext}")


def _unique_dest(out_dir: Path, filename: str, no_overwrites: bool) -> Path:
    dest = out_dir / sanitize_filename(filename)
    if not ensure_within_directory(out_dir, dest):
        raise ValueError("Resolved output path escapes the configured download folder.")
    if no_overwrites and dest.exists():
        stem, suffix = dest.stem, dest.suffix
        for i in range(1, 10000):
            candidate = out_dir / f"{stem} ({i}){suffix}"
            if ensure_within_directory(out_dir, candidate) and not candidate.exists():
                return candidate
        raise RuntimeError("Could not allocate a unique filename.")
    return dest


def get_tool_version(exe_path: Optional[str], args: List[str]) -> str:
    if not exe_path or not Path(exe_path).is_file():
        return "Not found"
    try:
        proc = subprocess.run(
            [exe_path, *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
            **_subprocess_kwargs(),
        )
        out = strip_ansi(proc.stdout or proc.stderr or "").strip().splitlines()
        return out[0][:100] if out else "Installed"
    except Exception as exc:
        return f"Error: {exc}"


def list_extractors(settings: AppSettings) -> List[str]:
    ytdlp = find_ytdlp(settings.ytdlp_path)
    if not ytdlp:
        return []
    try:
        proc = subprocess.run(
            [ytdlp, "--no-color", "--list-extractors"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=20,
            **_subprocess_kwargs(),
        )
        return [ln.strip() for ln in strip_ansi(proc.stdout or "").splitlines() if ln.strip()]
    except Exception:
        return []


def update_ytdlp(settings: AppSettings, log_cb: Callable[[str], None]) -> Tuple[bool, str]:
    ytdlp = find_ytdlp(settings.ytdlp_path)
    if not ytdlp:
        return False, "yt-dlp executable not found."

    def _run(cmd: List[str]) -> Tuple[int, str]:
        log_cb(f"$ {redact_command(cmd)}")
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=180,
            **_subprocess_kwargs(),
        )
        combined = strip_ansi((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
        for line in combined.splitlines():
            log_cb(line)
        return proc.returncode, combined

    try:
        code, out = _run([ytdlp, "--no-color", "-U"])
        if code == 0:
            return True, out.splitlines()[-1] if out else "yt-dlp updated."
        if "winget" in out.lower() or "package manager" in out.lower():
            winget = shutil.which("winget") or shutil.which("winget.exe")
            if not winget:
                return False, "yt-dlp is managed by WinGet, but winget.exe was not found on PATH."
            log_cb("Attempting update via WinGet...")
            w_code, w_out = _run(
                [
                    winget,
                    "upgrade",
                    "--id",
                    "yt-dlp.yt-dlp",
                    "-e",
                    "--accept-source-agreements",
                    "--accept-package-agreements",
                ]
            )
            if w_code == 0 or "No available upgrade" in w_out:
                return True, "yt-dlp is up to date (via WinGet)."
            return False, w_out.splitlines()[-1] if w_out else "WinGet upgrade failed."
        return False, out.splitlines()[-1] if out else "Update failed."
    except Exception as exc:
        return False, str(exc)


def _apply_common_args(
    cmd: List[str],
    settings: AppSettings,
    cookies_browser: Optional[str] = None,
    cookies_file: Optional[str] = None,
) -> None:
    browser = cookies_browser if cookies_browser is not None else settings.cookies_browser
    cfile = cookies_file if cookies_file is not None else settings.cookies_file

    if cfile and Path(cfile).is_file():
        cmd.extend(["--cookies", str(Path(cfile).resolve())])
    elif browser and browser != "None" and browser.isalpha():
        cmd.extend(["--cookies-from-browser", browser])

    proxy = validate_proxy_url(settings.proxy)
    if proxy:
        cmd.extend(["--proxy", proxy])

    ua = (settings.user_agent or "").strip()
    if ua and not ua.startswith("-") and "\n" not in ua and "\r" not in ua:
        cmd.extend(["--user-agent", ua[:256]])

    cmd.extend(["--no-color", "--no-warnings", "--ignore-config", "--encoding", "utf-8"])


def _probe_direct_url(url: str, proxy: str = "") -> Optional[MediaInfo]:
    if not validate_url(url):
        return None
    proxies = {"http": proxy, "https": proxy} if proxy else None
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    try:
        resp = _safe_http_request("HEAD", url, headers=headers, timeout=12, proxies=proxies)
        if resp.status_code >= 400:
            resp.close()
            resp = _safe_http_request("GET", url, headers=headers, timeout=12, stream=True, proxies=proxies)
        try:
            if resp.status_code >= 400:
                return None
            name = _filename_from_response(url, resp)
            clen = resp.headers.get("Content-Length")
            size = int(clen) if clen and clen.isdigit() else None
            ext = Path(name).suffix.lstrip(".").lower() or "bin"
            return MediaInfo(
                url=url,
                title=name,
                extractor=urlparse(url).netloc or "Direct HTTP",
                uploader=urlparse(url).netloc or "",
                thumbnail_url=url if ext in {"jpg", "jpeg", "png", "webp", "gif"} else "",
                webpage_url=url,
                is_direct_file=True,
                formats=[
                    FormatOption(
                        format_id="direct",
                        ext=ext,
                        resolution="Direct File",
                        filesize=size,
                        is_video=ext in {"mp4", "mkv", "webm", "mov", "avi"},
                        is_audio=ext in {"mp3", "m4a", "flac", "wav", "ogg", "opus"},
                        has_both=ext in {"mp4", "mkv", "webm", "mov", "avi"},
                    )
                ],
            )
        finally:
            resp.close()
    except Exception:
        return None


def analyze_url(
    url: str,
    settings: AppSettings,
    cookies_browser: Optional[str] = None,
    cookies_file: Optional[str] = None,
) -> MediaInfo:
    """Inspect a URL safely via yt-dlp JSON dump (with direct HTTP fallback)."""
    url = (url or "").strip()
    if not validate_url(url):
        raise ValueError("Please enter a valid http:// or https:// URL.")

    proxy = validate_proxy_url(settings.proxy)
    ytdlp = find_ytdlp(settings.ytdlp_path)
    if not ytdlp:
        direct = _probe_direct_url(url, proxy=proxy)
        if direct:
            return direct
        raise RuntimeError("yt-dlp was not found. Configure its path in Settings.")

    cmd = [ytdlp, "--dump-single-json", "--no-download", "--flat-playlist"]
    _apply_common_args(cmd, settings, cookies_browser, cookies_file)
    # Separator '--' guarantees URL can never be interpreted as a CLI flag
    cmd.extend(["--", url])

    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
        **_subprocess_kwargs(),
    )

    if proc.returncode != 0 or not (proc.stdout or "").strip():
        err = strip_ansi(proc.stderr or proc.stdout or "Failed to analyze URL").strip()
        if "unsupported url" in err.lower() or is_likely_direct_file(url):
            direct = _probe_direct_url(url, proxy=proxy)
            if direct:
                return direct
        raise RuntimeError(err.splitlines()[-1][:300])

    raw_line = (proc.stdout or "").strip().splitlines()[-1]
    data = json.loads(raw_line)
    is_playlist = data.get("_type") == "playlist"
    entries = data.get("entries") or []

    formats: List[FormatOption] = []
    heights_set = set()
    for f in data.get("formats") or []:
        fid = str(f.get("format_id", "")).strip()
        if not fid or not _FORMAT_ID_RE.match(fid):
            continue
        vcodec = str(f.get("vcodec") or "none")
        acodec = str(f.get("acodec") or "none")
        is_video = vcodec != "none"
        is_audio = acodec != "none"
        if not is_video and not is_audio:
            continue
        height = int(f.get("height") or 0)
        width = int(f.get("width") or 0)
        if is_video and height > 0:
            heights_set.add(height)
        fsize = f.get("filesize") or f.get("filesize_approx")
        formats.append(
            FormatOption(
                format_id=fid,
                ext=str(f.get("ext") or "")[:12],
                resolution=str(f.get("resolution") or (f"{width}x{height}" if width and height else "")),
                height=height,
                width=width,
                fps=float(f.get("fps") or 0),
                vcodec=vcodec,
                acodec=acodec,
                abr=float(f.get("abr") or 0),
                tbr=float(f.get("tbr") or 0),
                filesize=float(fsize) if fsize else None,
                note=str(f.get("format_note") or "")[:40],
                is_video=is_video,
                is_audio=is_audio,
                has_both=is_video and is_audio,
            )
        )

    formats.sort(
        key=lambda x: (1 if x.is_video else 0, x.height, x.fps, 1 if x.has_both else 0, x.tbr or x.abr),
        reverse=True,
    )

    thumb = data.get("thumbnail") or ""
    if not thumb and data.get("thumbnails"):
        thumb = data["thumbnails"][-1].get("url", "")
    if not thumb and is_playlist and entries:
        first_e = entries[0] or {}
        if first_e.get("thumbnails"):
            thumb = first_e["thumbnails"][-1].get("url", "")
    if not validate_url(thumb):
        thumb = ""

    return MediaInfo(
        url=url,
        title=str(data.get("title") or data.get("id") or redact_url(url))[:300],
        extractor=str(data.get("extractor_key") or data.get("extractor") or urlparse(url).netloc)[:64],
        uploader=str(data.get("uploader") or data.get("channel") or data.get("uploader_id") or "")[:120],
        duration=data.get("duration"),
        view_count=data.get("view_count"),
        thumbnail_url=thumb,
        is_playlist=is_playlist,
        playlist_count=int(data.get("playlist_count") or len(entries)),
        webpage_url=data.get("webpage_url") or url,
        description=str(data.get("description") or "")[:400],
        formats=formats,
        available_heights=sorted(heights_set, reverse=True),
    )


def _format_selector_for_task(task: DownloadTask) -> List[str]:
    cfid = (task.custom_format_id or "").strip()
    if cfid and cfid != "direct":
        if not _FORMAT_ID_RE.match(cfid):
            raise ValueError(f"Invalid format ID: {cfid}")
        return ["-f", f"{cfid}+bestaudio/{cfid}/best", "--merge-output-format", "mp4"]

    preset = PRESET_BY_ID.get(task.preset_id, PRESET_BY_ID["best_mp4"])
    if preset.kind == "audio":
        return [
            "-f", "bestaudio/best",
            "-x",
            "--audio-format", preset.audio_format or "mp3",
            "--audio-quality", preset.audio_quality or "0",
        ]

    if preset.kind == "best":
        return ["-f", "bv*+ba/b", "--merge-output-format", "mkv"]

    if preset.height:
        h = int(preset.height)
        return [
            "-f",
            f"bv*[height<={h}][ext=mp4]+ba[ext=m4a]/bv*[height<={h}]+ba/b[height<={h}][ext=mp4]/b[height<={h}]/best",
            "--merge-output-format", "mp4",
        ]

    return [
        "-f",
        "bv*[ext=mp4]+ba[ext=m4a]/bv*+ba/b[ext=mp4]/best",
        "--merge-output-format", "mp4",
    ]


def build_download_command(
    task: DownloadTask,
    settings: AppSettings,
    on_warning: Optional[Callable[[str], None]] = None,
) -> List[str]:
    """Build a hardened, injection-safe yt-dlp command list."""
    if not validate_url(task.url):
        raise ValueError("Invalid or unsafe URL.")

    ytdlp = find_ytdlp(settings.ytdlp_path)
    if not ytdlp:
        raise RuntimeError("yt-dlp executable not found.")

    out_dir = Path(task.output_dir or settings.output_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    template = validate_filename_template(settings.filename_template)
    if task.download_playlist and settings.create_playlist_subfolder:
        out_tmpl = str(out_dir / "%(playlist_title,title).100B" / template)
    else:
        out_tmpl = str(out_dir / template)

    cmd = [ytdlp, "--newline", "--progress", "--windows-filenames"]
    cmd.extend(_format_selector_for_task(task))

    ffmpeg = find_ffmpeg(settings.ffmpeg_path)
    if ffmpeg:
        cmd.extend(["--ffmpeg-location", str(Path(ffmpeg).parent)])

    cmd.extend(["-o", out_tmpl])

    if settings.no_overwrites:
        cmd.append("--no-overwrites")
    if settings.restrict_filenames:
        cmd.append("--restrict-filenames")

    cmd.append("--yes-playlist" if task.download_playlist else "--no-playlist")

    frags = max(1, min(32, int(settings.concurrent_fragments or 8)))
    cmd.extend(["-N", str(frags)])

    rate = validate_rate_limit(settings.rate_limit)
    if rate:
        cmd.extend(["-r", rate])

    if task.embed_metadata:
        cmd.append("--embed-metadata")
    if task.embed_thumbnail:
        preset = PRESET_BY_ID.get(task.preset_id)
        if not (preset and preset.audio_format == "wav"):
            cmd.append("--embed-thumbnail")
    if task.embed_subtitles:
        sub_lang = (settings.subtitle_lang or "en.*").strip()
        if not _SAFE_SUB_LANG_RE.match(sub_lang):
            sub_lang = "en.*"
        cmd.extend(["--write-subs", "--write-auto-subs", "--sub-langs", sub_lang, "--embed-subs"])
    if task.sponsorblock_remove:
        cmd.extend(["--sponsorblock-remove", "default"])
    if task.split_chapters:
        cmd.append("--split-chapters")

    # Strictly validated clip trim timestamps
    ok_s, ts_start = validate_timestamp(task.trim_start)
    ok_e, ts_end = validate_timestamp(task.trim_end)
    if not ok_s:
        raise ValueError(ts_start)
    if not ok_e:
        raise ValueError(ts_end)
    if ts_start or ts_end:
        section = f"*{ts_start or '0:00'}-{ts_end or 'inf'}"
        cmd.extend(["--download-sections", section, "--force-keyframes-at-cuts"])

    cmd.extend([
        "--progress-template",
        "download:OMNIGRAB_PROG|%(progress.status)s|%(progress._percent_str)s|%(progress.downloaded_bytes)s|%(progress.total_bytes)s|%(progress.total_bytes_estimate)s|%(progress.speed)s|%(progress.eta)s|%(info.playlist_index)s|%(info.playlist_count)s",
        "--print", "before_dl:OMNIGRAB_META|%(title)s|%(extractor_key)s|%(thumbnail)s",
        "--print", "after_move:OMNIGRAB_FILE|%(filepath)s",
    ])

    _apply_common_args(
        cmd,
        settings,
        cookies_browser=task.cookies_browser,
        cookies_file=task.cookies_file,
    )

    # Filter out dangerous execution/config/path override flags
    safe_extra, blocked = filter_extra_args(settings.extra_args)
    if blocked and on_warning:
        on_warning(f"[Security] Blocked disallowed extra flags: {', '.join(blocked)}")
    cmd.extend(safe_extra)

    # Always terminate options with '--' before the untrusted URL
    cmd.extend(["--no-simulate", "--", task.url])
    return cmd


class DownloadRunner:
    """Executes a single DownloadTask safely with atomic writes and thread-safe snapshots."""

    def __init__(
        self,
        task: DownloadTask,
        settings: AppSettings,
        on_update: Callable[[DownloadTask], None],
        on_log: Callable[[str], None],
    ) -> None:
        self.task = task
        self.settings = settings
        self._on_update = on_update
        self._on_log = on_log
        self._cancel_event = threading.Event()
        self._proc: Optional[subprocess.Popen] = None
        self._lock = threading.Lock()

    def _emit(self) -> None:
        self._on_update(self.task.snapshot())

    def cancel(self) -> None:
        self._cancel_event.set()
        with self._lock:
            proc = self._proc
        if proc and proc.poll() is None:
            try:
                if os.name == "nt":
                    taskkill = shutil.which("taskkill") or "taskkill"
                    subprocess.run(
                        [taskkill, "/F", "/T", "/PID", str(proc.pid)],
                        capture_output=True,
                        timeout=5,
                        **_subprocess_kwargs(),
                    )
                else:
                    proc.terminate()
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass

    def _safe_float(self, val: str) -> Optional[float]:
        val = (val or "").strip()
        if not val or val.upper() == "NA" or val.lower() == "none":
            return None
        try:
            return float(val)
        except ValueError:
            return None

    def _safe_int(self, val: str) -> int:
        f = self._safe_float(val)
        return int(f) if f is not None else 0

    def _run_direct_download(self) -> bool:
        """Stream a direct HTTP(S) URL safely into a .part file, then atomically rename."""
        task = self.task
        if not validate_url(task.url):
            raise ValueError("Invalid or unsafe direct URL.")

        out_dir = Path(task.output_dir or self.settings.output_dir).resolve()
        out_dir.mkdir(parents=True, exist_ok=True)
        ua = (self.settings.user_agent or "").strip() or "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
        headers = {"User-Agent": ua}
        proxy = validate_proxy_url(self.settings.proxy)
        proxies = {"http": proxy, "https": proxy} if proxy else None

        self._on_log(f"[Direct] Downloading {redact_url(task.url)}")
        task.status = "Downloading"
        task.extractor = urlparse(task.url).netloc or "Direct"
        self._emit()

        resp = _safe_http_request("GET", task.url, headers=headers, timeout=30, stream=True, proxies=proxies)
        part_path: Optional[Path] = None
        try:
            resp.raise_for_status()
            fname = _filename_from_response(task.url, resp)
            dest = _unique_dest(out_dir, fname, self.settings.no_overwrites)
            part_path = dest.with_name(f".{dest.name}.{task.task_id}.part")
            if not ensure_within_directory(out_dir, part_path):
                raise ValueError("Unsafe temporary file path.")

            clen = resp.headers.get("Content-Length", "0")
            total = int(clen) if clen.isdigit() else 0
            if total > MAX_FILE_BYTES_DEFAULT:
                raise ValueError("File exceeds safety size limit (25 GB).")

            downloaded = 0
            start = time.monotonic()
            last_emit = 0.0
            task.title = dest.name
            task.output_path = str(dest)

            with open(part_path, "wb") as fp:
                for chunk in resp.iter_content(chunk_size=131072):
                    if self._cancel_event.is_set():
                        fp.close()
                        part_path.unlink(missing_ok=True)
                        task.status = "Cancelled"
                        task.speed_text = ""
                        task.eta_text = ""
                        self._emit()
                        return False
                    if not chunk:
                        continue
                    downloaded += len(chunk)
                    if downloaded > MAX_FILE_BYTES_DEFAULT:
                        raise ValueError("Download stream exceeded safety size limit (25 GB).")
                    fp.write(chunk)
                    now = time.monotonic()
                    if now - last_emit >= 0.12:
                        last_emit = now
                        elapsed = max(0.001, now - start)
                        speed = downloaded / elapsed
                        if total > 0:
                            task.progress = min(100.0, downloaded * 100.0 / total)
                            task.size_text = f"{format_bytes(downloaded)} / {format_bytes(total)}"
                            task.eta_text = format_eta((total - downloaded) / max(1.0, speed))
                        else:
                            task.size_text = format_bytes(downloaded)
                            task.eta_text = "--:--"
                        task.speed_text = f"{format_bytes(speed)}/s"
                        self._emit()

            # Atomic move from .part to final destination only on complete success
            os.replace(part_path, dest)
            part_path = None
            task.progress = 100.0
            task.size_text = format_bytes(downloaded)
            task.speed_text = ""
            task.eta_text = ""
            task.status = "Completed"
            task.completed_at = time.time()
            self._on_log(f"[Direct] Saved to {dest.name}")
            self._emit()
            return True
        except Exception:
            if part_path is not None:
                try:
                    part_path.unlink(missing_ok=True)
                except OSError:
                    pass
            raise
        finally:
            resp.close()

    def run(self) -> None:
        task = self.task
        if self._cancel_event.is_set():
            task.status = "Cancelled"
            self._emit()
            return

        if not validate_url(task.url):
            task.status = "Failed"
            task.error_message = "Blocked invalid or unsafe URL."
            self._emit()
            return

        if task.custom_format_id == "direct":
            try:
                self._run_direct_download()
            except Exception as exc:
                task.status = "Failed"
                task.error_message = str(exc)[:300]
                self._on_log(f"[Direct] Error: {exc}")
                self._emit()
            return

        try:
            cmd = build_download_command(task, self.settings, on_warning=self._on_log)
        except Exception as exc:
            if isinstance(exc, RuntimeError) and is_likely_direct_file(task.url):
                try:
                    self._run_direct_download()
                    return
                except Exception as dexc:
                    exc = dexc
            task.status = "Failed"
            task.error_message = str(exc)[:300]
            self._on_log(f"[Error] {exc}")
            self._emit()
            return

        task.status = "Fetching"
        task.error_message = ""
        self._emit()
        self._on_log(f"$ {redact_command(cmd)}")

        last_err = ""
        unsupported = False
        last_emit = 0.0
        proc: Optional[subprocess.Popen] = None

        try:
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
                **_subprocess_kwargs(),
            )
            with self._lock:
                self._proc = proc

            assert proc.stdout is not None
            for raw_line in proc.stdout:
                line = strip_ansi(raw_line).strip()
                if not line:
                    continue

                if line.startswith("OMNIGRAB_META|"):
                    parts = line.split("|", 3)
                    if len(parts) >= 2 and parts[1] and parts[1] != "NA":
                        task.title = parts[1][:300]
                    if len(parts) >= 3 and parts[2] and parts[2] != "NA":
                        task.extractor = parts[2][:64]
                    if len(parts) >= 4 and parts[3] and parts[3] != "NA" and validate_url(parts[3]):
                        task.thumbnail_url = parts[3]
                    self._emit()
                    continue

                if line.startswith("OMNIGRAB_FILE|"):
                    fpath = line.split("|", 1)[1].strip()
                    if fpath and fpath != "NA":
                        out_base = Path(task.output_dir or self.settings.output_dir)
                        fp = Path(fpath)
                        if ensure_within_directory(out_base, fp):
                            task.output_path = str(fp)
                            try:
                                if fp.is_file():
                                    task.size_text = format_bytes(fp.stat().st_size)
                            except OSError:
                                pass
                    self._emit()
                    continue

                if line.startswith("OMNIGRAB_PROG|"):
                    parts = line.split("|")
                    if len(parts) >= 10:
                        p_status = parts[1].strip()
                        pct_str = parts[2].strip().replace("%", "")
                        dl_bytes = self._safe_float(parts[3])
                        total_bytes = self._safe_float(parts[4]) or self._safe_float(parts[5])
                        speed = self._safe_float(parts[6])
                        eta = self._safe_float(parts[7])
                        pl_idx = self._safe_int(parts[8])
                        pl_cnt = self._safe_int(parts[9])

                        if pl_idx > 0:
                            task.playlist_index = pl_idx
                        if pl_cnt > 0:
                            task.playlist_total = pl_cnt

                        if p_status == "finished":
                            task.progress = 100.0
                            task.status = "Merging"
                            task.speed_text = ""
                            task.eta_text = ""
                        else:
                            task.status = "Downloading"
                            pct = self._safe_float(pct_str)
                            if pct is not None:
                                task.progress = max(0.0, min(100.0, pct))
                            elif dl_bytes and total_bytes:
                                task.progress = max(0.0, min(100.0, dl_bytes * 100.0 / total_bytes))
                            task.speed_text = f"{format_bytes(speed)}/s" if speed else ""
                            task.eta_text = format_eta(eta)

                        if dl_bytes is not None:
                            task.size_text = (
                                f"{format_bytes(dl_bytes)} / {format_bytes(total_bytes)}"
                                if total_bytes
                                else format_bytes(dl_bytes)
                            )

                        now = time.monotonic()
                        if now - last_emit >= 0.1 or p_status == "finished":
                            last_emit = now
                            self._emit()
                    continue

                self._on_log(line)
                if "Unsupported URL" in line:
                    unsupported = True
                if any(tag in line for tag in ("[Merger]", "[ExtractAudio]", "[EmbedThumbnail]", "[Metadata]", "[EmbedSubtitle]")):
                    task.status = "Merging"
                    self._emit()
                elif "has already been downloaded" in line:
                    task.progress = 100.0
                    m = re.search(r"\[download\]\s+(.+?)\s+has already been downloaded", line)
                    if m:
                        cand = Path(m.group(1).strip())
                        out_base = Path(task.output_dir or self.settings.output_dir)
                        if ensure_within_directory(out_base, cand):
                            task.output_path = str(cand)
                elif line.startswith("[download] Destination:"):
                    dest_str = line.split("Destination:", 1)[1].strip()
                    if not task.output_path:
                        cand = Path(dest_str)
                        out_base = Path(task.output_dir or self.settings.output_dir)
                        if ensure_within_directory(out_base, cand):
                            task.output_path = str(cand)
                elif line.startswith("ERROR:"):
                    last_err = line.replace("ERROR:", "").strip()

            proc.stdout.close()
            ret = proc.wait(timeout=10)

            if self._cancel_event.is_set():
                task.status = "Cancelled"
                task.speed_text = ""
                task.eta_text = ""
                self._on_log(f"[Cancelled] {task.title or redact_url(task.url)}")
                self._emit()
                return

            if ret == 0:
                task.status = "Completed"
                task.progress = 100.0
                task.speed_text = ""
                task.eta_text = ""
                task.completed_at = time.time()
                if task.output_path and Path(task.output_path).is_file():
                    task.size_text = format_bytes(Path(task.output_path).stat().st_size)
                self._on_log(f"[Done] {task.title or redact_url(task.url)}")
                self._emit()
                return

            if unsupported or is_likely_direct_file(task.url):
                self._on_log("yt-dlp unsupported URL — retrying with safe direct HTTP download...")
                try:
                    self._run_direct_download()
                    return
                except Exception as dexc:
                    last_err = str(dexc)

            task.status = "Failed"
            task.speed_text = ""
            task.eta_text = ""
            task.error_message = (last_err or f"yt-dlp exited with code {ret}")[:300]
            self._emit()

        except Exception as exc:
            if self._cancel_event.is_set():
                task.status = "Cancelled"
            else:
                task.status = "Failed"
                task.error_message = str(exc)[:300]
                self._on_log(f"[Exception] {exc}")
            self._emit()
        finally:
            if proc and proc.stdout and not proc.stdout.closed:
                try:
                    proc.stdout.close()
                except Exception:
                    pass
            with self._lock:
                self._proc = None
