"""Entry point for OmniGrab desktop media downloader."""

from __future__ import annotations

import ctypes
import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication

from omnigrab import APP_NAME
from omnigrab.config import APP_DIR
from omnigrab.icons import save_icon_assets
from omnigrab.main_window import MainWindow
from omnigrab.theme import build_qss


def _set_windows_app_id() -> None:
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("OmniGrab.DesktopDownloader.2")
    except Exception:
        pass


def main() -> int:
    _set_windows_app_id()

    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName(APP_NAME)
    app.setFont(QFont("Segoe UI", 10))

    # Generate crisp multi-size app icon + UI control glyph PNGs (check, chevrons)
    assets_dir = APP_DIR / "assets"
    try:
        save_icon_assets(assets_dir)
    except Exception:
        pass

    app.setStyleSheet(build_qss(assets_dir / "ui"))

    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
