"""Refined low-glare obsidian/slate design system & QSS for OmniGrab."""

from __future__ import annotations

from pathlib import Path

# Harmonized tonal palette (calm contrast, consistent cool-slate hues)
PALETTE = {
    "bg_canvas": "#0F1115",
    "bg_sidebar": "#13161C",
    "bg_card": "#171B22",
    "bg_elevated": "#1D222B",
    "bg_inset": "#101318",
    "border_subtle": "#222833",
    "border_default": "#2A313E",
    "border_hover": "#384254",
    "text_primary": "#E3E7EF",
    "text_secondary": "#98A2B3",
    "text_muted": "#6C7689",
    "accent": "#6370DF",
    "accent_hover": "#727FE6",
    "accent_soft": "rgba(99, 112, 223, 0.14)",
    "accent_border": "rgba(114, 127, 230, 0.36)",
    "success": "#42B883",
    "warning": "#D4A04B",
    "error": "#DA6B6B",
}


def build_qss(ui_assets_dir: Path) -> str:
    """Build QSS stylesheet with resolved crisp local UI glyph paths."""
    check_url = (ui_assets_dir / "check.png").resolve().as_posix()
    chev_down = (ui_assets_dir / "chevron_down.png").resolve().as_posix()
    chev_down_sm = (ui_assets_dir / "chevron_down_sm.png").resolve().as_posix()
    chev_up_sm = (ui_assets_dir / "chevron_up_sm.png").resolve().as_posix()

    return f"""
* {{
    font-family: "Segoe UI Variable Text", "Segoe UI", "Inter", sans-serif;
    color: #E3E7EF;
    selection-background-color: #4D58B8;
    selection-color: #F2F5FA;
}}

QMainWindow, QDialog, QWidget#root {{
    background-color: #0F1115;
}}

QWidget#sidebar {{
    background-color: #13161C;
    border-right: 1px solid #202530;
}}

QLabel#brandTitle {{
    font-size: 16.5px;
    font-weight: 700;
    color: #EAEEF5;
    letter-spacing: 0.2px;
}}

QLabel#brandSubtitle {{
    font-size: 11px;
    color: #6C7689;
}}

QPushButton#navBtn {{
    text-align: left;
    padding: 9px 12px;
    border-radius: 9px;
    border: 1px solid transparent;
    background-color: transparent;
    color: #8E98AA;
    font-size: 13px;
    font-weight: 500;
}}

QPushButton#navBtn:hover {{
    background-color: #1A1E27;
    color: #D8DDE7;
}}

QPushButton#navBtn:checked {{
    background-color: rgba(99, 112, 223, 0.13);
    border: 1px solid rgba(114, 127, 230, 0.28);
    color: #EAEEF5;
    font-weight: 600;
}}

QLabel#pageTitle {{
    font-size: 22px;
    font-weight: 700;
    color: #EAEEF5;
    letter-spacing: -0.2px;
}}

QLabel#pageSubtitle {{
    font-size: 12.5px;
    color: #8892A5;
}}

QLabel#sectionLabel {{
    font-size: 10.5px;
    font-weight: 700;
    color: #6C7689;
    letter-spacing: 0.9px;
}}

QLabel#mutedText {{
    color: #7D879A;
    font-size: 12px;
}}

QLabel#fieldLabel {{
    color: #A6B0C2;
    font-size: 12.5px;
    font-weight: 500;
}}

QFrame#card, QFrame#statCard {{
    background-color: #161A21;
    border: 1px solid #232934;
    border-radius: 13px;
}}

QFrame#heroCard {{
    background-color: #161A21;
    border: 1px solid #272E3B;
    border-radius: 15px;
}}

QFrame#taskCard {{
    background-color: #161A21;
    border: 1px solid #222833;
    border-radius: 12px;
}}

QFrame#taskCard:hover {{
    border: 1px solid #303949;
    background-color: #191D26;
}}

QFrame#previewCard {{
    background-color: #161A22;
    border: 1px solid #2B3344;
    border-radius: 13px;
}}

QFrame#clipboardBanner {{
    background-color: rgba(99, 112, 223, 0.10);
    border: 1px solid rgba(114, 127, 230, 0.30);
    border-radius: 10px;
}}

QFrame#dividerLine {{
    background-color: #222833;
    max-height: 1px;
    min-height: 1px;
    border: none;
}}

QLineEdit, QPlainTextEdit, QTextEdit, QSpinBox, QComboBox {{
    background-color: #101318;
    border: 1px solid #262D3A;
    border-radius: 9px;
    padding: 7px 11px;
    color: #E3E7EF;
    font-size: 12.5px;
}}

QLineEdit:hover, QComboBox:hover, QSpinBox:hover {{
    border-color: #343E4F;
}}

QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QSpinBox:focus, QComboBox:focus {{
    border: 1px solid #6370DF;
    background-color: #11151B;
}}

QLineEdit#urlInput {{
    font-size: 13.5px;
    padding: 11px 14px;
    border-radius: 10px;
    border: 1px solid #2B3342;
    background-color: #0E1116;
}}

QLineEdit#urlInput:focus {{
    border: 1px solid #6370DF;
}}

QComboBox {{
    padding-right: 28px;
}}

QComboBox::drop-down {{
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 24px;
    border: none;
    background: transparent;
}}

QComboBox::down-arrow {{
    image: url("{chev_down}");
    width: 12px;
    height: 12px;
}}

QComboBox QAbstractItemView {{
    background-color: #191D26;
    border: 1px solid #2C3444;
    border-radius: 9px;
    padding: 4px;
    outline: none;
    color: #DFE4EE;
    selection-background-color: rgba(99, 112, 223, 0.22);
    selection-color: #EAEEF5;
}}

QSpinBox {{
    padding-right: 26px;
}}

QSpinBox::up-button, QSpinBox::down-button {{
    subcontrol-origin: border;
    width: 20px;
    border: none;
    background: transparent;
}}

QSpinBox::up-button {{
    subcontrol-position: top right;
    margin-top: 2px;
    margin-right: 2px;
}}

QSpinBox::down-button {{
    subcontrol-position: bottom right;
    margin-bottom: 2px;
    margin-right: 2px;
}}

QSpinBox::up-arrow {{
    image: url("{chev_up_sm}");
    width: 10px;
    height: 10px;
}}

QSpinBox::down-arrow {{
    image: url("{chev_down_sm}");
    width: 10px;
    height: 10px;
}}

QPushButton {{
    background-color: #1E232D;
    border: 1px solid #2B3342;
    border-radius: 9px;
    padding: 7px 13px;
    color: #D5DCE8;
    font-size: 12.5px;
    font-weight: 500;
}}

QPushButton:hover {{
    background-color: #252B37;
    border-color: #384254;
    color: #ECEFF5;
}}

QPushButton:pressed {{
    background-color: #1A1F28;
}}

QPushButton:disabled {{
    color: #555E70;
    background-color: #151920;
    border-color: #202530;
}}

QPushButton#primaryBtn {{
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #5E6AD2, stop:1 #4B7EB8);
    border: 1px solid rgba(255, 255, 255, 0.08);
    color: #F2F5FA;
    font-size: 13px;
    font-weight: 600;
    padding: 10px 18px;
    border-radius: 10px;
}}

QPushButton#primaryBtn:hover {{
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #6975DC, stop:1 #568AC5);
}}

QPushButton#primaryBtn:pressed {{
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #525EC4, stop:1 #4272A8);
}}

QPushButton#secondaryBtn {{
    background-color: #1B2029;
    border: 1px solid #2A3240;
    color: #CDD4E0;
    font-weight: 500;
    padding: 9px 14px;
    border-radius: 9px;
}}

QPushButton#secondaryBtn:hover {{
    background-color: #232935;
    border-color: #384254;
    color: #EAEEF5;
}}

QPushButton#ghostBtn {{
    background-color: transparent;
    border: 1px solid transparent;
    color: #8E98AA;
    font-weight: 500;
    padding: 6px 10px;
    border-radius: 8px;
}}

QPushButton#ghostBtn:hover {{
    background-color: #1D222B;
    color: #E3E7EF;
}}

QPushButton#dangerBtn {{
    background-color: rgba(218, 107, 107, 0.11);
    border: 1px solid rgba(218, 107, 107, 0.28);
    color: #E49A9A;
    padding: 5px 11px;
    border-radius: 8px;
    font-size: 12px;
    font-weight: 500;
}}

QPushButton#dangerBtn:hover {{
    background-color: rgba(218, 107, 107, 0.20);
    border-color: rgba(218, 107, 107, 0.48);
    color: #F4C4C4;
}}

QPushButton#iconBtn {{
    background-color: #1C212B;
    border: 1px solid #28303E;
    border-radius: 7px;
    padding: 4px 10px;
    font-size: 11.5px;
    font-weight: 500;
    color: #C2CAD8;
}}

QPushButton#iconBtn:hover {{
    background-color: #252C39;
    border-color: #384254;
    color: #ECEFF5;
}}

QPushButton#chipBtn {{
    background-color: #12151B;
    border: 1px solid #252C38;
    border-radius: 13px;
    padding: 5px 12px;
    font-size: 11.5px;
    font-weight: 500;
    color: #939DB0;
}}

QPushButton#chipBtn:hover {{
    border-color: #3A4558;
    color: #D9DFE9;
    background-color: #181C24;
}}

QPushButton#chipBtn:checked {{
    background-color: rgba(99, 112, 223, 0.16);
    border-color: rgba(114, 127, 230, 0.55);
    color: #E5E9F5;
    font-weight: 600;
}}

QCheckBox {{
    spacing: 8px;
    color: #B4BDD0;
    font-size: 12.5px;
}}

QCheckBox:hover {{
    color: #E3E7EF;
}}

QCheckBox::indicator {{
    width: 16px;
    height: 16px;
    border-radius: 5px;
    border: 1px solid #353E4F;
    background-color: #101318;
}}

QCheckBox::indicator:hover {{
    border-color: #6370DF;
}}

QCheckBox::indicator:checked {{
    background-color: #5E6AD2;
    border-color: #6E7BE0;
    image: url("{check_url}");
}}

QProgressBar {{
    background-color: #101318;
    border: none;
    border-radius: 3px;
    height: 6px;
    text-align: center;
}}

QProgressBar::chunk {{
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #5E6AD2, stop:1 #5592C4);
    border-radius: 3px;
}}

QProgressBar#doneBar::chunk {{
    background-color: #42B883;
}}

QProgressBar#failBar::chunk {{
    background-color: #DA6B6B;
}}

QProgressBar#mergeBar::chunk {{
    background-color: #D4A04B;
}}

QScrollArea {{
    border: none;
    background-color: transparent;
}}

QScrollBar:vertical {{
    background: transparent;
    width: 8px;
    margin: 2px;
}}

QScrollBar::handle:vertical {{
    background: #28303E;
    border-radius: 4px;
    min-height: 28px;
}}

QScrollBar::handle:vertical:hover {{
    background: #384254;
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    height: 0;
    width: 0;
}}

QScrollBar:horizontal {{
    background: transparent;
    height: 8px;
    margin: 2px;
}}

QScrollBar::handle:horizontal {{
    background: #28303E;
    border-radius: 4px;
    min-width: 28px;
}}

QListWidget {{
    background-color: #13161C;
    border: 1px solid #232934;
    border-radius: 12px;
    padding: 6px;
    outline: none;
}}

QListWidget::item {{
    padding: 7px 12px;
    border-radius: 7px;
    color: #B4BDD0;
}}

QListWidget::item:hover {{
    background-color: #1A1F28;
    color: #E3E7EF;
}}

QListWidget::item:selected {{
    background-color: rgba(99, 112, 223, 0.16);
    color: #EAEEF5;
}}

QToolTip {{
    background-color: #1D222B;
    border: 1px solid #303949;
    color: #E3E7EF;
    padding: 5px 9px;
    border-radius: 7px;
    font-size: 11.5px;
}}

QStatusBar {{
    background-color: #111419;
    border-top: 1px solid #202530;
    color: #7D879A;
    font-size: 11.5px;
    padding-left: 8px;
}}

QMessageBox {{
    background-color: #151921;
}}
"""
