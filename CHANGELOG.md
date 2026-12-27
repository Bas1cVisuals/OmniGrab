# Changelog

All notable changes to **OmniGrab** are documented in this file. The project follows [Semantic Versioning](https://semver.org/).

## [v2.0.0] — 2026-12-27 *(Hardened Engine, Vector UI & Windows Installers)*

### Security Hardening (`omnigrab/security.py`)
- **Option / CLI Injection Protection** — Strict `http://`/`https://` URL validation plus mandatory `--` separator before every URL passed to `yt-dlp`, strict regex checks for `format_id`, `subtitle_lang`, `rate_limit`, `proxy`, and `trim_start`/`trim_end` timestamps.
- **Disallowed Flag Filtering** — Blocks dangerous execution/config/path override flags inside `extra_args` (`--exec`, `--exec-before-download`, `--config-location`, `--plugin-dirs`, `--netrc-cmd`, `--batch-file`, `-a`, `--load-info-json`, `--paths`, `-o`, `--cookies`, etc.) with clear console warnings.
- **Executable Auto-Launch Guard** — Clicking **Open** on risky executable or script extensions (`.exe`, `.bat`, `.cmd`, `.ps1`, `.vbs`, `.js`, `.msi`, `.scr`, `.lnk`, `.hta`, `.jar`, etc.) reveals the file in Explorer with a warning instead of executing it.
- **Path Traversal & Windows Reserved Names** — Sanitizes filenames against `..`, separators, control chars, and Windows device names (`CON`, `PRN`, `AUX`, `NUL`, `COM1`–`COM9`, `LPT1`–`LPT9`); enforces resolved directory containment on output paths and `.part` temp files.
- **Atomic `.part` Direct Downloads** — Streams direct HTTP(S) downloads into temporary `.part` files and atomically replaces the target only after completion, preventing corrupt files and accidental deletion on cancel.
- **SSRF & Redirect Validation** — Manual redirect validation (max 8 hops, HTTP(S) only, blocks `169.254.169.254` cloud metadata IP). Background thumbnail fetches additionally block private/loopback LAN hosts, enforce `Content-Type: image/*`, and stream-cap bytes without trusting `Content-Length`.
- **Secret Redaction** — Masks query tokens/signatures (`token`, `sig`, `key`, `auth`, `password`, `session`, etc.), proxy credentials (`user:pass@`), and cookie file paths in logs and clipboard banners.
- **Rich-Text / HTML Injection Protection** — Explicit `PlainText` mode on external labels and `html.escape()` on Settings tool-path HTML.
- **Hardened Config Store** — Thread-safe atomic JSON writes, strict type validation/clamping on every setting and history record, and `shutil.which("winget")` resolution for updater calls.

### UI & Design System
- **Procedural Vector Icon System** — Replaced all Unicode emojis/symbols with crisp 2x DPI-sharp vector icons (`omnigrab/icons.py`), plus generated PNG control glyphs for visible checkbox checkmarks, combo chevrons, and spinbox arrows.
- **Calm Obsidian / Slate Theme** — Low-glare tonal surface ladder (`#0F1115` → `#161A21`) with soft `#E3E7EF` typography, harmonious indigo-blue gradient accents, hairline borders, and balanced semantic status colors.
- **Performance & Polish** — Smooth `QPropertyAnimation` progress bars, eliminated per-tick stylesheet repolish thrashing, immutable `task.snapshot()` worker signals, bounded LRU thumbnail cache with in-flight deduplication, 160 ms debounced search, aligned card action buttons, clean `_shutting_down` exit guard.

### Packaging & Distribution
- Added standalone single-file **`OmniGrab-Portable-v2.0.0.exe`** (PyInstaller).
- Added native Windows installer **`OmniGrab-Setup-v2.0.0.exe`** (Inno Setup 6, LZMA2, per-user install, optional Desktop & Start Menu shortcuts, clean uninstaller).

---

## [v1.0.0] — 2026-12-27 *(Initial Release)*

### Added
- Native Windows desktop app built with **PySide6 (Qt 6)** wrapping local **`yt-dlp`** and **`ffmpeg`**.
- **Universal Media Support** — 1,750+ supported sites plus direct HTTP file fallback.
- **Analyze & Format Picker** — Thumbnail, title, uploader, duration, views, resolution chips (`4K`/`2K`/`1080p`/`720p`/`480p`), and exact format selector.
- **Quality Presets** — Best MP4, Best Raw/MKV, `2160p`–`360p`, MP3 (`320k`/`192k`), M4A, FLAC, and WAV extraction.
- **Power Options** — Playlists, subtitles, embedded thumbnail & metadata, SponsorBlock removal, chapter splitting, clip trim (`Start → End`), browser cookies / `cookies.txt`, concurrent fragments (`-N`), simultaneous queue jobs, speed limit, and proxy support.
- **Batch Add & Drag-and-Drop** — Multi-URL paste dialog, `.txt` import, clipboard link detection banner.
- **Offline History & Supported Sites Index** — Searchable local history and offline `yt-dlp` extractor browser.
- **1-Click Engine Updater** — Update `yt-dlp` straight from Settings.
- Silent VBS launcher, batch launcher, and PyInstaller build script.

---

## Roadmap (Planned Future Releases)
- **v2.1.0** — Browser extension / native-messaging 1-click send-to-OmniGrab, optional system tray minimize & completion notifications.
- **v2.2.0** — Built-in scheduled downloads, bandwidth scheduling, watch-folder `.txt` auto-import.
- **v2.3.0** — Persistent queue resume across app restarts, portable mode toggle (`data/` beside EXE), optional bundled `yt-dlp` + `ffmpeg` auto-bootstrap for fresh PCs.
