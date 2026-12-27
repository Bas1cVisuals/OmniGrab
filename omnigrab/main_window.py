"""Main application window for OmniGrab (refined UI, vector icons, hardened workflows)."""

from __future__ import annotations

import html
import threading
import time
from dataclasses import replace
from pathlib import Path
from typing import Dict, List, Optional

from PySide6.QtCore import QObject, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QDragEnterEvent, QDropEvent, QGuiApplication
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from . import APP_NAME, APP_VERSION
from .config import (
    BROWSERS,
    PRESET_BY_ID,
    PRESETS,
    AppSettings,
    ConfigStore,
    find_ffmpeg,
    find_ytdlp,
)
from .dialogs import BatchAddDialog
from .engine import (
    DownloadRunner,
    analyze_url,
    extract_single_clipboard_url,
    extract_urls,
    get_tool_version,
    list_extractors,
    update_ytdlp,
)
from .icons import create_app_icon, create_app_pixmap, get_icon, get_pixmap
from .models import DownloadTask, MediaInfo
from .security import (
    MAX_BATCH_URLS,
    filter_extra_args,
    redact_url,
    validate_filename_template,
    validate_proxy_url,
    validate_rate_limit,
    validate_timestamp,
    validate_url,
)
from .widgets import DownloadCard, HistoryCard, PreviewCard, open_path_in_os


class _Bridge(QObject):
    """Thread-safe signal bridge from background workers to Qt UI thread."""

    task_updated = Signal(object)
    log_line = Signal(str)
    analyze_done = Signal(object)
    analyze_error = Signal(str)
    tools_checked = Signal(str, str, str, str)
    extractors_loaded = Signal(list)
    update_finished = Signal(bool, str)


def _divider() -> QFrame:
    line = QFrame()
    line.setObjectName("dividerLine")
    return line


def _field_label(text: str) -> QLabel:
    lbl = QLabel(text)
    lbl.setObjectName("fieldLabel")
    return lbl


