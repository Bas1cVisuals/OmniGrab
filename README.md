<div align="center">

<img src="assets/omnigrab.png" alt="OmniGrab Logo" width="96" height="96" />

# OmniGrab

### Powerful, 100% Free, Offline-First & Security-Hardened Universal Media Downloader for Windows

Download **4K/8K video**, **lossless audio (FLAC / WAV / MP3 320k / M4A)**, **playlists**, **Reels**, **Shorts**, **subtitles**, **trimmed clips**, and **direct files** from **1,750+ websites** — with **zero ads, zero subscriptions, zero accounts, zero cloud uploads, and zero telemetry**.

[![Version](https://img.shields.io/badge/version-2.0.0-6370DF?style=for-the-badge)](https://github.com/Bas1cVisuals/OmniGrab/releases/latest)
[![Platform](https://img.shields.io/badge/platform-Windows%2010%20%7C%2011%20(x64)-4B7EB8?style=for-the-badge&logo=windows)](https://github.com/Bas1cVisuals/OmniGrab/releases)
[![License](https://img.shields.io/badge/license-MIT%20(Free%20Forever)-42B883?style=for-the-badge)](LICENSE)
[![Engine](https://img.shields.io/badge/engine-yt--dlp%20%2B%20FFmpeg-1F2633?style=for-the-badge)](https://github.com/yt-dlp/yt-dlp)
[![Security](https://img.shields.io/badge/security-Hardened%20Local-52C290?style=for-the-badge)](#security-architecture)
[![Patreon](https://img.shields.io/badge/Patreon-Support%20RiteshBera-FF424D?style=for-the-badge&logo=patreon&logoColor=white)](https://www.patreon.com/RiteshBera)
[![Sponsor](https://img.shields.io/badge/Sponsor-%E2%99%A5%20GitHub%20Sponsors-DB61A2?style=for-the-badge&logo=githubsponsors&logoColor=white)](https://github.com/sponsors/Bas1cVisuals)

**[🌐 Website & Online Studio](https://bas1cvisuals.github.io/OmniGrab/)** &nbsp;·&nbsp; **[🪟 Windows Installer (`Setup.exe`)](https://github.com/Bas1cVisuals/OmniGrab/releases/latest)** &nbsp;·&nbsp; **[📦 Portable (`OmniGrab.exe`)](https://github.com/Bas1cVisuals/OmniGrab/releases/latest)** &nbsp;·&nbsp; **[🤖 Android APK (`OmniGrab.apk`)](https://github.com/Bas1cVisuals/OmniGrab/releases/latest)**

</div>

---

## Screenshots

### Download Studio — Smart Link Bar, Format Analyzer & Live Cards
Paste any URL (or let the redacted clipboard banner detect it), analyze exact streams/resolutions, pick quality presets, toggle subtitles/SponsorBlock/chapters, trim exact timestamps, and launch downloads immediately.

![OmniGrab Download Studio](docs/screenshots/01-download-studio.png)

### Queue Manager — Real-Time Multi-Download Control
Filter across `All`, `Active`, `Completed`, and `Failed`, monitor speeds/ETAs with smooth animated progress bars, retry failed tasks, stop individual or all jobs, and jump straight to the saved file or Explorer folder.

![OmniGrab Queue Manager](docs/screenshots/02-queue-manager.png)

| History & Library (Offline Search) | Supported Sites (1,755+ Offline Index) |
| :---: | :---: |
| ![History & Library](docs/screenshots/03-history-library.png) | ![Supported Sites](docs/screenshots/04-supported-sites.png) |

| Settings & Local Security Hardening | Sanitized Console Logs (Secret Redaction) |
| :---: | :---: |
| ![Settings & Security](docs/screenshots/05-settings-security.png) | ![Console Logs](docs/screenshots/06-console-logs.png) |

### Batch Add Dialog — Paste Dozens of Links or Import `.txt`
Drop a wall of mixed text or import a `.txt` list — OmniGrab validates and deduplicates up to 500 `http://`/`https://` URLs at once.

![Batch Add URLs Dialog](docs/screenshots/07-batch-dialog.png)

---

## Why OmniGrab?

Most free downloaders on Windows are bloated with pop-ups, paywalls, speed limits, hidden adware, or risky web wrappers that upload your links to remote servers. **OmniGrab runs 100% locally on your PC.**

| Feature | OmniGrab (Free) | Typical Online / "Free" Downloaders |
| :--- | :---: | :---: |
| **Price** | **$0 Forever (MIT Open Source)** | Subscriptions / Trial Caps |
| **Ads / Pop-ups / Bundleware** | **None** | Heavy ads & trackers |
| **Privacy & Telemetry** | **100% Local & Offline State** | Sends URLs to third-party servers |
| **Max Video Quality** | **4K / 8K Original (`bv*+ba`)** | Locked to 720p / 1080p |
| **Lossless Audio (FLAC / WAV)** | **Yes + MP3 320k / M4A** | Low-bitrate MP3 only |
| **Supported Websites** | **1,755+ extractors + Direct HTTP** | 1–5 major sites |
| **Batch Queue & `.txt` Import** | **Yes (up to 500 URLs)** | Paid tier |
| **Clip Trimming (`Start → End`)** | **Built-in** | Rarely available |
| **Browser Cookies / Private Posts** | **Chrome, Edge, Firefox, Brave, `cookies.txt`** | Rarely supported |
| **Security Hardening** | **CLI injection, SSRF, traversal & exec guards** | Minimal / unverified |

---

## Powerful Features

### Universal Media Engine
- **1,755+ Built-in Extractors** powered locally by **`yt-dlp`** — YouTube (videos, Shorts, playlists, channels), Facebook (videos, Reels, public posts), Instagram, TikTok, X/Twitter, Reddit, Vimeo, Twitch, SoundCloud, Dailymotion, Bilibili, Bandcamp, HLS (`.m3u8`), DASH (`.mpd`), and more.
- **Automatic Direct HTTP Fallback** — When a URL points directly to a file (`.mp4`, `.mkv`, `.webm`, `.mp3`, `.flac`, `.jpg`, `.png`, `.webp`, `.gif`, `.zip`, `.pdf`, etc.) or isn't matched by an extractor, OmniGrab streams it directly with safe atomic `.part` writes and resume-clean progress tracking.
- **1-Click Engine Updater** — Keep `yt-dlp` current straight from **Settings → Update yt-dlp** (automatically supports both `yt-dlp -U` and WinGet-managed installs).

### Precision Quality & Audio Controls
- **Quick Presets**: `Best MP4`, `Best Raw (MKV)`, `4K (2160p)`, `2K (1440p)`, `1080p`, `720p`, `480p`, `360p`, `MP3 320k`, `MP3 192k`, `M4A (AAC)`, `FLAC (Lossless)`, and `WAV`.
- **Analyze & Format Inspector**: Inspect thumbnail, title, uploader, duration, view count, playlist count, resolution chips, codec, FPS, estimated file size, and pick any exact stream format ID.
- **Clip Trimming**: Download only the exact range you want (`00:10 → 01:45`) using `--download-sections`.
- **Smart Extras**: Full playlists (with automatic subfolder organization), embedded subtitles (configurable languages), embedded thumbnail cover art & metadata, SponsorBlock sponsor removal, and chapter splitting.

### Speed, Queue & Workflow
- **Multi-Fragment Acceleration** (`-N 1..32`, default `8`) for blazing-fast downloads.
- **Simultaneous Queue Workers** (`1..8` parallel jobs, default `3`).
- **Batch Add & Drag-and-Drop**: Paste multiple links at once, import `.txt` lists, or drag URLs / `.txt` files anywhere onto the window.
- **Clipboard Link Detection**: Non-intrusive banner auto-detects copied URLs (capped & secret-redacted).
- **Offline Searchable History**: Local download library saved in `%APPDATA%\OmniGrab\`, instant debounced search, 1-click re-download, open file, and reveal in File Explorer.
- **Clean Vector UI**: Calm obsidian/slate dark theme designed to eliminate harsh contrast fatigue, powered by 2x DPI-sharp procedural vector icons (zero blurry emojis) and smooth progress animations.

---

## Security Architecture

OmniGrab v2.0.0 was reverse-engineered and audited end-to-end (`omnigrab/security.py`) so untrusted links, responses, or downloaded files cannot compromise your machine:

| Guard | Protection Implemented |
| :--- | :--- |
| **CLI / Option Injection** | Strict `http://`/`https://` URL validation; mandatory `--` terminator before every URL passed to `yt-dlp`; regex-validated `format_id`, `subtitle_lang`, `rate_limit`, `proxy`, and timestamps. |
| **Disallowed `extra_args` Filtering** | Automatically blocks execution, config, and path-override flags (`--exec`, `--exec-before-download`, `--config-location`, `--plugin-dirs`, `--netrc-cmd`, `--batch-file`, `-a`, `--load-info-json`, `--paths`, `-o`, `--cookies`, etc.). |
| **Executable Auto-Launch Blocking** | Clicking **Open** on downloaded executables/scripts (`.exe`, `.bat`, `.cmd`, `.ps1`, `.vbs`, `.js`, `.msi`, `.scr`, `.lnk`, `.hta`, `.jar`, etc.) reveals the file in Explorer with a warning instead of executing it. |
| **Path Traversal & Reserved Names** | Sanitizes filenames against `..`, path separators, control chars, and Windows reserved device names (`CON`, `PRN`, `AUX`, `NUL`, `COM1`–`COM9`, `LPT1`–`LPT9`); verifies canonical directory containment. |
| **Atomic `.part` Downloads** | Direct downloads write to hidden `.part` temp files and atomically `os.replace()` only upon completion, preventing corruption or deleting existing files on cancel. |
| **SSRF & Redirect Protection** | Manual redirect validation (max 8 hops, HTTP/HTTPS only, blocks `169.254.169.254` cloud metadata). Background thumbnail fetches also block loopback/private LAN IPs, require `Content-Type: image/*`, and stream-cap bytes. |
| **Secret Redaction** | Automatically masks sensitive URL query parameters (`token`, `sig`, `key`, `auth`, `password`, `session`, etc.), proxy credentials (`user:pass@`), and cookie file paths inside the clipboard banner and Console Logs. |
| **HTML / Rich-Text Safety** | Forces `PlainText` on external labels and escapes tool paths via `html.escape()`. |
| **Hardened Persistence** | Thread-safe atomic JSON writes with strict type-checking and range clamping on every setting and history entry. |

---

## Installation (Windows 10 / 11 — 64-bit)

### Option 1: Windows Installer (`Setup.exe`) — Recommended
1. Go to **[Releases](https://github.com/Bas1cVisuals/OmniGrab/releases/latest)**.
2. Download **`OmniGrab-Setup-v2.0.0.exe`**.
3. Run the installer — installs cleanly for your user account (no admin required), adds optional Desktop & Start Menu shortcuts, and includes a proper Windows uninstaller.

### Option 2: Standalone Portable (`OmniGrab.exe`)
1. Download **`OmniGrab-Portable-v2.0.0.exe`** from **[Releases](https://github.com/Bas1cVisuals/OmniGrab/releases/latest)**.
2. Double-click to run immediately — no installation needed!

### Option 3: Android App (`OmniGrab-Android-v2.0.0.apk`) — Seal Alternative
1. Download **`OmniGrab-Android-v2.0.0.apk`** from **[Releases](https://github.com/Bas1cVisuals/OmniGrab/releases/latest)**.
2. Install on Android 7.0+ (includes bundled Python, `yt-dlp`, `FFmpeg`, and `aria2c`).
3. Share any link from YouTube, Instagram, X, Reddit, or Chrome → **Grab with OmniGrab** launches a floating Quick-Grab bottom sheet for 1-tap background downloads!

**Why OmniGrab Android vs. Seal:** Signature Obsidian/Slate dark UI, floating Quick-Grab Share Sheet, true parallel queue (1–4 concurrent), built-in OkHttp atomic `.part` fallback for direct files, full `SecurityGuard` hardening, and seamless `.txt` batch compatibility with OmniGrab Windows.

### External Media Binaries (`yt-dlp` & `ffmpeg`) — Windows Only
OmniGrab auto-detects `yt-dlp` and `ffmpeg` from PATH, WinGet links, a local `bin\` folder beside the EXE, or custom paths set in **Settings**. If you don't have them yet, install both cleanly in 1 command:

```powershell
winget install yt-dlp.yt-dlp
winget install yt-dlp.FFmpeg
```

---

## Version History & Releases

See the full **[CHANGELOG.md](CHANGELOG.md)** for complete notes.

| Version | Status | Highlights |
| :--- | :---: | :--- |
| **[v2.0.0](https://github.com/Bas1cVisuals/OmniGrab/releases/tag/v2.0.0)** | **Latest** | Full security hardening audit (`security.py`), crisp DPI-sharp vector icon system, low-glare obsidian/slate UI overhaul, smooth progress animations, `OmniGrab.exe` & `OmniGrab-Setup.exe` installers. |
| **[v1.0.0](https://github.com/Bas1cVisuals/OmniGrab/releases/tag/v1.0.0)** | Historical | Initial PySide6 desktop release with `yt-dlp` + `ffmpeg` engine, 1,755+ sites, direct HTTP fallback, format analyzer, presets, batch add, trim, cookies, history, and 1-click updater. |
| **v2.1.0** | *Planned* | Browser extension / 1-click send-to-OmniGrab, optional system tray minimize & completion notifications. |
| **v2.2.0** | *Planned* | Scheduled downloads, bandwidth schedules, and watch-folder `.txt` auto-import. |
| **v2.3.0** | *Planned* | Persistent queue resume across restarts, portable `data\` toggle, optional guided `yt-dlp`/`ffmpeg` bootstrap. |

---

## Build from Source

```powershell
git clone https://github.com/Bas1cVisuals/OmniGrab.git
cd OmniGrab

# Install Python dependencies
pip install -r requirements.txt

# Run from source
python main.py

# Or launch silently on Windows (no console window)
wscript "Launch OmniGrab.vbs"

# Build standalone OmniGrab.exe
.\build_exe.bat

# Build Windows Setup Installer (requires Inno Setup 6)
"C:\Users\%USERNAME%\AppData\Local\Programs\Inno Setup 6\ISCC.exe" installer\OmniGrab.iss
```

---

## Project Structure

```text
OmniGrab/
├── main.py                  # App entry point, HiDPI config, asset bootstrap
├── requirements.txt         # PySide6, requests, Pillow
├── build_exe.bat            # 1-click PyInstaller standalone EXE builder
├── Launch OmniGrab.vbs      # Silent zero-console Windows launcher
├── Launch OmniGrab.bat      # Standard Windows launcher
├── installer/
│   └── OmniGrab.iss         # Inno Setup 6 modern Windows installer script
├── assets/
│   ├── omnigrab.ico         # Multi-resolution Windows app icon
│   ├── omnigrab.png         # Logo PNG
│   └── ui/                  # Generated crisp check/chevron glyphs
├── docs/screenshots/        # High-res app showcase screenshots
└── omnigrab/
    ├── __init__.py          # App name & version
    ├── config.py            # Presets, tool discovery, hardened JSON store
    ├── models.py            # Data models & thread-safe task snapshots
    ├── security.py          # URL/flag/path/SSRF/exec guards & redaction
    ├── engine.py            # yt-dlp wrapper, safe direct HTTP fallback, updater
    ├── icons.py             # Procedural DPI-sharp vector icon generator
    ├── theme.py             # Refined low-glare obsidian/slate QSS design system
    ├── widgets.py           # PreviewCard, DownloadCard, HistoryCard, ThumbnailLabel
    ├── dialogs.py           # BatchAddDialog
    └── main_window.py       # Full MainWindow & multi-worker queue manager
```

---

## Support OmniGrab

OmniGrab is **100% free, open-source, and ad-free** on Windows and Android. If it saves you time or helps your workflow:
- **[♥ Support on Patreon (RiteshBera)](https://www.patreon.com/RiteshBera)**
- **[♥ Sponsor @Bas1cVisuals on GitHub Sponsors](https://github.com/sponsors/Bas1cVisuals)**
- **Star the repo** so more people discover free, privacy-respecting tools

## Legal Notice

OmniGrab is intended for downloading media that you own, have permission to download, or that is freely/legally available for offline use. Users are responsible for complying with applicable copyright laws and website terms of service. OmniGrab does not bypass DRM or paid access controls.

---

<div align="center">

Built with care by **BAS1C VISUALS** · Free & Open Source under the [MIT License](LICENSE)

</div>
