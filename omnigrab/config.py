"""Configuration, presets, tool auto-discovery, and hardened offline JSON persistence."""

from __future__ import annotations

import json
import os
import shutil
import sys
import threading
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from .security import (
    validate_filename_template,
    validate_proxy_url,
    validate_rate_limit,
    validate_url,
)

APP_DIR = (
    Path(sys.executable).resolve().parent
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parent.parent
)


def get_data_dir() -> Path:
    """Return writable per-user data directory for settings and history."""
    appdata = os.environ.get("APPDATA")
    path = Path(appdata) / "OmniGrab" if appdata else APP_DIR / "data"
    try:
        path.mkdir(parents=True, exist_ok=True)
        probe = path / ".write_test"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
        return path
    except OSError:
        fallback = APP_DIR / "data"
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback


def get_default_download_dir() -> str:
    return str(Path.home() / "Downloads" / "OmniGrab")


@dataclass(frozen=True)
class PresetSpec:
    id: str
    label: str
    short_label: str
    kind: str  # "video" | "audio" | "best"
    height: Optional[int] = None
    audio_format: Optional[str] = None
    audio_quality: Optional[str] = None
    description: str = ""


PRESETS: List[PresetSpec] = [
    PresetSpec("best_mp4", "Best Video (MP4)", "Best MP4", "video", description="Highest compatible video + audio merged to MP4"),
    PresetSpec("best_auto", "Best Quality (Original/MKV)", "Best Raw", "best", description="Absolute highest quality codec & bitrate available"),
    PresetSpec("2160p", "4K Ultra HD (2160p MP4)", "4K", "video", height=2160, description="Up to 2160p video + best audio"),
    PresetSpec("1440p", "2K Quad HD (1440p MP4)", "1440p", "video", height=1440, description="Up to 1440p video + best audio"),
    PresetSpec("1080p", "Full HD (1080p MP4)", "1080p", "video", height=1080, description="Up to 1080p video + best audio"),
    PresetSpec("720p", "HD (720p MP4)", "720p", "video", height=720, description="Up to 720p video + best audio"),
    PresetSpec("480p", "SD (480p MP4)", "480p", "video", height=480, description="Compact 480p video + best audio"),
    PresetSpec("360p", "Data Saver (360p MP4)", "360p", "video", height=360, description="Smallest video file size"),
    PresetSpec("mp3_320", "Audio Only — MP3 (320 kbps)", "MP3 320k", "audio", audio_format="mp3", audio_quality="320K", description="High-bitrate MP3 extraction"),
    PresetSpec("mp3_192", "Audio Only — MP3 (192 kbps)", "MP3 192k", "audio", audio_format="mp3", audio_quality="192K", description="Balanced MP3 extraction"),
    PresetSpec("m4a", "Audio Only — M4A (AAC)", "M4A", "audio", audio_format="m4a", audio_quality="0", description="Best AAC/M4A audio"),
    PresetSpec("flac", "Audio Only — FLAC (Lossless)", "FLAC", "audio", audio_format="flac", audio_quality="0", description="Lossless FLAC audio conversion"),
    PresetSpec("wav", "Audio Only — WAV (Uncompressed)", "WAV", "audio", audio_format="wav", audio_quality="0", description="Uncompressed WAV audio"),
]

PRESET_BY_ID: Dict[str, PresetSpec] = {p.id: p for p in PRESETS}
BROWSERS = ["None", "chrome", "edge", "firefox", "brave", "opera", "vivaldi", "chromium"]


@dataclass
class AppSettings:
    output_dir: str = field(default_factory=get_default_download_dir)
    default_preset: str = "best_mp4"
    filename_template: str = "%(title).180B [%(id)s].%(ext)s"
    create_playlist_subfolder: bool = True
    download_playlist: bool = False
    embed_thumbnail: bool = True
    embed_metadata: bool = True
    embed_subtitles: bool = False
    subtitle_lang: str = "en.*"
    sponsorblock_remove: bool = False
    split_chapters: bool = False
    restrict_filenames: bool = False
    clipboard_monitor: bool = True
    concurrent_fragments: int = 8
    max_parallel_downloads: int = 3
    rate_limit: str = ""
    cookies_browser: str = "None"
    cookies_file: str = ""
    proxy: str = ""
    ytdlp_path: str = ""
    ffmpeg_path: str = ""
    extra_args: str = ""
    auto_open_folder: bool = False
    no_overwrites: bool = True
    user_agent: str = ""


def _to_bool(val: Any, default: bool) -> bool:
    return val if isinstance(val, bool) else default


def _to_int(val: Any, default: int, lo: int, hi: int) -> int:
    try:
        n = int(val)
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, n))