class MainWindow(QMainWindow):
    def __init__(self, store: Optional[ConfigStore] = None) -> None:
        super().__init__()
        self.store = store or ConfigStore()
        self.settings: AppSettings = self.store.settings
        self.history: List[dict] = self.store.load_history()

        self.tasks: Dict[str, DownloadTask] = {}
        self.task_order: List[str] = []
        self.runners: Dict[str, DownloadRunner] = {}
        self.active_cards_home: Dict[str, DownloadCard] = {}
        self.queue_cards: Dict[str, DownloadCard] = {}
        self._queue_filter = "All"
        self._last_clipboard = ""
        self._clipboard_url = ""
        self._all_extractors: List[str] = []
        self._last_analyzed_info: Optional[MediaInfo] = None
        self._shutting_down = False

        # Debounce timers for instant-feeling search without UI lag
        self._history_timer = QTimer(self)
        self._history_timer.setSingleShot(True)
        self._history_timer.setInterval(160)
        self._history_timer.timeout.connect(self._refresh_history_ui)

        self._sites_timer = QTimer(self)
        self._sites_timer.setSingleShot(True)
        self._sites_timer.setInterval(160)
        self._sites_timer.timeout.connect(self._filter_extractors)

        self.bridge = _Bridge(self)
        self.bridge.task_updated.connect(self._on_task_updated)
        self.bridge.log_line.connect(self._append_log)
        self.bridge.analyze_done.connect(self._on_analyze_done)
        self.bridge.analyze_error.connect(self._on_analyze_error)
        self.bridge.tools_checked.connect(self._on_tools_checked)
        self.bridge.extractors_loaded.connect(self._on_extractors_loaded)
        self.bridge.update_finished.connect(self._on_update_finished)

        self.setWindowTitle(f"{APP_NAME} — Universal Offline Media Downloader")
        self.setWindowIcon(create_app_icon())
        self.resize(1180, 780)
        self.setMinimumSize(940, 640)
        self.setAcceptDrops(True)

        self._build_ui()
        self._load_settings_into_ui()
        self._refresh_history_ui()
        self._check_tools_async()

        cb = QGuiApplication.clipboard()
        self._last_clipboard = (cb.text() or "")[:4096]
        cb.dataChanged.connect(self._on_clipboard_changed)

        self._append_log(f"{APP_NAME} v{APP_VERSION} started — hardened local engine active.")

    # ------------------------------------------------------------------ UI Build
    def _build_ui(self) -> None:
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)

        outer = QHBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        outer.addWidget(self._build_sidebar())

        self.pages = QStackedWidget()
        self.pages.addWidget(self._build_download_page())  # 0
        self.pages.addWidget(self._build_queue_page())     # 1
        self.pages.addWidget(self._build_history_page())   # 2
        self.pages.addWidget(self._build_sites_page())     # 3
        self.pages.addWidget(self._build_settings_page())  # 4
        self.pages.addWidget(self._build_logs_page())      # 5
        outer.addWidget(self.pages, 1)

        self.statusBar().showMessage("Ready  ·  Local Engine  ·  Security Guards Active")

    def _build_sidebar(self) -> QWidget:
        sb = QWidget()
        sb.setObjectName("sidebar")
        sb.setFixedWidth(226)
        layout = QVBoxLayout(sb)
        layout.setContentsMargins(14, 20, 14, 16)
        layout.setSpacing(5)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)
        logo = QLabel()
        logo.setPixmap(create_app_pixmap(36))
        logo.setFixedSize(QSize(36, 36))
        brand_row.addWidget(logo)

        brand_text = QVBoxLayout()
        brand_text.setSpacing(0)
        t = QLabel(APP_NAME)
        t.setObjectName("brandTitle")
        s = QLabel("Offline Media Engine")
        s.setObjectName("brandSubtitle")
        brand_text.addWidget(t)
        brand_text.addWidget(s)
        brand_row.addLayout(brand_text)
        brand_row.addStretch(1)
        layout.addLayout(brand_row)

        layout.addSpacing(20)
        nav_label = QLabel("WORKSPACE")
        nav_label.setObjectName("sectionLabel")
        nav_label.setContentsMargins(10, 0, 0, 4)
        layout.addWidget(nav_label)

        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        nav_specs = [
            ("download", "Download", 0),
            ("queue", "Queue", 1),
            ("history", "History", 2),
            ("globe", "Supported Sites", 3),
            ("settings", "Settings", 4),
            ("terminal", "Console Logs", 5),
        ]
        self.nav_buttons: List[QPushButton] = []
        for glyph, label, idx in nav_specs:
            btn = QPushButton(f"  {label}")
            btn.setObjectName("navBtn")
            btn.setCheckable(True)
            btn.setIcon(get_icon(glyph, "#8590A3", 17, active_color="#8C99F0"))
            btn.setIconSize(QSize(17, 17))
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _c=False, i=idx: self._switch_page(i))
            self.nav_group.addButton(btn, idx)
            self.nav_buttons.append(btn)
            layout.addWidget(btn)

        self.nav_buttons[0].setChecked(True)
        layout.addStretch(1)

        folder_btn = QPushButton("  Open Downloads")
        folder_btn.setObjectName("secondaryBtn")
        folder_btn.setIcon(get_icon("folder", "#B9C2D4", 15))
        folder_btn.setIconSize(QSize(15, 15))
        folder_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        folder_btn.clicked.connect(self._open_downloads_dir)
        layout.addWidget(folder_btn)

        layout.addSpacing(8)
        engine_card = QFrame()
        engine_card.setObjectName("statCard")
        ec_l = QVBoxLayout(engine_card)
        ec_l.setContentsMargins(12, 10, 12, 10)
        ec_l.setSpacing(5)
        ec_title = QLabel("LOCAL ENGINE")
        ec_title.setObjectName("sectionLabel")
        ec_l.addWidget(ec_title)

        self.sb_ytdlp_lbl = QLabel("yt-dlp  Checking...")
        self.sb_ytdlp_lbl.setTextFormat(Qt.TextFormat.PlainText)
        self.sb_ytdlp_lbl.setStyleSheet("font-size: 11.5px; color: #8A94A6;")
        self.sb_ffmpeg_lbl = QLabel("ffmpeg  Checking...")
        self.sb_ffmpeg_lbl.setTextFormat(Qt.TextFormat.PlainText)
        self.sb_ffmpeg_lbl.setStyleSheet("font-size: 11.5px; color: #8A94A6;")

        sec_row = QHBoxLayout()
        sec_row.setSpacing(5)
        shield_lbl = QLabel()
        shield_lbl.setPixmap(get_pixmap("shield", "#52B888", 13))
        sec_txt = QLabel("Protected locally")
        sec_txt.setStyleSheet("font-size: 11px; color: #7C879A;")
        sec_row.addWidget(shield_lbl)
        sec_row.addWidget(sec_txt)
        sec_row.addStretch(1)

        ec_l.addWidget(self.sb_ytdlp_lbl)
        ec_l.addWidget(self.sb_ffmpeg_lbl)
        ec_l.addLayout(sec_row)
        layout.addWidget(engine_card)

        return sb

    def _switch_page(self, idx: int) -> None:
        self.pages.setCurrentIndex(idx)
        if 0 <= idx < len(self.nav_buttons):
            self.nav_buttons[idx].setChecked(True)
        if idx == 3 and not self._all_extractors:
            self._load_extractors_async()

    def _make_scroll_page(self) -> tuple[QScrollArea, QVBoxLayout]:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        inner = QWidget()
        inner.setObjectName("root")
        vbox = QVBoxLayout(inner)
        vbox.setContentsMargins(30, 26, 30, 26)
        vbox.setSpacing(18)
        scroll.setWidget(inner)
        return scroll, vbox

    # -------------------------------------------------------------- Page 0: Download
    def _build_download_page(self) -> QWidget:
        scroll, layout = self._make_scroll_page()

        hdr = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(3)
        t = QLabel("Download Anything")
        t.setObjectName("pageTitle")
        s = QLabel("YouTube, Facebook, Reels, X/Twitter, Reddit, TikTok, Vimeo, direct media links & 1,700+ sites.")
        s.setObjectName("pageSubtitle")
        s.setWordWrap(True)
        title_box.addWidget(t)
        title_box.addWidget(s)
        hdr.addLayout(title_box, 1)

        batch_btn = QPushButton("  Batch Add")
        batch_btn.setObjectName("secondaryBtn")
        batch_btn.setIcon(get_icon("plus", "#CDD4E0", 14))
        batch_btn.setIconSize(QSize(14, 14))
        batch_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        batch_btn.clicked.connect(self._open_batch_dialog)
        hdr.addWidget(batch_btn)
        layout.addLayout(hdr)

        # Clipboard Auto-Detect Banner
        self.clip_banner = QFrame()
        self.clip_banner.setObjectName("clipboardBanner")
        cb_l = QHBoxLayout(self.clip_banner)
        cb_l.setContentsMargins(13, 8, 10, 8)
        cb_l.setSpacing(10)
        cb_icon = QLabel()
        cb_icon.setPixmap(get_pixmap("link", "#8C99F0", 15))
        cb_l.addWidget(cb_icon)
        self.clip_lbl = QLabel("")
        self.clip_lbl.setTextFormat(Qt.TextFormat.PlainText)
        self.clip_lbl.setStyleSheet("font-size: 12px; color: #C2C9EA;")
        self.clip_lbl.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        cb_l.addWidget(self.clip_lbl, 1)
        use_clip_btn = QPushButton("Use Link")
        use_clip_btn.setObjectName("iconBtn")
        use_clip_btn.clicked.connect(self._use_clipboard_url)
        dismiss_clip_btn = QPushButton()
        dismiss_clip_btn.setObjectName("ghostBtn")
        dismiss_clip_btn.setIcon(get_icon("close", "#8C96A8", 13))
        dismiss_clip_btn.setIconSize(QSize(13, 13))
        dismiss_clip_btn.setFixedSize(26, 26)
        dismiss_clip_btn.clicked.connect(self.clip_banner.hide)
        cb_l.addWidget(use_clip_btn)
        cb_l.addWidget(dismiss_clip_btn)
        self.clip_banner.hide()
        layout.addWidget(self.clip_banner)

        # Hero Input Card
        hero = QFrame()
        hero.setObjectName("heroCard")
        hl = QVBoxLayout(hero)
        hl.setContentsMargins(18, 18, 18, 16)
        hl.setSpacing(13)

        url_row = QHBoxLayout()
        url_row.setSpacing(8)
        self.url_input = QLineEdit()
        self.url_input.setObjectName("urlInput")
        self.url_input.setPlaceholderText("Paste a video, reel, post, playlist, or direct media URL — or drag & drop...")
        self.url_input.returnPressed.connect(self._quick_download)
        url_row.addWidget(self.url_input, 1)

        paste_btn = QPushButton("  Paste")
        paste_btn.setObjectName("secondaryBtn")
        paste_btn.setIcon(get_icon("paste", "#C5CEDE", 15))
        paste_btn.setIconSize(QSize(15, 15))
        paste_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        paste_btn.clicked.connect(self._paste_url)
        url_row.addWidget(paste_btn)

        self.analyze_btn = QPushButton("  Analyze")
        self.analyze_btn.setObjectName("secondaryBtn")
        self.analyze_btn.setIcon(get_icon("search", "#C5CEDE", 15))
        self.analyze_btn.setIconSize(QSize(15, 15))
        self.analyze_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.analyze_btn.clicked.connect(self._start_analyze)
        url_row.addWidget(self.analyze_btn)

        self.download_btn = QPushButton("  Download")
        self.download_btn.setObjectName("primaryBtn")
        self.download_btn.setIcon(get_icon("download", "#F2F5FA", 15))
        self.download_btn.setIconSize(QSize(15, 15))
        self.download_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.download_btn.clicked.connect(self._quick_download)
        url_row.addWidget(self.download_btn)
        hl.addLayout(url_row)

        # Quality Preset Chips
        chips_row = QHBoxLayout()
        chips_row.setSpacing(6)
        chips_lbl = QLabel("QUALITY")
        chips_lbl.setObjectName("sectionLabel")
        chips_row.addWidget(chips_lbl)
        chips_row.addSpacing(4)

        self.preset_chip_group = QButtonGroup(self)
        self.preset_chip_group.setExclusive(True)
        self.preset_chip_buttons: Dict[str, QPushButton] = {}
        for pid in ("best_mp4", "2160p", "1080p", "720p", "480p", "mp3_320", "m4a", "flac"):
            spec = PRESET_BY_ID[pid]
            btn = QPushButton(spec.short_label)
            btn.setObjectName("chipBtn")
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setToolTip(spec.description)
            btn.clicked.connect(lambda _c=False, p=pid: self._select_preset(p))
            self.preset_chip_group.addButton(btn)
            self.preset_chip_buttons[pid] = btn
            chips_row.addWidget(btn)

        chips_row.addStretch(1)
        self.preset_combo = QComboBox()
        self.preset_combo.setMinimumWidth(196)
        for p in PRESETS:
            self.preset_combo.addItem(p.label, p.id)
        self.preset_combo.currentIndexChanged.connect(self._on_preset_combo_changed)
        chips_row.addWidget(self.preset_combo)
        hl.addLayout(chips_row)

        hl.addWidget(_divider())

        # Options Row
        opts_row = QHBoxLayout()
        opts_row.setSpacing(16)
        self.opt_playlist = QCheckBox("Full Playlist")
        self.opt_subs = QCheckBox("Subtitles")
        self.opt_thumb = QCheckBox("Thumbnail")
        self.opt_meta = QCheckBox("Metadata")
        self.opt_sponsor = QCheckBox("Skip Sponsors")
        self.opt_chapters = QCheckBox("Split Chapters")
        for chk in (self.opt_playlist, self.opt_subs, self.opt_thumb, self.opt_meta, self.opt_sponsor, self.opt_chapters):
            chk.setCursor(Qt.CursorShape.PointingHandCursor)
            opts_row.addWidget(chk)
        opts_row.addStretch(1)
        hl.addLayout(opts_row)

        # Trim, Cookies & Save Folder Bar
        extra_row = QHBoxLayout()
        extra_row.setSpacing(8)
        extra_row.addWidget(_field_label("Trim"))
        self.trim_start = QLineEdit()
        self.trim_start.setPlaceholderText("00:00")
        self.trim_start.setFixedWidth(74)
        self.trim_end = QLineEdit()
        self.trim_end.setPlaceholderText("01:30")
        self.trim_end.setFixedWidth(74)
        extra_row.addWidget(self.trim_start)
        dash = QLabel("–")
        dash.setObjectName("mutedText")
        extra_row.addWidget(dash)
        extra_row.addWidget(self.trim_end)

        extra_row.addSpacing(12)
        extra_row.addWidget(_field_label("Cookies"))
        self.quick_cookie_combo = QComboBox()
        self.quick_cookie_combo.addItems(BROWSERS)
        self.quick_cookie_combo.setToolTip("Use browser cookies for logged-in or age-restricted posts")
        self.quick_cookie_combo.setFixedWidth(106)
        extra_row.addWidget(self.quick_cookie_combo)

        extra_row.addSpacing(12)
        extra_row.addWidget(_field_label("Save to"))
        self.quick_out_lbl = QLineEdit()
        self.quick_out_lbl.setReadOnly(True)
        extra_row.addWidget(self.quick_out_lbl, 1)
        browse_btn = QPushButton("Browse")
        browse_btn.setObjectName("secondaryBtn")
        browse_btn.setFixedHeight(33)
        browse_btn.clicked.connect(self._choose_output_dir)
        extra_row.addWidget(browse_btn)
        hl.addLayout(extra_row)

        layout.addWidget(hero)

        # Preview Card
        self.preview_card = PreviewCard()
        self.preview_card.download_requested.connect(self._download_from_preview)
        self.preview_card.closed.connect(self.preview_card.hide)
        layout.addWidget(self.preview_card)

        # Active Downloads Header
        sec_row = QHBoxLayout()
        sec_lbl = QLabel("RECENT & ACTIVE")
        sec_lbl.setObjectName("sectionLabel")
        sec_row.addWidget(sec_lbl)
        sec_row.addSpacing(4)
        self.home_count_lbl = QLabel("0 items")
        self.home_count_lbl.setObjectName("mutedText")
        sec_row.addWidget(self.home_count_lbl)
        sec_row.addStretch(1)
        view_q_btn = QPushButton("Full Queue")
        view_q_btn.setObjectName("ghostBtn")
        view_q_btn.setIcon(get_icon("arrow_right", "#8E98AA", 13))
        view_q_btn.setIconSize(QSize(13, 13))
        view_q_btn.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        view_q_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        view_q_btn.clicked.connect(lambda: self._switch_page(1))
        sec_row.addWidget(view_q_btn)
        layout.addLayout(sec_row)

        self.home_tasks_layout = QVBoxLayout()
        self.home_tasks_layout.setSpacing(8)
        layout.addLayout(self.home_tasks_layout)

        self.home_empty = QFrame()
        self.home_empty.setObjectName("card")
        he_l = QVBoxLayout(self.home_empty)
        he_l.setContentsMargins(24, 38, 24, 38)
        he_l.setSpacing(8)
        he_icon = QLabel()
        he_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        he_icon.setPixmap(get_pixmap("download", "#4D576B", 28))
        he_t = QLabel("Ready for your first link")
        he_t.setAlignment(Qt.AlignmentFlag.AlignCenter)
        he_t.setStyleSheet("font-size: 14px; font-weight: 600; color: #C2CAD8;")
        he_s = QLabel("Paste or drop any video, playlist, audio, or direct file URL above. Everything downloads locally.")
        he_s.setAlignment(Qt.AlignmentFlag.AlignCenter)
        he_s.setWordWrap(True)
        he_s.setStyleSheet("font-size: 12px; color: #6C7689;")
        he_l.addWidget(he_icon)
        he_l.addWidget(he_t)
        he_l.addWidget(he_s)
        layout.addWidget(self.home_empty)

        layout.addStretch(1)
        return scroll

    # ---------------------------------------------------------------- Page 1: Queue
    def _build_queue_page(self) -> QWidget:
        scroll, layout = self._make_scroll_page()

        hdr = QHBoxLayout()
        tb = QVBoxLayout()
        tb.setSpacing(3)
        t = QLabel("Download Queue")
        t.setObjectName("pageTitle")
        s = QLabel("Monitor and control active, queued, completed, and failed transfers.")
        s.setObjectName("pageSubtitle")
        s.setWordWrap(True)
        tb.addWidget(t)
        tb.addWidget(s)
        hdr.addLayout(tb, 1)

        batch_btn = QPushButton("  Batch Add")
        batch_btn.setObjectName("primaryBtn")
        batch_btn.setIcon(get_icon("plus", "#F2F5FA", 15))
        batch_btn.setIconSize(QSize(15, 15))
        batch_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        batch_btn.clicked.connect(self._open_batch_dialog)
        hdr.addWidget(batch_btn)
        layout.addLayout(hdr)

        bar = QHBoxLayout()
        bar.setSpacing(6)
        self.filter_group = QButtonGroup(self)
        self.filter_group.setExclusive(True)
        for name in ("All", "Active", "Completed", "Failed"):
            btn = QPushButton(name)
            btn.setObjectName("chipBtn")
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            if name == "All":
                btn.setChecked(True)
            btn.clicked.connect(lambda _c=False, f=name: self._set_queue_filter(f))
            self.filter_group.addButton(btn)
            bar.addWidget(btn)

        bar.addStretch(1)
        retry_btn = QPushButton("  Retry Failed")
        retry_btn.setObjectName("secondaryBtn")
        retry_btn.setIcon(get_icon("refresh", "#C2CAD8", 13))
        retry_btn.setIconSize(QSize(13, 13))
        retry_btn.clicked.connect(self._retry_all_failed)

        stop_btn = QPushButton("  Stop All")
        stop_btn.setObjectName("dangerBtn")
        stop_btn.setIcon(get_icon("stop", "#E49A9A", 12))
        stop_btn.setIconSize(QSize(12, 12))
        stop_btn.clicked.connect(self._cancel_all)

        clear_btn = QPushButton("Clear Done")
        clear_btn.setObjectName("secondaryBtn")
        clear_btn.clicked.connect(self._clear_completed)

        bar.addWidget(retry_btn)
        bar.addWidget(stop_btn)
        bar.addWidget(clear_btn)
        layout.addLayout(bar)

        self.queue_layout = QVBoxLayout()
        self.queue_layout.setSpacing(8)
        layout.addLayout(self.queue_layout)

        self.queue_empty = QLabel("Your download queue is empty.")
        self.queue_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.queue_empty.setStyleSheet("color: #6C7689; font-size: 13px; padding: 54px;")
        layout.addWidget(self.queue_empty)

        layout.addStretch(1)
        return scroll

    # -------------------------------------------------------------- Page 2: History
    def _build_history_page(self) -> QWidget:
        scroll, layout = self._make_scroll_page()

        hdr = QHBoxLayout()
        tb = QVBoxLayout()
        tb.setSpacing(3)
        t = QLabel("History & Library")
        t.setObjectName("pageTitle")
        s = QLabel("Searchable local record of your completed downloads.")
        s.setObjectName("pageSubtitle")
        s.setWordWrap(True)
        tb.addWidget(t)
        tb.addWidget(s)
        hdr.addLayout(tb, 1)

        open_btn = QPushButton("  Open Folder")
        open_btn.setObjectName("secondaryBtn")
        open_btn.setIcon(get_icon("folder", "#C2CAD8", 14))
        open_btn.setIconSize(QSize(14, 14))
        open_btn.clicked.connect(self._open_downloads_dir)

        clear_btn = QPushButton("  Clear History")
        clear_btn.setObjectName("dangerBtn")
        clear_btn.setIcon(get_icon("trash", "#E49A9A", 13))
        clear_btn.setIconSize(QSize(13, 13))
        clear_btn.clicked.connect(self._clear_history)

        hdr.addWidget(open_btn)
        hdr.addWidget(clear_btn)
        layout.addLayout(hdr)

        self.history_search = QLineEdit()
        self.history_search.setPlaceholderText("Search downloaded titles, sites, or URLs...")
        self.history_search.textChanged.connect(lambda: self._history_timer.start())
        layout.addWidget(self.history_search)

        self.history_layout = QVBoxLayout()
        self.history_layout.setSpacing(8)
        layout.addLayout(self.history_layout)

        self.history_empty = QLabel("No completed downloads recorded yet.")
        self.history_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.history_empty.setStyleSheet("color: #6C7689; font-size: 13px; padding: 54px;")
        layout.addWidget(self.history_empty)

        layout.addStretch(1)
        return scroll

    # ---------------------------------------------------------------- Page 3: Sites
    def _build_sites_page(self) -> QWidget:
        page = QWidget()
        page.setObjectName("root")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(30, 26, 30, 26)
        layout.setSpacing(14)

        t = QLabel("Supported Sites")
        t.setObjectName("pageTitle")
        s = QLabel("Offline index of every extractor built into your local yt-dlp engine, plus automatic direct HTTP file fallback.")
        s.setObjectName("pageSubtitle")
        s.setWordWrap(True)
        layout.addWidget(t)
        layout.addWidget(s)

        search_row = QHBoxLayout()
        search_row.setSpacing(12)
        self.sites_search = QLineEdit()
        self.sites_search.setPlaceholderText("Filter sites (e.g. youtube, facebook, reddit, twitter, vimeo, tiktok...)")
        self.sites_search.textChanged.connect(lambda: self._sites_timer.start())
        search_row.addWidget(self.sites_search, 1)

        self.sites_count_lbl = QLabel("Loading...")
        self.sites_count_lbl.setStyleSheet("color: #8A96EC; font-weight: 600; font-size: 12px;")
        search_row.addWidget(self.sites_count_lbl)
        layout.addLayout(search_row)

        self.sites_list = QListWidget()
        layout.addWidget(self.sites_list, 1)
        return page

    # ------------------------------------------------------------- Page 4: Settings
    def _build_settings_page(self) -> QWidget:
        scroll, layout = self._make_scroll_page()

        t = QLabel("Settings & Security")
        t.setObjectName("pageTitle")
        s = QLabel("Stored locally on your computer with strict URL, path, redirect, and execution protections enabled.")
        s.setObjectName("pageSubtitle")
        s.setWordWrap(True)
        layout.addWidget(t)
        layout.addWidget(s)

        # Card 1: Engine Status & Updater
        eng_card = QFrame()
        eng_card.setObjectName("card")
        el = QVBoxLayout(eng_card)
        el.setContentsMargins(20, 18, 20, 18)
        el.setSpacing(10)
        el_h = QLabel("ENGINE & UPDATES")
        el_h.setObjectName("sectionLabel")
        el.addWidget(el_h)

        self.set_ytdlp_info = QLabel("yt-dlp: Checking...")
        self.set_ffmpeg_info = QLabel("ffmpeg: Checking...")
        self.set_ytdlp_info.setTextFormat(Qt.TextFormat.RichText)
        self.set_ffmpeg_info.setTextFormat(Qt.TextFormat.RichText)
        self.set_ytdlp_info.setWordWrap(True)
        self.set_ffmpeg_info.setWordWrap(True)
        el.addWidget(self.set_ytdlp_info)
        el.addWidget(self.set_ffmpeg_info)

        eb_row = QHBoxLayout()
        eb_row.setSpacing(8)
        self.update_btn = QPushButton("  Update yt-dlp")
        self.update_btn.setObjectName("primaryBtn")
        self.update_btn.setIcon(get_icon("refresh", "#F2F5FA", 14))
        self.update_btn.setIconSize(QSize(14, 14))
        self.update_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.update_btn.clicked.connect(self._run_update_ytdlp)
        recheck_btn = QPushButton("Re-check Tools")
        recheck_btn.setObjectName("secondaryBtn")
        recheck_btn.clicked.connect(self._check_tools_async)
        eb_row.addWidget(self.update_btn)
        eb_row.addWidget(recheck_btn)
        eb_row.addStretch(1)
        el.addLayout(eb_row)
        layout.addWidget(eng_card)

        # Card 2: Security Summary
        sec_card = QFrame()
        sec_card.setObjectName("card")
        sl = QHBoxLayout(sec_card)
        sl.setContentsMargins(20, 14, 20, 14)
        sl.setSpacing(12)
        s_icon = QLabel()
        s_icon.setPixmap(get_pixmap("shield", "#4FB886", 22))
        sl.addWidget(s_icon, 0, Qt.AlignmentFlag.AlignTop)
        s_txt_box = QVBoxLayout()
        s_txt_box.setSpacing(2)
        s_head = QLabel("Local Security Hardening Active")
        s_head.setStyleSheet("font-size: 13px; font-weight: 600; color: #E3E7EF;")
        s_desc = QLabel(
            "Option-injection separator (--), blocked dangerous flags (--exec/--config/--plugin-dirs), "
            "atomic .part writes, Windows reserved-name sanitization, SSRF redirect guards, "
            "secret log redaction, and executable auto-launch blocking."
        )
        s_desc.setWordWrap(True)
        s_desc.setStyleSheet("font-size: 11.5px; color: #838DA0;")
        s_txt_box.addWidget(s_head)
        s_txt_box.addWidget(s_desc)
        sl.addLayout(s_txt_box, 1)
        layout.addWidget(sec_card)

        # Card 3: General & Files
        gen_card = QFrame()
        gen_card.setObjectName("card")
        gl = QGridLayout(gen_card)
        gl.setContentsMargins(20, 18, 20, 18)
        gl.setHorizontalSpacing(18)
        gl.setVerticalSpacing(11)
        gl.setColumnStretch(1, 1)

        g_hdr = QLabel("FILES & DEFAULTS")
        g_hdr.setObjectName("sectionLabel")
        gl.addWidget(g_hdr, 0, 0, 1, 2)

        gl.addWidget(_field_label("Download Folder"), 1, 0)
        out_box = QHBoxLayout()
        self.set_output_dir = QLineEdit()
        out_browse = QPushButton("Browse")
        out_browse.setObjectName("secondaryBtn")
        out_browse.setFixedHeight(33)
        out_browse.clicked.connect(self._choose_output_dir)
        out_box.addWidget(self.set_output_dir, 1)
        out_box.addWidget(out_browse)
        gl.addLayout(out_box, 1, 1)

        gl.addWidget(_field_label("Filename Template"), 2, 0)
        self.set_filename_tmpl = QLineEdit()
        gl.addWidget(self.set_filename_tmpl, 2, 1)

        gl.addWidget(_field_label("Default Preset"), 3, 0)
        self.set_default_preset = QComboBox()
        for p in PRESETS:
            self.set_default_preset.addItem(p.label, p.id)
        gl.addWidget(self.set_default_preset, 3, 1)

        gl.addWidget(_field_label("Subtitle Languages"), 4, 0)
        self.set_sub_lang = QLineEdit()
        self.set_sub_lang.setPlaceholderText("e.g. en.* or en,hi")
        gl.addWidget(self.set_sub_lang, 4, 1)

        chk_grid = QGridLayout()
        chk_grid.setSpacing(10)
        self.set_playlist_subfolder = QCheckBox("Save playlists in their own subfolder")
        self.set_clipboard_monitor = QCheckBox("Detect copied URLs (clipboard banner)")
        self.set_no_overwrites = QCheckBox("Skip overwriting existing files")
        self.set_restrict_fn = QCheckBox("Restrict filenames to ASCII only")
        chk_grid.addWidget(self.set_playlist_subfolder, 0, 0)
        chk_grid.addWidget(self.set_clipboard_monitor, 0, 1)
        chk_grid.addWidget(self.set_no_overwrites, 1, 0)
        chk_grid.addWidget(self.set_restrict_fn, 1, 1)
        gl.addLayout(chk_grid, 5, 0, 1, 2)
        layout.addWidget(gen_card)

        # Card 4: Performance, Network & Cookies
        net_card = QFrame()
        net_card.setObjectName("card")
        nl = QGridLayout(net_card)
        nl.setContentsMargins(20, 18, 20, 18)
        nl.setHorizontalSpacing(18)
        nl.setVerticalSpacing(11)
        nl.setColumnStretch(1, 1)

        n_hdr = QLabel("PERFORMANCE & ACCESS")
        n_hdr.setObjectName("sectionLabel")
        nl.addWidget(n_hdr, 0, 0, 1, 2)

        nl.addWidget(_field_label("Fragments & Parallel"), 1, 0)
        perf_row = QHBoxLayout()
        perf_row.setSpacing(12)
        self.set_fragments = QSpinBox()
        self.set_fragments.setRange(1, 32)
        self.set_fragments.setFixedWidth(92)
        self.set_parallel = QSpinBox()
        self.set_parallel.setRange(1, 8)
        self.set_parallel.setFixedWidth(92)
        perf_row.addWidget(_field_label("Fragments (-N):"))
        perf_row.addWidget(self.set_fragments)
        perf_row.addSpacing(12)
        perf_row.addWidget(_field_label("Parallel jobs:"))
        perf_row.addWidget(self.set_parallel)
        perf_row.addStretch(1)
        nl.addLayout(perf_row, 1, 1)

        nl.addWidget(_field_label("Speed Limit"), 2, 0)
        self.set_rate_limit = QLineEdit()
        self.set_rate_limit.setPlaceholderText("Blank = unlimited  (e.g. 10M, 500K)")
        self.set_rate_limit.setMaximumWidth(280)
        nl.addWidget(self.set_rate_limit, 2, 1)

        nl.addWidget(_field_label("Browser Cookies"), 3, 0)
        self.set_cookies_browser = QComboBox()
        self.set_cookies_browser.addItems(BROWSERS)
        self.set_cookies_browser.setMaximumWidth(220)
        nl.addWidget(self.set_cookies_browser, 3, 1)

        nl.addWidget(_field_label("Cookies File"), 4, 0)
        cf_box = QHBoxLayout()
        self.set_cookies_file = QLineEdit()
        self.set_cookies_file.setPlaceholderText("Optional cookies.txt (overrides browser)")
        cf_btn = QPushButton("Browse")
        cf_btn.setObjectName("secondaryBtn")
        cf_btn.setFixedHeight(33)
        cf_btn.clicked.connect(self._choose_cookies_file)
        cf_box.addWidget(self.set_cookies_file, 1)
        cf_box.addWidget(cf_btn)
        nl.addLayout(cf_box, 4, 1)

        nl.addWidget(_field_label("Proxy URL"), 5, 0)
        self.set_proxy = QLineEdit()
        self.set_proxy.setPlaceholderText("Optional  (e.g. socks5://127.0.0.1:9050)")
        nl.addWidget(self.set_proxy, 5, 1)

        nl.addWidget(_field_label("Custom yt-dlp Path"), 6, 0)
        yp_box = QHBoxLayout()
        self.set_ytdlp_path = QLineEdit()
        self.set_ytdlp_path.setPlaceholderText("Auto-detected when blank")
        yp_btn = QPushButton("Browse")
        yp_btn.setObjectName("secondaryBtn")
        yp_btn.setFixedHeight(33)
        yp_btn.clicked.connect(lambda: self._choose_exe(self.set_ytdlp_path, "Select yt-dlp.exe"))
        yp_box.addWidget(self.set_ytdlp_path, 1)
        yp_box.addWidget(yp_btn)
        nl.addLayout(yp_box, 6, 1)

        nl.addWidget(_field_label("Custom ffmpeg Path"), 7, 0)
        fp_box = QHBoxLayout()
        self.set_ffmpeg_path = QLineEdit()
        self.set_ffmpeg_path.setPlaceholderText("Auto-detected when blank")
        fp_btn = QPushButton("Browse")
        fp_btn.setObjectName("secondaryBtn")
        fp_btn.setFixedHeight(33)
        fp_btn.clicked.connect(lambda: self._choose_exe(self.set_ffmpeg_path, "Select ffmpeg.exe"))
        fp_box.addWidget(self.set_ffmpeg_path, 1)
        fp_box.addWidget(fp_btn)
        nl.addLayout(fp_box, 7, 1)

        nl.addWidget(_field_label("Safe Extra Flags"), 8, 0)
        self.set_extra_args = QLineEdit()
        self.set_extra_args.setPlaceholderText("e.g. --geo-bypass --retries 10  (exec/config flags blocked)")
        nl.addWidget(self.set_extra_args, 8, 1)
        layout.addWidget(net_card)

        save_row = QHBoxLayout()
        save_row.addStretch(1)
        save_btn = QPushButton("  Save Settings")
        save_btn.setObjectName("primaryBtn")
        save_btn.setIcon(get_icon("check", "#F2F5FA", 15))
        save_btn.setIconSize(QSize(15, 15))
        save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        save_btn.clicked.connect(self._save_settings_from_ui)
        save_row.addWidget(save_btn)
        layout.addLayout(save_row)

        layout.addStretch(1)
        return scroll

    # ----------------------------------------------------------------- Page 5: Logs
    def _build_logs_page(self) -> QWidget:
        page = QWidget()
        page.setObjectName("root")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(30, 26, 30, 26)
        layout.setSpacing(12)

        hdr = QHBoxLayout()
        tb = QVBoxLayout()
        tb.setSpacing(3)
        t = QLabel("Console Logs")
        t.setObjectName("pageTitle")
        s = QLabel("Sanitized live diagnostic output (tokens, proxy credentials, and cookie paths are redacted automatically).")
        s.setObjectName("pageSubtitle")
        s.setWordWrap(True)
        tb.addWidget(t)
        tb.addWidget(s)
        hdr.addLayout(tb, 1)

        copy_btn = QPushButton("  Copy")
        copy_btn.setObjectName("secondaryBtn")
        copy_btn.setIcon(get_icon("copy", "#C2CAD8", 13))
        copy_btn.setIconSize(QSize(13, 13))
        copy_btn.clicked.connect(lambda: QGuiApplication.clipboard().setText(self.log_view.toPlainText()))
        clear_btn = QPushButton("Clear")
        clear_btn.setObjectName("secondaryBtn")
        clear_btn.clicked.connect(lambda: self.log_view.clear())
        hdr.addWidget(copy_btn)
        hdr.addWidget(clear_btn)
        layout.addLayout(hdr)

        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumBlockCount(3000)
        self.log_view.setStyleSheet(
            "font-family: 'Cascadia Code', 'Consolas', monospace; font-size: 11.5px;"
            " background-color: #0D0F14; border: 1px solid #222833; border-radius: 11px; color: #9EA8BC; padding: 10px;"
        )
        layout.addWidget(self.log_view, 1)
        return page

    # ----------------------------------------------------------- Settings Sync
    def _load_settings_into_ui(self) -> None:
        st = self.settings
        self.quick_out_lbl.setText(st.output_dir)
        self.opt_playlist.setChecked(st.download_playlist)
        self.opt_subs.setChecked(st.embed_subtitles)
        self.opt_thumb.setChecked(st.embed_thumbnail)
        self.opt_meta.setChecked(st.embed_metadata)
        self.opt_sponsor.setChecked(st.sponsorblock_remove)
        self.opt_chapters.setChecked(st.split_chapters)

        idx = self.quick_cookie_combo.findText(st.cookies_browser)
        if idx >= 0:
            self.quick_cookie_combo.setCurrentIndex(idx)

        self._select_preset(st.default_preset)

        self.set_output_dir.setText(st.output_dir)
        self.set_filename_tmpl.setText(st.filename_template)
        pidx = self.set_default_preset.findData(st.default_preset)
        if pidx >= 0:
            self.set_default_preset.setCurrentIndex(pidx)
        self.set_sub_lang.setText(st.subtitle_lang)
        self.set_playlist_subfolder.setChecked(st.create_playlist_subfolder)
        self.set_clipboard_monitor.setChecked(st.clipboard_monitor)
        self.set_no_overwrites.setChecked(st.no_overwrites)
        self.set_restrict_fn.setChecked(st.restrict_filenames)
        self.set_fragments.setValue(int(st.concurrent_fragments or 8))
        self.set_parallel.setValue(int(st.max_parallel_downloads or 3))
        self.set_rate_limit.setText(st.rate_limit)
        bidx = self.set_cookies_browser.findText(st.cookies_browser)
        if bidx >= 0:
            self.set_cookies_browser.setCurrentIndex(bidx)
        self.set_cookies_file.setText(st.cookies_file)
        self.set_proxy.setText(st.proxy)
        self.set_ytdlp_path.setText(st.ytdlp_path)
        self.set_ffmpeg_path.setText(st.ffmpeg_path)
        self.set_extra_args.setText(st.extra_args)

    def _save_settings_from_ui(self) -> None:
        raw_proxy = self.set_proxy.text().strip()
        if raw_proxy and not validate_proxy_url(raw_proxy):
            QMessageBox.warning(self, "Invalid Proxy", "Use http://, https://, socks4://, or socks5:// with a valid host.")
            return
        raw_rate = self.set_rate_limit.text().strip()
        if raw_rate and not validate_rate_limit(raw_rate):
            QMessageBox.warning(self, "Invalid Speed Limit", "Use formats like 500K, 10M, or leave blank for unlimited.")
            return
        safe_extra, blocked = filter_extra_args(self.set_extra_args.text().strip())
        if blocked:
            QMessageBox.warning(
                self,
                "Disallowed Flags Removed",
                f"For security, these yt-dlp flags were blocked and removed:\n{', '.join(blocked)}",
            )

        st = self.settings
        st.output_dir = self.set_output_dir.text().strip() or st.output_dir
        st.filename_template = validate_filename_template(self.set_filename_tmpl.text().strip())
        st.default_preset = self.set_default_preset.currentData() or "best_mp4"
        st.subtitle_lang = self.set_sub_lang.text().strip() or "en.*"
        st.create_playlist_subfolder = self.set_playlist_subfolder.isChecked()
        st.clipboard_monitor = self.set_clipboard_monitor.isChecked()
        st.no_overwrites = self.set_no_overwrites.isChecked()
        st.restrict_filenames = self.set_restrict_fn.isChecked()
        st.concurrent_fragments = self.set_fragments.value()
        st.max_parallel_downloads = self.set_parallel.value()
        st.rate_limit = validate_rate_limit(raw_rate)
        st.cookies_browser = self.set_cookies_browser.currentText()
        st.cookies_file = self.set_cookies_file.text().strip()
        st.proxy = validate_proxy_url(raw_proxy)
        st.ytdlp_path = self.set_ytdlp_path.text().strip()
        st.ffmpeg_path = self.set_ffmpeg_path.text().strip()
        st.extra_args = " ".join(safe_extra)

        self.store.save_settings(st)
        self._load_settings_into_ui()
        self._check_tools_async()
        self._dispatch_queue()
        self.statusBar().showMessage("Settings validated and saved locally.", 4000)

    def _select_preset(self, preset_id: str) -> None:
        if preset_id not in PRESET_BY_ID:
            preset_id = "best_mp4"
        self.preset_combo.blockSignals(True)
        idx = self.preset_combo.findData(preset_id)
        if idx >= 0:
            self.preset_combo.setCurrentIndex(idx)
        self.preset_combo.blockSignals(False)
        btn = self.preset_chip_buttons.get(preset_id)
        if btn:
            btn.setChecked(True)
        else:
            self.preset_chip_group.setExclusive(False)
            for b in self.preset_chip_buttons.values():
                b.setChecked(False)
            self.preset_chip_group.setExclusive(True)

    def _on_preset_combo_changed(self) -> None:
        self._select_preset(self.preset_combo.currentData() or "best_mp4")

    def _choose_output_dir(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Choose Download Folder", self.settings.output_dir)
        if folder:
            self.settings.output_dir = folder
            self.quick_out_lbl.setText(folder)
            self.set_output_dir.setText(folder)
            self.store.save_settings(self.settings)

    def _choose_cookies_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Select cookies.txt", "", "Text Files (*.txt);;All Files (*.*)")
        if path:
            self.set_cookies_file.setText(path)

    def _choose_exe(self, target: QLineEdit, title: str) -> None:
        path, _ = QFileDialog.getOpenFileName(self, title, "", "Executables (*.exe);;All Files (*.*)")
        if path:
            target.setText(path)

    def _open_downloads_dir(self) -> None:
        d = Path(self.settings.output_dir)
        d.mkdir(parents=True, exist_ok=True)
        open_path_in_os(str(d), parent=self)

    # ------------------------------------------------------- Clipboard & Drag-Drop
    def _on_clipboard_changed(self) -> None:
        if not self.settings.clipboard_monitor or self._shutting_down:
            return
        raw = QGuiApplication.clipboard().text() or ""
        if len(raw) > 4096:
            return
        text = raw.strip()
        if not text or text == self._last_clipboard:
            return
        self._last_clipboard = text
        url = extract_single_clipboard_url(text)
        if url and url != self.url_input.text().strip():
            self._clipboard_url = url
            safe_display = redact_url(url)
            short = safe_display if len(safe_display) <= 84 else safe_display[:81] + "..."
            self.clip_lbl.setText(f"Copied link detected  ·  {short}")
            self.clip_banner.show()

    def _use_clipboard_url(self) -> None:
        if self._clipboard_url and validate_url(self._clipboard_url):
            self.url_input.setText(self._clipboard_url)
            self.clip_banner.hide()
            self._switch_page(0)
            self._start_analyze()

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasText() or event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent) -> None:
        md = event.mimeData()
        urls: List[str] = []
        if md.hasUrls():
            for qu in md.urls():
                if qu.isLocalFile():
                    fp = Path(qu.toLocalFile())
                    if fp.suffix.lower() == ".txt" and fp.is_file() and fp.stat().st_size <= 2 * 1024 * 1024:
                        urls.extend(extract_urls(fp.read_text(encoding="utf-8", errors="ignore")))
                else:
                    s = qu.toString()
                    if validate_url(s):
                        urls.append(s)
        elif md.hasText():
            urls.extend(extract_urls(md.text()))
        urls = urls[:MAX_BATCH_URLS]
        if not urls:
            return
        if len(urls) == 1:
            self.url_input.setText(urls[0])
            self._switch_page(0)
            self._start_analyze()
        else:
            for u in urls:
                self._enqueue_url(u)
            self._switch_page(1)
            self.statusBar().showMessage(f"Added {len(urls)} dropped URLs to queue.", 4000)

    # -------------------------------------------------------------- Tools & Sites
    def _check_tools_async(self) -> None:
        settings_copy = replace(self.settings)

        def _worker() -> None:
            yp = find_ytdlp(settings_copy.ytdlp_path) or ""
            yv = get_tool_version(yp, ["--version"]) if yp else "Not found"
            fp = find_ffmpeg(settings_copy.ffmpeg_path) or ""
            fv = get_tool_version(fp, ["-version"]) if fp else "Not found"
            if not self._shutting_down:
                self.bridge.tools_checked.emit(yp, yv, fp, fv)

        threading.Thread(target=_worker, daemon=True).start()

    def _on_tools_checked(self, yp: str, yv: str, fp: str, fv: str) -> None:
        if yp:
            self.sb_ytdlp_lbl.setText(f"yt-dlp   {yv[:16]}")
            self.sb_ytdlp_lbl.setStyleSheet("font-size: 11.5px; color: #52C290; font-weight: 500;")
            self.set_ytdlp_info.setText(
                f"<b>yt-dlp:</b> {html.escape(yv)}  <span style='color:#6C7689'>({html.escape(yp)})</span>"
            )
        else:
            self.sb_ytdlp_lbl.setText("yt-dlp   Missing")
            self.sb_ytdlp_lbl.setStyleSheet("font-size: 11.5px; color: #E18484; font-weight: 500;")
            self.set_ytdlp_info.setText(
                "<b>yt-dlp:</b> <span style='color:#E18484'>Not found</span> — configure path below."
            )

        if fp:
            raw_ver = fv.split("Copyright")[0].replace("ffmpeg version", "").strip()
            short_ff = raw_ver.split("-g")[0][:14]
            self.sb_ffmpeg_lbl.setText(f"ffmpeg   {short_ff or 'Ready'}")
            self.sb_ffmpeg_lbl.setStyleSheet("font-size: 11.5px; color: #52C290; font-weight: 500;")
            self.set_ffmpeg_info.setText(
                f"<b>ffmpeg:</b> {html.escape(fv)}  <span style='color:#6C7689'>({html.escape(fp)})</span>"
            )
        else:
            self.sb_ffmpeg_lbl.setText("ffmpeg   Missing")
            self.sb_ffmpeg_lbl.setStyleSheet("font-size: 11.5px; color: #D9AD5B; font-weight: 500;")
            self.set_ffmpeg_info.setText(
                "<b>ffmpeg:</b> <span style='color:#D9AD5B'>Not found</span> — needed for merging 4K/MP3 conversion."
            )

    def _run_update_ytdlp(self) -> None:
        self.update_btn.setEnabled(False)
        self.update_btn.setText("  Updating...")
        settings_copy = replace(self.settings)

        def _worker() -> None:
            ok, msg = update_ytdlp(settings_copy, self.bridge.log_line.emit)
            if not self._shutting_down:
                self.bridge.update_finished.emit(ok, msg)

        threading.Thread(target=_worker, daemon=True).start()

    def _on_update_finished(self, ok: bool, msg: str) -> None:
        self.update_btn.setEnabled(True)
        self.update_btn.setText("  Update yt-dlp")
        self._check_tools_async()
        if ok:
            QMessageBox.information(self, "yt-dlp Update", msg)
        else:
            QMessageBox.warning(self, "yt-dlp Update", msg)

    def _load_extractors_async(self) -> None:
        self.sites_count_lbl.setText("Indexing...")
        settings_copy = replace(self.settings)

        def _worker() -> None:
            items = list_extractors(settings_copy)
            if not self._shutting_down:
                self.bridge.extractors_loaded.emit(items)

        threading.Thread(target=_worker, daemon=True).start()

    def _on_extractors_loaded(self, items: list) -> None:
        self._all_extractors = items
        self._filter_extractors()

    def _filter_extractors(self) -> None:
        q = self.sites_search.text().strip().lower()
        filtered = [x for x in self._all_extractors if q in x.lower()] if q else self._all_extractors
        self.sites_list.clear()
        self.sites_list.addItems(filtered)
        self.sites_count_lbl.setText(f"{len(filtered):,} / {len(self._all_extractors):,} extractors")

    # ------------------------------------------------------------ Analyze & Queue
    def _paste_url(self) -> None:
        text = (QGuiApplication.clipboard().text() or "").strip()
        if not text:
            return
        urls = extract_urls(text)
        if len(urls) > 1:
            dlg = BatchAddDialog(self.preset_combo.currentData() or "best_mp4", self)
            dlg.editor.setPlainText("\n".join(urls[:MAX_BATCH_URLS]))
            if dlg.exec():
                for u in dlg.urls:
                    self._enqueue_url(
                        u,
                        preset_id=dlg.selected_preset,
                        download_playlist=dlg.download_playlist,
                        embed_subtitles=dlg.embed_subtitles,
                    )
                self._switch_page(1)
            return
        self.url_input.setText(urls[0] if urls else text[:4096])
        self.clip_banner.hide()

    def _start_analyze(self) -> None:
        urls = extract_urls(self.url_input.text().strip())
        if not urls:
            self.statusBar().showMessage("Enter a valid http:// or https:// URL first.", 4000)
            return
        url = urls[0]
        self.url_input.setText(url)
        self.analyze_btn.setEnabled(False)
        self.analyze_btn.setText("  Analyzing...")
        self.statusBar().showMessage(f"Analyzing {redact_url(url)} ...")

        settings_copy = replace(self.settings)
        cookie_b = self.quick_cookie_combo.currentText()

        def _worker() -> None:
            try:
                info = analyze_url(url, settings_copy, cookies_browser=cookie_b)
                if not self._shutting_down:
                    self.bridge.analyze_done.emit(info)
            except Exception as exc:
                if not self._shutting_down:
                    self.bridge.analyze_error.emit(str(exc))

        threading.Thread(target=_worker, daemon=True).start()

    def _on_analyze_done(self, info: MediaInfo) -> None:
        self._last_analyzed_info = info
        self.analyze_btn.setEnabled(True)
        self.analyze_btn.setText("  Analyze")
        self.preview_card.set_info(info)
        if info.is_playlist:
            self.opt_playlist.setChecked(True)
        self.statusBar().showMessage(f"Analyzed: {info.title}", 5000)

    def _on_analyze_error(self, err: str) -> None:
        self.analyze_btn.setEnabled(True)
        self.analyze_btn.setText("  Analyze")
        self.statusBar().showMessage(f"Analyze failed: {err}", 6000)
        self._append_log(f"[Analyze Error] {err}")
        QMessageBox.warning(
            self,
            "Could Not Analyze URL",
            f"{err}\n\nTip: Select browser cookies for private or age-restricted links, or click Download directly.",
        )

    def _validate_trim_inputs(self) -> Optional[tuple[str, str]]:
        ok_s, ts_s = validate_timestamp(self.trim_start.text())
        if not ok_s:
            QMessageBox.warning(self, "Invalid Trim Start", ts_s)
            return None
        ok_e, ts_e = validate_timestamp(self.trim_end.text())
        if not ok_e:
            QMessageBox.warning(self, "Invalid Trim End", ts_e)
            return None
        return ts_s, ts_e

    def _quick_download(self) -> None:
        trim = self._validate_trim_inputs()
        if trim is None:
            return
        raw = self.url_input.text().strip()
        urls = extract_urls(raw)
        if not urls:
            self.statusBar().showMessage("Enter a valid http:// or https:// URL to download.", 4000)
            return

        if len(urls) > 1:
            for u in urls[:MAX_BATCH_URLS]:
                self._enqueue_url(u)
            self.url_input.clear()
            self._switch_page(1)
            return

        url = urls[0]
        info = self._last_analyzed_info if (self._last_analyzed_info and self._last_analyzed_info.url == url) else None
        self._enqueue_url(
            url,
            title=info.title if info else "",
            extractor=info.extractor if info else "",
            thumbnail_url=info.thumbnail_url if info else "",
            custom_format_id="direct" if (info and info.is_direct_file) else "",
        )
        self.url_input.clear()
        self.clip_banner.hide()

    def _download_from_preview(self, custom_format_id: str) -> None:
        trim = self._validate_trim_inputs()
        if trim is None:
            return
        info = self._last_analyzed_info
        if not info:
            return
        self._enqueue_url(
            info.url,
            title=info.title,
            extractor=info.extractor,
            thumbnail_url=info.thumbnail_url,
            custom_format_id=custom_format_id,
        )
        self.statusBar().showMessage(f"Added to queue: {info.title}", 4000)

    def _open_batch_dialog(self) -> None:
        dlg = BatchAddDialog(self.preset_combo.currentData() or "best_mp4", self)
        if dlg.exec():
            for u in dlg.urls:
                self._enqueue_url(
                    u,
                    preset_id=dlg.selected_preset,
                    download_playlist=dlg.download_playlist,
                    embed_subtitles=dlg.embed_subtitles,
                )
            self._switch_page(1)
            self.statusBar().showMessage(f"Added {len(dlg.urls)} URLs to queue.", 4000)

    def _enqueue_url(
        self,
        url: str,
        preset_id: Optional[str] = None,
        custom_format_id: str = "",
        title: str = "",
        extractor: str = "",
        thumbnail_url: str = "",
        download_playlist: Optional[bool] = None,
        embed_subtitles: Optional[bool] = None,
    ) -> Optional[DownloadTask]:
        url = url.strip()
        if not validate_url(url):
            self._append_log(f"[Security] Rejected invalid URL: {redact_url(url)}")
            return None

        pid = preset_id if (preset_id and preset_id in PRESET_BY_ID) else (self.preset_combo.currentData() or "best_mp4")
        spec = PRESET_BY_ID.get(pid, PRESET_BY_ID["best_mp4"])
        plabel = (
            f"Format {custom_format_id}"
            if (custom_format_id and custom_format_id != "direct")
            else ("Direct File" if custom_format_id == "direct" else spec.short_label)
        )
        task = DownloadTask(
            url=url,
            preset_id=pid,
            preset_label=plabel,
            custom_format_id=custom_format_id,
            output_dir=self.settings.output_dir,
            download_playlist=self.opt_playlist.isChecked() if download_playlist is None else download_playlist,
            embed_subtitles=self.opt_subs.isChecked() if embed_subtitles is None else embed_subtitles,
            embed_thumbnail=self.opt_thumb.isChecked(),
            embed_metadata=self.opt_meta.isChecked(),
            sponsorblock_remove=self.opt_sponsor.isChecked(),
            split_chapters=self.opt_chapters.isChecked(),
            trim_start=self.trim_start.text().strip(),
            trim_end=self.trim_end.text().strip(),
            cookies_browser=self.quick_cookie_combo.currentText(),
            cookies_file=self.settings.cookies_file,
            title=title,
            extractor=extractor,
            thumbnail_url=thumbnail_url if validate_url(thumbnail_url) else "",
        )
        self.tasks[task.task_id] = task
        self.task_order.insert(0, task.task_id)

        home_card = DownloadCard(task)
        self._connect_card_signals(home_card)
        self.active_cards_home[task.task_id] = home_card
        self.home_tasks_layout.insertWidget(0, home_card)

        q_card = DownloadCard(task)
        self._connect_card_signals(q_card)
        self.queue_cards[task.task_id] = q_card
        self.queue_layout.insertWidget(0, q_card)

        self._sync_empty_states()
        self._dispatch_queue()
        return task

    def _connect_card_signals(self, card: DownloadCard) -> None:
        card.cancel_requested.connect(self._cancel_task)
        card.retry_requested.connect(self._retry_task)
        card.remove_requested.connect(self._remove_task)

    def _dispatch_queue(self) -> None:
        if self._shutting_down:
            return
        max_p = max(1, min(8, int(self.settings.max_parallel_downloads or 3)))
        if len(self.runners) >= max_p:
            return
        for tid in reversed(self.task_order):
            if len(self.runners) >= max_p:
                break
            task = self.tasks.get(tid)
            if task and task.status == "Queued" and tid not in self.runners:
                self._start_task(task)

    def _start_task(self, task: DownloadTask) -> None:
        settings_copy = replace(self.settings)

        def _safe_update(snap: DownloadTask) -> None:
            if not self._shutting_down:
                self.bridge.task_updated.emit(snap)

        def _safe_log(msg: str) -> None:
            if not self._shutting_down:
                self.bridge.log_line.emit(msg)

        runner = DownloadRunner(
            task=task.snapshot(),
            settings=settings_copy,
            on_update=_safe_update,
            on_log=_safe_log,
        )
        self.runners[task.task_id] = runner
        threading.Thread(target=runner.run, daemon=True).start()

    def _on_task_updated(self, snap: DownloadTask) -> None:
        if self._shutting_down:
            return
        if snap.task_id not in self.tasks:
            return
        self.tasks[snap.task_id] = snap

        hc = self.active_cards_home.get(snap.task_id)
        if hc:
            hc.update_task(snap)
        qc = self.queue_cards.get(snap.task_id)
        if qc:
            qc.update_task(snap)

        finished = snap.status in ("Completed", "Failed", "Cancelled")
        if finished and snap.task_id in self.runners:
            self.runners.pop(snap.task_id, None)
            if snap.status == "Completed":
                self._record_history(snap)
                self.statusBar().showMessage(f"Completed: {snap.title or redact_url(snap.url)}", 5000)
            elif snap.status == "Failed":
                self.statusBar().showMessage(f"Failed: {snap.error_message}", 5000)
            self._dispatch_queue()

        self._apply_queue_filter()
        self._update_nav_counts()

    def _record_history(self, task: DownloadTask) -> None:
        entry = task.to_history_entry()
        self.history = [h for h in self.history if h.get("task_id") != task.task_id]
        self.history.insert(0, entry)
        self.store.save_history(self.history)
        self._refresh_history_ui()

    def _cancel_task(self, task_id: str) -> None:
        runner = self.runners.get(task_id)
        if runner:
            runner.cancel()
        else:
            task = self.tasks.get(task_id)
            if task and task.status == "Queued":
                task.status = "Cancelled"
                self._on_task_updated(task.snapshot())

    def _retry_task(self, task_id: str) -> None:
        task = self.tasks.get(task_id)
        if not task:
            return
        task.status = "Queued"
        task.progress = 0.0
        task.error_message = ""
        task.speed_text = ""
        task.eta_text = ""
        self._on_task_updated(task.snapshot())
        self._dispatch_queue()

    def _remove_task(self, task_id: str) -> None:
        if task_id in self.runners:
            return
        self.tasks.pop(task_id, None)
        if task_id in self.task_order:
            self.task_order.remove(task_id)
        for mapping in (self.active_cards_home, self.queue_cards):
            card = mapping.pop(task_id, None)
            if card:
                card.deleteLater()
        self._sync_empty_states()
        self._update_nav_counts()

    def _retry_all_failed(self) -> None:
        for tid in list(self.task_order):
            t = self.tasks.get(tid)
            if t and t.status in ("Failed", "Cancelled"):
                self._retry_task(tid)

    def _cancel_all(self) -> None:
        for tid in list(self.task_order):
            t = self.tasks.get(tid)
            if t and t.status in ("Queued", "Fetching", "Downloading", "Merging"):
                self._cancel_task(tid)

    def _clear_completed(self) -> None:
        for tid in list(self.task_order):
            t = self.tasks.get(tid)
            if t and t.status == "Completed":
                self._remove_task(tid)

    def _set_queue_filter(self, name: str) -> None:
        self._queue_filter = name
        self._apply_queue_filter()

    def _apply_queue_filter(self) -> None:
        f = self._queue_filter
        for tid, card in self.queue_cards.items():
            t = self.tasks.get(tid)
            if not t:
                continue
            if f == "All":
                card.setVisible(True)
            elif f == "Active":
                card.setVisible(t.status in ("Queued", "Fetching", "Downloading", "Merging"))
            elif f == "Completed":
                card.setVisible(t.status == "Completed")
            elif f == "Failed":
                card.setVisible(t.status in ("Failed", "Cancelled"))

    def _sync_empty_states(self) -> None:
        has_items = bool(self.task_order)
        self.home_empty.setVisible(not has_items)
        self.queue_empty.setVisible(not has_items)
        self.home_count_lbl.setText(f"{len(self.task_order)} item{'s' if len(self.task_order) != 1 else ''}")

    def _update_nav_counts(self) -> None:
        active = sum(1 for t in self.tasks.values() if t.status in ("Queued", "Fetching", "Downloading", "Merging"))
        self.nav_buttons[1].setText(f"  Queue ({active})" if active > 0 else "  Queue")

    # ----------------------------------------------------------------- History UI
    def _refresh_history_ui(self) -> None:
        while self.history_layout.count():
            item = self.history_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        q = self.history_search.text().strip().lower() if hasattr(self, "history_search") else ""
        shown = 0
        for entry in self.history:
            hay = f"{entry.get('title', '')} {entry.get('url', '')} {entry.get('extractor', '')}".lower()
            if q and q not in hay:
                continue
            card = HistoryCard(entry)
            card.redownload_requested.connect(self._redownload_from_history)
            card.delete_requested.connect(self._delete_history_item)
            self.history_layout.addWidget(card)
            shown += 1
            if shown >= 150:
                break

        self.history_empty.setVisible(shown == 0)

    def _redownload_from_history(self, url: str, preset_id: str) -> None:
        if not validate_url(url):
            return
        self._enqueue_url(url, preset_id=preset_id)
        self._switch_page(1)

    def _delete_history_item(self, task_id: str) -> None:
        self.history = [h for h in self.history if h.get("task_id") != task_id]
        self.store.save_history(self.history)
        self._refresh_history_ui()

    def _clear_history(self) -> None:
        if not self.history:
            return
        res = QMessageBox.question(
            self,
            "Clear History",
            "Remove all entries from your download history?\n(Downloaded files on disk will NOT be deleted.)",
        )
        if res == QMessageBox.StandardButton.Yes:
            self.history = []
            self.store.save_history(self.history)
            self._refresh_history_ui()

    # --------------------------------------------------------------------- Logs
    def _append_log(self, line: str) -> None:
        ts = time.strftime("%H:%M:%S")
        self.log_view.appendPlainText(f"[{ts}] {line}")

    def closeEvent(self, event) -> None:
        self._shutting_down = True
        self._history_timer.stop()
        self._sites_timer.stop()
        for runner in list(self.runners.values()):
            runner.cancel()
        self.runners.clear()
        try:
            self.store.save_settings(self.settings)
        except Exception:
            pass
        super().closeEvent(event)
