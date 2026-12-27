"""Modal dialogs for OmniGrab (Batch Add URLs)."""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .config import PRESETS
from .engine import extract_urls
from .icons import get_icon
from .security import MAX_BATCH_URLS


class BatchAddDialog(QDialog):
    """Add multiple validated URLs at once from pasted text or a .txt file."""

    def __init__(self, default_preset: str, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Batch Add URLs — OmniGrab")
        self.resize(620, 440)

        self.urls: List[str] = []
        self.selected_preset: str = default_preset
        self.download_playlist: bool = False
        self.embed_subtitles: bool = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(12)

        title = QLabel("Batch Download Queue")
        title.setStyleSheet("font-size: 18px; font-weight: 700; color: #EAEEF5;")
        layout.addWidget(title)

        sub = QLabel(
            f"Paste up to {MAX_BATCH_URLS} links (one per line or mixed text — valid HTTP/HTTPS URLs are extracted automatically) or import a .txt file."
        )
        sub.setWordWrap(True)
        sub.setStyleSheet("font-size: 12px; color: #8892A5;")
        layout.addWidget(sub)

        self.editor = QPlainTextEdit()
        self.editor.setPlaceholderText(
            "https://www.youtube.com/watch?v=...\n"
            "https://www.facebook.com/reel/...\n"
            "https://x.com/user/status/...\n"
            "https://example.com/direct-video.mp4"
        )
        layout.addWidget(self.editor, 1)

        import_row = QHBoxLayout()
        import_btn = QPushButton("  Import .txt File")
        import_btn.setObjectName("secondaryBtn")
        import_btn.setIcon(get_icon("folder", "#CDD4E0", 14))
        import_btn.setIconSize(QSize(14, 14))
        import_btn.clicked.connect(self._import_file)
        import_row.addWidget(import_btn)

        self.count_lbl = QLabel("0 valid URLs detected")
        self.count_lbl.setStyleSheet("font-size: 12px; color: #8A96EC; font-weight: 600;")
        import_row.addWidget(self.count_lbl)
        import_row.addStretch(1)
        layout.addLayout(import_row)

        opts_row = QHBoxLayout()
        opts_row.setSpacing(12)
        p_lbl = QLabel("Preset")
        p_lbl.setObjectName("fieldLabel")
        opts_row.addWidget(p_lbl)
        self.preset_combo = QComboBox()
        for p in PRESETS:
            self.preset_combo.addItem(p.label, p.id)
        idx = self.preset_combo.findData(default_preset)
        if idx >= 0:
            self.preset_combo.setCurrentIndex(idx)
        opts_row.addWidget(self.preset_combo, 1)

        self.playlist_chk = QCheckBox("Playlists")
        self.subs_chk = QCheckBox("Subtitles")
        opts_row.addWidget(self.playlist_chk)
        opts_row.addWidget(self.subs_chk)
        layout.addLayout(opts_row)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        cancel_btn = QPushButton("Cancel")
        cancel_btn.setObjectName("secondaryBtn")
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)

        add_btn = QPushButton("  Add All to Queue")
        add_btn.setObjectName("primaryBtn")
        add_btn.setIcon(get_icon("plus", "#F2F5FA", 15))
        add_btn.setIconSize(QSize(15, 15))
        add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        add_btn.clicked.connect(self._accept)
        btn_row.addWidget(add_btn)
        layout.addLayout(btn_row)

        self.editor.textChanged.connect(self._update_count)

    def _update_count(self) -> None:
        found = extract_urls(self.editor.toPlainText())
        capped = min(len(found), MAX_BATCH_URLS)
        suffix = f" (capped at {MAX_BATCH_URLS})" if len(found) > MAX_BATCH_URLS else ""
        self.count_lbl.setText(f"{capped} valid URL{'s' if capped != 1 else ''} detected{suffix}")

    def _import_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Import URL List", "", "Text Files (*.txt);;All Files (*.*)")
        if not path:
            return
        try:
            fp = Path(path)
            if fp.stat().st_size > 2 * 1024 * 1024:
                QMessageBox.warning(self, "File Too Large", "Please choose a text file smaller than 2 MB.")
                return
            content = fp.read_text(encoding="utf-8", errors="ignore")
            existing = self.editor.toPlainText().strip()
            self.editor.setPlainText((existing + "\n" if existing else "") + content)
        except Exception as exc:
            QMessageBox.warning(self, "Import Failed", str(exc))

    def _accept(self) -> None:
        urls = extract_urls(self.editor.toPlainText())[:MAX_BATCH_URLS]
        if not urls:
            QMessageBox.information(self, "No Valid URLs", "Please paste at least one valid http:// or https:// URL.")
            return
        self.urls = urls
        self.selected_preset = self.preset_combo.currentData() or "best_mp4"
        self.download_playlist = self.playlist_chk.isChecked()
        self.embed_subtitles = self.subs_chk.isChecked()
        self.accept()