def _to_str(val: Any, default: str = "", max_len: int = 1024) -> str:
    if not isinstance(val, str):
        return default
    return val[:max_len]


def sanitize_settings(raw: Dict[str, Any]) -> AppSettings:
    """Strictly validate, type-check, and clamp persisted settings."""
    d = AppSettings()
    preset = _to_str(raw.get("default_preset"), d.default_preset, 32)
    if preset not in PRESET_BY_ID:
        preset = d.default_preset

    browser = _to_str(raw.get("cookies_browser"), d.cookies_browser, 32)
    if browser not in BROWSERS:
        browser = "None"

    out_dir = _to_str(raw.get("output_dir"), d.output_dir, 512).strip() or d.output_dir
    tmpl = validate_filename_template(_to_str(raw.get("filename_template"), d.filename_template, 256))
    sub_lang = _to_str(raw.get("subtitle_lang"), d.subtitle_lang, 64).strip() or "en.*"
    # Keep subtitle lang selector safe
    if sub_lang.startswith("-"):
        sub_lang = "en.*"

    return AppSettings(
        output_dir=out_dir,
        default_preset=preset,
        filename_template=tmpl,
        create_playlist_subfolder=_to_bool(raw.get("create_playlist_subfolder"), d.create_playlist_subfolder),
        download_playlist=_to_bool(raw.get("download_playlist"), d.download_playlist),
        embed_thumbnail=_to_bool(raw.get("embed_thumbnail"), d.embed_thumbnail),
        embed_metadata=_to_bool(raw.get("embed_metadata"), d.embed_metadata),
        embed_subtitles=_to_bool(raw.get("embed_subtitles"), d.embed_subtitles),
        subtitle_lang=sub_lang,
        sponsorblock_remove=_to_bool(raw.get("sponsorblock_remove"), d.sponsorblock_remove),
        split_chapters=_to_bool(raw.get("split_chapters"), d.split_chapters),
        restrict_filenames=_to_bool(raw.get("restrict_filenames"), d.restrict_filenames),
        clipboard_monitor=_to_bool(raw.get("clipboard_monitor"), d.clipboard_monitor),
        concurrent_fragments=_to_int(raw.get("concurrent_fragments"), d.concurrent_fragments, 1, 32),
        max_parallel_downloads=_to_int(raw.get("max_parallel_downloads"), d.max_parallel_downloads, 1, 8),
        rate_limit=validate_rate_limit(_to_str(raw.get("rate_limit"), "", 32)),
        cookies_browser=browser,
        cookies_file=_to_str(raw.get("cookies_file"), "", 512).strip(),
        proxy=validate_proxy_url(_to_str(raw.get("proxy"), "", 512)),
        ytdlp_path=_to_str(raw.get("ytdlp_path"), "", 512).strip(),
        ffmpeg_path=_to_str(raw.get("ffmpeg_path"), "", 512).strip(),
        extra_args=_to_str(raw.get("extra_args"), "", 512).strip(),
        auto_open_folder=_to_bool(raw.get("auto_open_folder"), d.auto_open_folder),
        no_overwrites=_to_bool(raw.get("no_overwrites"), d.no_overwrites),
        user_agent=_to_str(raw.get("user_agent"), "", 256).strip(),
    )


