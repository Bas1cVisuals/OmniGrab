"""Refined custom Qt widgets with vector icons, smooth progress, and SSRF/exec guards."""

from __future__ import annotations

import os
import subprocess
import threading
import time
from collections import OrderedDict
from io import BytesIO
from pathlib import Path
from typing import Optional, Set

from PySide6.QtCore import QEasingCurve, QObject, QPropertyAnimation, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPixmap,
)
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from .config import format_duration
from .engine import _safe_http_request
from .icons import get_icon, get_pixmap
from .models import DownloadTask, MediaInfo
from .security import is_dangerous_executable, validate_url

# Bounded LRU thumbnail cache (SSRF + memory safe)
_THUMB_CACHE: "OrderedDict[str, bytes]" = OrderedDict()
_THUMB_CACHE_BYTES = 0
_THUMB_MAX_ENTRIES = 120
_THUMB_MAX_TOTAL_BYTES = 25 * 1024 * 1024
_THUMB_MAX_ITEM_BYTES = 2 * 1024 * 1024
_THUMB_INFLIGHT: Set[str] = set()
_THUMB_LOCK = threading.Lock()


class _ThumbSignals(QObject):
    loaded = Signal(str, bytes)


def open_path_in_os(path: str, parent: Optional[QWidget] = None) -> None:
    """Open a downloaded file safely — refuses to auto-execute dangerous scripts/executables."""
    if not path:
        return
    p = Path(path)
    if not p.exists():
        return
    if p.is_file() and is_dangerous_executable(p):
        QMessageBox.warning(
            parent,
            "Executable File Blocked",
            f"For your safety, OmniGrab will not automatically execute '{p.name}'.\n\n"
            "The file will be shown in File Explorer instead.",
        )
        reveal_in_explorer(str(p))
        return
    if os.name == "nt":
        os.startfile(str(p))
    else:
        subprocess.Popen(["xdg-open", str(p)], shell=False)


def reveal_in_explorer(path: str) -> None:
    if not path:
        return
    p = Path(path)
    if os.name == "nt":
        if p.is_file():
            subprocess.Popen(["explorer", "/select,", str(p.resolve())], shell=False)
        elif p.exists():
            os.startfile(str(p.resolve()))
        elif p.parent.exists():
            os.startfile(str(p.parent.resolve()))
    else:
        target = p.parent if p.is_file() else p
        if target.exists():
            subprocess.Popen(["xdg-open", str(target)], shell=False)


