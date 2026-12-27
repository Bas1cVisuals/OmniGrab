"""Data models for media analysis, queue tasks, and download history."""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field, replace
from typing import Any, Dict, List, Optional


@dataclass
class FormatOption:
    format_id: str
    ext: str
    resolution: str
    height: int = 0
    width: int = 0
    fps: float = 0.0
    vcodec: str = ""
    acodec: str = ""
    abr: float = 0.0
    tbr: float = 0.0
    filesize: Optional[float] = None
    note: str = ""
    is_video: bool = False
    is_audio: bool = False
    has_both: bool = False

    def display_label(self) -> str:
        from .config import format_bytes

        parts: List[str] = []
        if self.is_video:
            res = self.resolution or (f"{self.height}p" if self.height else "Video")
            if self.fps and self.fps > 30:
                res += f" {int(round(self.fps))}fps"
            parts.append(res)
            parts.append("Video + Audio" if self.has_both else "Video only")
        else:
            br = f"{int(round(self.abr))} kbps" if self.abr else "Audio"
            parts.append(f"Audio  {br}")

        if self.ext:
            parts.append(self.ext.upper())
        if self.vcodec and self.vcodec != "none":
            parts.append(self.vcodec.split(".")[0])
        elif self.acodec and self.acodec != "none":
            parts.append(self.acodec.split(".")[0])

        if self.filesize:
            parts.append(f"~{format_bytes(self.filesize)}")
        elif self.note:
            parts.append(self.note)
        return "  ·  ".join(parts)


@dataclass
class MediaInfo:
    url: str
    title: str
    extractor: str = ""
    uploader: str = ""
    duration: Optional[float] = None
    view_count: Optional[int] = None
    thumbnail_url: str = ""
    is_playlist: bool = False
    playlist_count: int = 0
    webpage_url: str = ""
    description: str = ""
    formats: List[FormatOption] = field(default_factory=list)
    available_heights: List[int] = field(default_factory=list)
    is_direct_file: bool = False


@dataclass
class DownloadTask:
    url: str
    preset_id: str = "best_mp4"
    custom_format_id: str = ""
    output_dir: str = ""
    download_playlist: bool = False
    embed_subtitles: bool = False
    embed_thumbnail: bool = True
    embed_metadata: bool = True
    sponsorblock_remove: bool = False
    split_chapters: bool = False
    trim_start: str = ""
    trim_end: str = ""
    cookies_browser: str = "None"
    cookies_file: str = ""

    # Runtime state
    task_id: str = field(default_factory=lambda: uuid.uuid4().hex[:10])
    title: str = ""
    extractor: str = ""
    thumbnail_url: str = ""
    status: str = "Queued"
    progress: float = 0.0
    speed_text: str = ""
    eta_text: str = ""
    size_text: str = ""
    error_message: str = ""
    output_path: str = ""
    playlist_index: int = 0
    playlist_total: int = 0
    created_at: float = field(default_factory=time.time)
    completed_at: Optional[float] = None
    preset_label: str = ""

    def snapshot(self) -> "DownloadTask":
        """Return an immutable-intent copy for thread-safe UI signal emission."""
        return replace(self)

    def to_history_entry(self) -> Dict[str, Any]:
        return {
            "task_id": self.task_id,
            "url": self.url,
            "title": self.title or self.url,
            "extractor": self.extractor,
            "thumbnail_url": self.thumbnail_url,
            "preset_id": self.preset_id,
            "preset_label": self.preset_label,
            "output_path": self.output_path,
            "output_dir": self.output_dir,
            "size_text": self.size_text,
            "completed_at": self.completed_at or time.time(),
        }