class ConfigStore:
    """Thread-safe atomic JSON config and history store."""

    def __init__(self, data_dir: Optional[Path] = None) -> None:
        self._lock = threading.Lock()
        self.data_dir = data_dir or get_data_dir()
        self.settings_path = self.data_dir / "settings.json"
        self.history_path = self.data_dir / "history.json"
        self.settings = self.load_settings()

    def _atomic_write(self, path: Path, payload: Any) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        try:
            tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
            tmp.replace(path)
        except Exception:
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass
            raise

    def load_settings(self) -> AppSettings:
        with self._lock:
            if not self.settings_path.exists():
                return AppSettings()
            try:
                raw = json.loads(self.settings_path.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    return sanitize_settings(raw)
            except Exception:
                pass
            return AppSettings()

    def save_settings(self, settings: Optional[AppSettings] = None) -> None:
        with self._lock:
            target = sanitize_settings(asdict(settings or self.settings))
            self.settings = target
            self._atomic_write(self.settings_path, asdict(target))

    def load_history(self) -> List[Dict[str, Any]]:
        with self._lock:
            if not self.history_path.exists():
                return []
            try:
                data = json.loads(self.history_path.read_text(encoding="utf-8"))
                if not isinstance(data, list):
                    return []
                clean: List[Dict[str, Any]] = []
                for item in data[:2000]:
                    if not isinstance(item, dict):
                        continue
                    url = _to_str(item.get("url"), "", 4096)
                    if not validate_url(url):
                        continue
                    clean.append(
                        {
                            "task_id": _to_str(item.get("task_id"), "", 32),
                            "url": url,
                            "title": _to_str(item.get("title"), url, 300),
                            "extractor": _to_str(item.get("extractor"), "", 64),
                            "thumbnail_url": _to_str(item.get("thumbnail_url"), "", 1024)
                            if validate_url(_to_str(item.get("thumbnail_url"), "", 1024))
                            else "",
                            "preset_id": _to_str(item.get("preset_id"), "best_mp4", 32)
                            if _to_str(item.get("preset_id"), "", 32) in PRESET_BY_ID
                            else "best_mp4",
                            "preset_label": _to_str(item.get("preset_label"), "", 48),
                            "output_path": _to_str(item.get("output_path"), "", 600),
                            "output_dir": _to_str(item.get("output_dir"), "", 512),
                            "size_text": _to_str(item.get("size_text"), "", 48),
                            "completed_at": float(item.get("completed_at") or 0)
                            if isinstance(item.get("completed_at"), (int, float))
                            else 0.0,
                        }
                    )
                return clean
            except Exception:
                return []

    def save_history(self, items: List[Dict[str, Any]]) -> None:
        with self._lock:
            self._atomic_write(self.history_path, items[:2000])


def _first_existing(candidates: List[Path]) -> Optional[str]:
    for c in candidates:
        try:
            if c.is_file():
                return str(c.resolve())
        except OSError:
            continue
    return None


def find_ytdlp(configured: str = "") -> Optional[str]:
    if configured:
        p = Path(configured)
        if p.is_file() and p.suffix.lower() in (".exe", ""):
            return str(p.resolve())

    found = _first_existing([APP_DIR / "bin" / "yt-dlp.exe", APP_DIR / "yt-dlp.exe"])
    if found:
        return found

    on_path = shutil.which("yt-dlp") or shutil.which("yt-dlp.exe")
    if on_path:
        return on_path

    local_app = Path(os.environ.get("LOCALAPPDATA", ""))
    if local_app.exists():
        winget_link = local_app / "Microsoft" / "WinGet" / "Links" / "yt-dlp.exe"
        if winget_link.is_file():
            return str(winget_link)
        pkg_dir = local_app / "Microsoft" / "WinGet" / "Packages"
        if pkg_dir.exists():
            for match in pkg_dir.glob("yt-dlp.yt-dlp_*/yt-dlp.exe"):
                return str(match)
    return None


def find_ffmpeg(configured: str = "") -> Optional[str]:
    if configured:
        p = Path(configured)
        if p.is_file() and p.suffix.lower() in (".exe", ""):
            return str(p.resolve())
        if p.is_dir() and (p / "ffmpeg.exe").is_file():
            return str((p / "ffmpeg.exe").resolve())

    found = _first_existing([APP_DIR / "bin" / "ffmpeg.exe", APP_DIR / "ffmpeg.exe"])
    if found:
        return found

    on_path = shutil.which("ffmpeg") or shutil.which("ffmpeg.exe")
    if on_path:
        return on_path

    local_app = Path(os.environ.get("LOCALAPPDATA", ""))
    if local_app.exists():
        winget_link = local_app / "Microsoft" / "WinGet" / "Links" / "ffmpeg.exe"
        if winget_link.is_file():
            return str(winget_link)
        pkg_dir = local_app / "Microsoft" / "WinGet" / "Packages"
        if pkg_dir.exists():
            for pattern in (
                "yt-dlp.FFmpeg_*/**/ffmpeg.exe",
                "Gyan.FFmpeg_*/**/ffmpeg.exe",
                "BtbN.FFmpeg_*/**/ffmpeg.exe",
            ):
                for match in pkg_dir.glob(pattern):
                    return str(match)
    return None


def format_bytes(num_bytes: Optional[float]) -> str:
    if num_bytes is None or num_bytes <= 0:
        return "—"
    value = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024.0 or unit == "TB":
            return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} B"
        value /= 1024.0
    return "—"


def format_duration(seconds: Optional[float]) -> str:
    if seconds is None or seconds < 0:
        return "—"
    total = int(seconds)
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h > 0 else f"{m}:{s:02d}"


def format_eta(seconds: Optional[float]) -> str:
    if seconds is None or seconds < 0:
        return "--:--"
    total = int(seconds)
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    if h > 0:
        return f"{h}h {m:02d}m"
    if m > 0:
        return f"{m}m {s:02d}s"
    return f"{s}s"