def _rounded_pixmap(source: QPixmap, width: int, height: int, radius: int = 8) -> QPixmap:
    scaled = source.scaled(
        width,
        height,
        Qt.AspectRatioMode.KeepAspectRatioByExpanding,
        Qt.TransformationMode.SmoothTransformation,
    )
    x = max(0, (scaled.width() - width) // 2)
    y = max(0, (scaled.height() - height) // 2)
    cropped = scaled.copy(x, y, width, height)

    out = QPixmap(width, height)
    out.fill(Qt.GlobalColor.transparent)
    painter = QPainter(out)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    path = QPainterPath()
    path.addRoundedRect(QRectF(0, 0, width, height), radius, radius)
    painter.setClipPath(path)
    painter.drawPixmap(0, 0, cropped)
    painter.end()
    return out


class ThumbnailLabel(QLabel):
    """Async rounded thumbnail box with bounded LRU cache and SSRF protection."""

    def __init__(self, width: int = 128, height: int = 72, radius: int = 8, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._tw = width
        self._th = height
        self._radius = radius
        self._url = ""
        self._signals = _ThumbSignals(self)
        self._signals.loaded.connect(self._on_bytes_loaded)
        self.setFixedSize(QSize(width, height))
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._set_placeholder("MEDIA")

    def _set_placeholder(self, badge: str = "MEDIA") -> None:
        pm = QPixmap(self._tw, self._th)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        grad = QLinearGradient(0, 0, self._tw, self._th)
        grad.setColorAt(0.0, QColor("#1A1F28"))
        grad.setColorAt(1.0, QColor("#13161D"))
        path = QPainterPath()
        path.addRoundedRect(QRectF(0.5, 0.5, self._tw - 1, self._th - 1), self._radius, self._radius)
        p.fillPath(path, grad)
        p.setPen(QColor("#272E3B"))
        p.drawPath(path)
        p.setPen(QColor("#5C667A"))
        font = p.font()
        font.setPointSize(7)
        font.setBold(True)
        font.setLetterSpacing(font.SpacingType.AbsoluteSpacing, 0.8)
        p.setFont(font)
        p.drawText(pm.rect(), Qt.AlignmentFlag.AlignCenter, (badge or "MEDIA")[:10].upper())
        p.end()
        self.setPixmap(pm)

    def load_url(self, url: str, fallback_badge: str = "MEDIA") -> None:
        if not url or not validate_url(url):
            self._url = ""
            self._set_placeholder(fallback_badge)
            return
        if url == self._url:
            return
        self._url = url
        with _THUMB_LOCK:
            cached = _THUMB_CACHE.get(url)
            if cached is not None:
                _THUMB_CACHE.move_to_end(url)
                self._apply_bytes(cached)
                return
            if url in _THUMB_INFLIGHT:
                self._set_placeholder(fallback_badge)
                return
            _THUMB_INFLIGHT.add(url)

        self._set_placeholder(fallback_badge)

        def _fetch() -> None:
            global _THUMB_CACHE_BYTES
            try:
                resp = _safe_http_request(
                    "GET",
                    url,
                    headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
                    timeout=8,
                    stream=True,
                    block_private=True,  # prevent SSRF to loopback / LAN / metadata
                )
                try:
                    if resp.status_code != 200:
                        return
                    ctype = (resp.headers.get("Content-Type") or "").lower()
                    if ctype and not ctype.startswith("image/"):
                        return
                    buf = bytearray()
                    for chunk in resp.iter_content(chunk_size=32768):
                        if not chunk:
                            continue
                        buf.extend(chunk)
                        if len(buf) > _THUMB_MAX_ITEM_BYTES:
                            return
                    data = bytes(buf)
                finally:
                    resp.close()

                if data:
                    with _THUMB_LOCK:
                        while (
                            len(_THUMB_CACHE) >= _THUMB_MAX_ENTRIES
                            or _THUMB_CACHE_BYTES + len(data) > _THUMB_MAX_TOTAL_BYTES
                        ) and _THUMB_CACHE:
                            _, evicted = _THUMB_CACHE.popitem(last=False)
                            _THUMB_CACHE_BYTES -= len(evicted)
                        _THUMB_CACHE[url] = data
                        _THUMB_CACHE_BYTES += len(data)
                    self._signals.loaded.emit(url, data)
            except Exception:
                pass
            finally:
                with _THUMB_LOCK:
                    _THUMB_INFLIGHT.discard(url)

        threading.Thread(target=_fetch, daemon=True).start()

    def _on_bytes_loaded(self, url: str, data: bytes) -> None:
        if url == self._url:
            self._apply_bytes(data)

    def _apply_bytes(self, data: bytes) -> None:
        pm = QPixmap()
        if pm.loadFromData(data):
            self.setPixmap(_rounded_pixmap(pm, self._tw, self._th, self._radius))
            return
        try:
            from PIL import Image

            img = Image.open(BytesIO(data)).convert("RGBA")
            buf = BytesIO()
            img.save(buf, format="PNG")
            if pm.loadFromData(buf.getvalue()):
                self.setPixmap(_rounded_pixmap(pm, self._tw, self._th, self._radius))
        except Exception:
            pass


class StatusPill(QLabel):
    COLORS = {
        "Queued": ("#94A0B5", "rgba(148,160,181,0.10)", "rgba(148,160,181,0.22)"),
        "Fetching": ("#74B0DC", "rgba(116,176,220,0.12)", "rgba(116,176,220,0.28)"),
        "Downloading": ("#8A96EC", "rgba(114,127,230,0.13)", "rgba(114,127,230,0.32)"),
        "Merging": ("#D9AD5B", "rgba(217,173,91,0.12)", "rgba(217,173,91,0.30)"),
        "Completed": ("#52C290", "rgba(66,184,131,0.12)", "rgba(66,184,131,0.30)"),
        "Failed": ("#E18484", "rgba(218,107,107,0.12)", "rgba(218,107,107,0.30)"),
        "Cancelled": ("#8D96A6", "rgba(141,150,166,0.11)", "rgba(141,150,166,0.24)"),
    }

    def __init__(self, status: str = "Queued", parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._current = ""
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setStatus(status)

    def setStatus(self, status: str) -> None:
        if status == self._current:
            return
        self._current = status
        fg, bg, bd = self.COLORS.get(status, self.COLORS["Queued"])
        self.setText(status)
        self.setStyleSheet(
            f"color: {fg}; background-color: {bg}; border: 1px solid {bd};"
            f" border-radius: 9px; padding: 2px 9px; font-size: 10.5px; font-weight: 600;"
        )


def _badge_label(text: str, accent: bool = False) -> QLabel:
    lbl = QLabel(text)
    lbl.setTextFormat(Qt.TextFormat.PlainText)
    if accent:
        lbl.setStyleSheet(
            "color: #A2AEF0; background-color: rgba(99,112,223,0.12);"
            " border: 1px solid rgba(114,127,230,0.28); border-radius: 6px;"
            " padding: 1px 7px; font-size: 10.5px; font-weight: 600;"
        )
    else:
        lbl.setStyleSheet(
            "color: #8D97AA; background-color: #1D222B;"
            " border: 1px solid #282F3C; border-radius: 6px;"
            " padding: 1px 7px; font-size: 10.5px; font-weight: 500;"
        )
    return lbl


class PreviewCard(QFrame):
    """Refined media preview card shown after analyzing a URL."""

    download_requested = Signal(str)
    closed = Signal()

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("previewCard")
        self.info: Optional[MediaInfo] = None

        root = QHBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(15)

        self.thumb = ThumbnailLabel(width=184, height=104, radius=9)
        root.addWidget(self.thumb, 0, Qt.AlignmentFlag.AlignTop)

        body = QVBoxLayout()
        body.setSpacing(7)

        top_row = QHBoxLayout()
        self.title_lbl = QLabel("")
        self.title_lbl.setTextFormat(Qt.TextFormat.PlainText)
        self.title_lbl.setWordWrap(True)
        self.title_lbl.setStyleSheet("font-size: 14px; font-weight: 600; color: #EAEEF5;")
        top_row.addWidget(self.title_lbl, 1)

        close_btn = QPushButton()
        close_btn.setObjectName("ghostBtn")
        close_btn.setIcon(get_icon("close", "#8B95A8", 14))
        close_btn.setIconSize(QSize(14, 14))
        close_btn.setFixedSize(26, 26)
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.setToolTip("Hide preview")
        close_btn.clicked.connect(self.closed.emit)
        top_row.addWidget(close_btn, 0, Qt.AlignmentFlag.AlignTop)
        body.addLayout(top_row)

        self.meta_lbl = QLabel("")
        self.meta_lbl.setTextFormat(Qt.TextFormat.PlainText)
        self.meta_lbl.setStyleSheet("font-size: 12px; color: #838DA0;")
        body.addWidget(self.meta_lbl)

        self.chips_row = QHBoxLayout()
        self.chips_row.setSpacing(6)
        body.addLayout(self.chips_row)

        action_row = QHBoxLayout()
        action_row.setSpacing(9)
        self.format_combo = QComboBox()
        self.format_combo.setMinimumWidth(260)
        self.format_combo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        action_row.addWidget(self.format_combo, 1)

        self.dl_btn = QPushButton("  Download Selected")
        self.dl_btn.setObjectName("primaryBtn")
        self.dl_btn.setIcon(get_icon("download", "#F2F5FA", 15))
        self.dl_btn.setIconSize(QSize(15, 15))
        self.dl_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.dl_btn.clicked.connect(self._on_download)
        action_row.addWidget(self.dl_btn)
        body.addLayout(action_row)

        root.addLayout(body, 1)
        self.hide()

    def set_info(self, info: MediaInfo) -> None:
        self.info = info
        self.title_lbl.setText(info.title)
        self.thumb.load_url(info.thumbnail_url, fallback_badge=info.extractor or "MEDIA")

        parts = []
        if info.extractor:
            parts.append(info.extractor)
        if info.uploader:
            parts.append(info.uploader)
        if info.duration:
            parts.append(f"Duration {format_duration(info.duration)}")
        if info.view_count is not None:
            parts.append(f"{info.view_count:,} views")
        if info.is_playlist:
            parts.append(f"Playlist ({info.playlist_count} items)")
        self.meta_lbl.setText("  ·  ".join(parts))

        while self.chips_row.count():
            item = self.chips_row.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if info.is_playlist:
            self.chips_row.addWidget(_badge_label(f"PLAYLIST  {info.playlist_count} ITEMS", accent=True))
        elif info.is_direct_file:
            self.chips_row.addWidget(_badge_label("DIRECT FILE", accent=True))
        for h in info.available_heights[:6]:
            tag = "4K" if h >= 2160 else ("2K" if h >= 1440 else f"{h}p")
            self.chips_row.addWidget(_badge_label(tag, accent=h >= 1080))
        self.chips_row.addStretch(1)

        self.format_combo.clear()
        if info.is_direct_file:
            self.format_combo.addItem("Direct File (Original Quality)", "direct")
        else:
            self.format_combo.addItem("Use selected quality preset above", "")
            for fmt in info.formats[:35]:
                self.format_combo.addItem(fmt.display_label(), fmt.format_id)

        self.show()

    def _on_download(self) -> None:
        fid = self.format_combo.currentData() or ""
        self.download_requested.emit(fid)


class DownloadCard(QFrame):
    """Per-task queue item card with smooth progress bar and aligned action buttons."""

    cancel_requested = Signal(str)
    retry_requested = Signal(str)
    remove_requested = Signal(str)

    def __init__(self, task: DownloadTask, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.task_id = task.task_id
        self._task = task
        self._last_bar_state = ""
        self.setObjectName("taskCard")

        root = QHBoxLayout(self)
        root.setContentsMargins(12, 11, 13, 11)
        root.setSpacing(13)

        self.thumb = ThumbnailLabel(width=112, height=64, radius=8)
        root.addWidget(self.thumb, 0, Qt.AlignmentFlag.AlignVCenter)

        center = QVBoxLayout()
        center.setSpacing(5)

        title_row = QHBoxLayout()
        title_row.setSpacing(8)
        self.title_lbl = QLabel(task.title or task.url)
        self.title_lbl.setTextFormat(Qt.TextFormat.PlainText)
        self.title_lbl.setStyleSheet("font-size: 13px; font-weight: 600; color: #E6EAF2;")
        self.title_lbl.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        title_row.addWidget(self.title_lbl, 1)

        self.status_pill = StatusPill(task.status)
        title_row.addWidget(self.status_pill)
        center.addLayout(title_row)

        meta_row = QHBoxLayout()
        meta_row.setSpacing(6)
        self.site_badge = _badge_label(task.extractor or "AUTO")
        self.preset_badge = _badge_label(task.preset_label or task.preset_id, accent=True)
        self.playlist_lbl = QLabel("")
        self.playlist_lbl.setTextFormat(Qt.TextFormat.PlainText)
        self.playlist_lbl.setStyleSheet("font-size: 11px; color: #9BA7EE; font-weight: 600;")
        meta_row.addWidget(self.site_badge)
        meta_row.addWidget(self.preset_badge)
        meta_row.addWidget(self.playlist_lbl)
        meta_row.addStretch(1)

        self.stats_lbl = QLabel("")
        self.stats_lbl.setTextFormat(Qt.TextFormat.PlainText)
        self.stats_lbl.setStyleSheet("font-size: 11.5px; color: #838DA0;")
        meta_row.addWidget(self.stats_lbl)
        center.addLayout(meta_row)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 1000)
        self.progress_bar.setValue(int(round(task.progress * 10)))
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setFixedHeight(6)
        center.addWidget(self.progress_bar)

        self._bar_anim = QPropertyAnimation(self.progress_bar, b"value", self)
        self._bar_anim.setDuration(140)
        self._bar_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        self.error_lbl = QLabel("")
        self.error_lbl.setTextFormat(Qt.TextFormat.PlainText)
        self.error_lbl.setWordWrap(True)
        self.error_lbl.setStyleSheet("font-size: 11.5px; color: #E18484;")
        self.error_lbl.hide()
        center.addWidget(self.error_lbl)

        root.addLayout(center, 1)

        # Clean fixed-width action column for crisp horizontal alignment
        actions = QVBoxLayout()
        actions.setSpacing(5)
        actions.setAlignment(Qt.AlignmentFlag.AlignVCenter)

        top_btns = QHBoxLayout()
        top_btns.setSpacing(5)
        top_btns.addStretch(1)
        self.cancel_btn = QPushButton("Stop")
        self.cancel_btn.setObjectName("dangerBtn")
        self.cancel_btn.setIcon(get_icon("stop", "#E49A9A", 12))
        self.cancel_btn.setIconSize(QSize(12, 12))
        self.cancel_btn.setFixedSize(76, 26)
        self.cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cancel_btn.clicked.connect(lambda: self.cancel_requested.emit(self.task_id))
        top_btns.addWidget(self.cancel_btn)

        self.retry_btn = QPushButton("Retry")
        self.retry_btn.setObjectName("iconBtn")
        self.retry_btn.setIcon(get_icon("refresh", "#C2CAD8", 12))
        self.retry_btn.setIconSize(QSize(12, 12))
        self.retry_btn.setFixedSize(76, 26)
        self.retry_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.retry_btn.clicked.connect(lambda: self.retry_requested.emit(self.task_id))
        top_btns.addWidget(self.retry_btn)

        self.open_btn = QPushButton("Open")
        self.open_btn.setObjectName("iconBtn")
        self.open_btn.setIcon(get_icon("open", "#C2CAD8", 12))
        self.open_btn.setIconSize(QSize(12, 12))
        self.open_btn.setFixedSize(76, 26)
        self.open_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.open_btn.clicked.connect(self._open_file)
        top_btns.addWidget(self.open_btn)
        actions.addLayout(top_btns)

        bot_btns = QHBoxLayout()
        bot_btns.setSpacing(5)
        bot_btns.addStretch(1)
        self.folder_btn = QPushButton("Folder")
        self.folder_btn.setObjectName("iconBtn")
        self.folder_btn.setIcon(get_icon("folder", "#B4BDD0", 12))
        self.folder_btn.setIconSize(QSize(12, 12))
        self.folder_btn.setFixedSize(76, 26)
        self.folder_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.folder_btn.clicked.connect(self._open_folder)
        bot_btns.addWidget(self.folder_btn)

        self.remove_btn = QPushButton("Remove")
        self.remove_btn.setObjectName("iconBtn")
        self.remove_btn.setIcon(get_icon("close", "#B4BDD0", 11))
        self.remove_btn.setIconSize(QSize(11, 11))
        self.remove_btn.setFixedSize(76, 26)
        self.remove_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.remove_btn.clicked.connect(lambda: self.remove_requested.emit(self.task_id))
        bot_btns.addWidget(self.remove_btn)
        actions.addLayout(bot_btns)

        root.addLayout(actions)
        self.update_task(task, animate=False)

    def update_task(self, task: DownloadTask, animate: bool = True) -> None:
        self._task = task
        self.title_lbl.setText(task.title or task.url)
        self.title_lbl.setToolTip(f"{task.title or ''}\n{task.url}")
        self.status_pill.setStatus(task.status)
        if task.extractor:
            self.site_badge.setText(task.extractor[:20])
        if task.thumbnail_url:
            self.thumb.load_url(task.thumbnail_url, fallback_badge=task.extractor or "MEDIA")

        if task.playlist_total > 1 and task.playlist_index > 0:
            self.playlist_lbl.setText(f"Item {task.playlist_index}/{task.playlist_total}")
            self.playlist_lbl.show()
        else:
            self.playlist_lbl.hide()

        # Smooth animated progress value
        target_val = int(round(max(0.0, min(100.0, task.progress)) * 10))
        if animate and abs(target_val - self.progress_bar.value()) > 2 and task.status == "Downloading":
            self._bar_anim.stop()
            self._bar_anim.setStartValue(self.progress_bar.value())
            self._bar_anim.setEndValue(target_val)
            self._bar_anim.start()
        else:
            self._bar_anim.stop()
            self.progress_bar.setValue(target_val)

        # Repolish progress bar ONLY when status style actually changes (prevents CPU thrashing)
        bar_state = (
            "doneBar" if task.status == "Completed"
            else "failBar" if task.status == "Failed"
            else "mergeBar" if task.status == "Merging"
            else ""
        )
        if bar_state != self._last_bar_state:
            self._last_bar_state = bar_state
            self.progress_bar.setObjectName(bar_state)
            self.progress_bar.style().unpolish(self.progress_bar)
            self.progress_bar.style().polish(self.progress_bar)

        stat_parts = []
        if task.status == "Downloading":
            stat_parts.append(f"{task.progress:.1f}%")
        if task.size_text:
            stat_parts.append(task.size_text)
        if task.speed_text:
            stat_parts.append(task.speed_text)
        if task.eta_text and task.status == "Downloading":
            stat_parts.append(f"ETA {task.eta_text}")
        self.stats_lbl.setText("  ·  ".join(stat_parts))

        if task.status == "Failed" and task.error_message:
            self.error_lbl.setText(task.error_message)
            self.error_lbl.show()
        else:
            self.error_lbl.hide()

        active = task.status in ("Queued", "Fetching", "Downloading", "Merging")
        self.cancel_btn.setVisible(active)
        self.retry_btn.setVisible(task.status in ("Failed", "Cancelled"))
        self.open_btn.setVisible(task.status == "Completed")
        self.remove_btn.setVisible(not active)

    def _open_file(self) -> None:
        if self._task.output_path and Path(self._task.output_path).exists():
            open_path_in_os(self._task.output_path, parent=self)
        else:
            self._open_folder()

    def _open_folder(self) -> None:
        target = self._task.output_path or self._task.output_dir
        reveal_in_explorer(target)


class HistoryCard(QFrame):
    """Clean row representing a past completed download."""

    redownload_requested = Signal(str, str)
    delete_requested = Signal(str)

    def __init__(self, entry: dict, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.entry = entry
        self.setObjectName("taskCard")

        root = QHBoxLayout(self)
        root.setContentsMargins(12, 10, 13, 10)
        root.setSpacing(12)

        thumb = ThumbnailLabel(width=94, height=54, radius=7)
        thumb.load_url(entry.get("thumbnail_url", ""), fallback_badge=entry.get("extractor") or "FILE")
        root.addWidget(thumb)

        info = QVBoxLayout()
        info.setSpacing(4)
        title = QLabel(entry.get("title") or entry.get("url") or "Untitled")
        title.setTextFormat(Qt.TextFormat.PlainText)
        title.setStyleSheet("font-size: 13px; font-weight: 600; color: #E6EAF2;")
        title.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        info.addWidget(title)

        meta_row = QHBoxLayout()
        meta_row.setSpacing(6)
        meta_row.addWidget(_badge_label(entry.get("extractor") or "WEB"))
        meta_row.addWidget(_badge_label(entry.get("preset_label") or entry.get("preset_id") or "MP4", accent=True))
        ts = entry.get("completed_at")
        when = time.strftime("%Y-%m-%d %H:%M", time.localtime(ts)) if ts else ""
        size = entry.get("size_text") or ""
        detail = "  ·  ".join(x for x in (size, when) if x)
        if detail:
            dl = QLabel(detail)
            dl.setTextFormat(Qt.TextFormat.PlainText)
            dl.setStyleSheet("font-size: 11.5px; color: #838DA0;")
            meta_row.addWidget(dl)
        meta_row.addStretch(1)
        info.addLayout(meta_row)
        root.addLayout(info, 1)

        btns = QHBoxLayout()
        btns.setSpacing(5)
        open_btn = QPushButton("Open")
        open_btn.setObjectName("iconBtn")
        open_btn.setIcon(get_icon("open", "#C2CAD8", 12))
        open_btn.setIconSize(QSize(12, 12))
        open_btn.setFixedHeight(27)
        open_btn.clicked.connect(lambda: open_path_in_os(entry.get("output_path", ""), parent=self))
        btns.addWidget(open_btn)

        folder_btn = QPushButton("Folder")
        folder_btn.setObjectName("iconBtn")
        folder_btn.setIcon(get_icon("folder", "#B4BDD0", 12))
        folder_btn.setIconSize(QSize(12, 12))
        folder_btn.setFixedHeight(27)
        folder_btn.clicked.connect(lambda: reveal_in_explorer(entry.get("output_path") or entry.get("output_dir", "")))
        btns.addWidget(folder_btn)

        again_btn = QPushButton("Again")
        again_btn.setObjectName("iconBtn")
        again_btn.setIcon(get_icon("refresh", "#B4BDD0", 12))
        again_btn.setIconSize(QSize(12, 12))
        again_btn.setFixedHeight(27)
        again_btn.clicked.connect(lambda: self.redownload_requested.emit(entry.get("url", ""), entry.get("preset_id", "best_mp4")))
        btns.addWidget(again_btn)

        del_btn = QPushButton()
        del_btn.setObjectName("ghostBtn")
        del_btn.setIcon(get_icon("trash", "#8B95A8", 14))
        del_btn.setIconSize(QSize(14, 14))
        del_btn.setFixedSize(28, 27)
        del_btn.setToolTip("Delete from history")
        del_btn.clicked.connect(lambda: self.delete_requested.emit(entry.get("task_id", "")))
        btns.addWidget(del_btn)

        root.addLayout(btns)
