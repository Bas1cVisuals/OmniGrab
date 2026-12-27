<div align="center">

<a href="https://omnigrab.bas1cvisuals.online/">
  <img src="docs/assets/github-banner.svg" alt="OmniGrab — Universal Media Downloader for Windows, Android & Web" width="100%" />
</a>

<br />

[![Latest Release](https://img.shields.io/github/v/release/Bas1cVisuals/OmniGrab?style=for-the-badge&color=6370DF&label=Release)](https://github.com/Bas1cVisuals/OmniGrab/releases/latest)
[![Downloads](https://img.shields.io/github/downloads/Bas1cVisuals/OmniGrab/total?style=for-the-badge&color=4B7EB8&label=Downloads)](https://github.com/Bas1cVisuals/OmniGrab/releases)
[![Stars](https://img.shields.io/github/stars/Bas1cVisuals/OmniGrab?style=for-the-badge&color=D4A04B&label=Stars)](https://github.com/Bas1cVisuals/OmniGrab/stargazers)
[![License](https://img.shields.io/badge/License-MIT%20Free%20Forever-42B883?style=for-the-badge)](LICENSE)
[![Patreon](https://img.shields.io/badge/Patreon-Support-FF424D?style=for-the-badge&logo=patreon&logoColor=white)](https://www.patreon.com/RiteshBera)

<br />

### One free, offline-first downloader ecosystem — built with **zero ads inside the apps**, **zero tracking**, and **hardened local security**.

| 🪟 Windows Installer | 📦 Windows Portable | 🤖 Android App | 🌐 Online Studio |
| :---: | :---: | :---: | :---: |
| **[Setup.exe (60 MB)](https://github.com/Bas1cVisuals/OmniGrab/releases/download/v2.0.0/OmniGrab-Setup-v2.0.0.exe)** | **[Portable.exe (58 MB)](https://github.com/Bas1cVisuals/OmniGrab/releases/download/v2.0.0/OmniGrab-Portable-v2.0.0.exe)** | **[Android APK (120 MB)](https://github.com/Bas1cVisuals/OmniGrab/releases/download/v2.0.0/OmniGrab-Android-v2.0.0.apk)** | **[Open Website →](https://omnigrab.bas1cvisuals.online/)** |
| *Recommended · Win 10/11* | *No install required* | *Android 7.0+ · Share Sheet* | *Analyzer & Batch Tool* |

<sub>🔐 Verify every download with <a href="https://github.com/Bas1cVisuals/OmniGrab/releases/latest">SHA-256 Checksums</a> · Built under <strong>BAS1C VISUALS</strong> by Ritesh Bera</sub>

</div>

---

## ⚡ Quick Start in 3 Steps

| **1 · Grab the App** | **2 · Paste or Share a Link** | **3 · Save in Max Quality** |
| :--- | :--- | :--- |
| Install `OmniGrab-Setup-v2.0.0.exe` on Windows or `OmniGrab-Android-v2.0.0.apk` on Android. | Paste any URL, drag & drop a `.txt` list, or tap **Share → Grab with OmniGrab** on Android. | Pick **4K MP4**, **Best Raw**, **MP3 320k**, **FLAC**, **WAV**, subtitles, or exact **Clip Trim** range. |

---

## 🖥 App Preview

<div align="center">
  <img src="docs/screenshots/01-download-studio.png" alt="OmniGrab Windows Download Studio" width="96%" />
  <p><sub><strong>Download Studio</strong> — Smart URL bar, redacted clipboard detector, live 4K stream analyzer, quality chips, trim, cookies &amp; progress cards.</sub></p>
</div>

<table>
  <tr>
    <td width="50%" align="center">
      <img src="docs/screenshots/02-queue-manager.png" alt="Queue Manager" />
      <br /><sub><strong>Queue Manager</strong> — Parallel workers, filter pills, retry &amp; stop controls.</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/screenshots/03-history-library.png" alt="History & Library" />
      <br /><sub><strong>History &amp; Library</strong> — Searchable offline record with 1-click re-grab.</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="docs/screenshots/04-supported-sites.png" alt="Supported Sites" />
      <br /><sub><strong>1,755+ Supported Sites</strong> — Instant offline extractor index.</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/screenshots/05-settings-security.png" alt="Settings & Security" />
      <br /><sub><strong>Settings &amp; Security</strong> — Hardening summary, updater &amp; performance controls.</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="docs/screenshots/06-console-logs.png" alt="Console Logs" />
      <br /><sub><strong>Sanitized Console Logs</strong> — Automatic secret &amp; token redaction.</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/screenshots/07-batch-dialog.png" alt="Batch Add Dialog" />
      <br /><sub><strong>Batch Add Queue</strong> — Paste up to 500 URLs or import <code>.txt</code> files.</sub>
    </td>
  </tr>
</table>

---

## 🌐 One Ecosystem — Pick Your Platform

| Capability | 🪟 Windows App | 🤖 Android App | 🌐 Web Studio |
| :--- | :---: | :---: | :---: |
| **4K / 8K Video + FLAC / MP3 320k** | ✅ | ✅ | Command Gen |
| **1,755+ Sites (`yt-dlp` + `FFmpeg`)** | ✅ Local | ✅ Bundled | Command Gen |
| **Direct HTTP File Downloads** | ✅ Atomic `.part` | ✅ Atomic `.part` | ✅ Direct |
| **Floating Quick-Grab Share Sheet** | Drag & Drop | ✅ One-Tap Sheet | — |
| **Parallel Download Queue** | ✅ `1–8` jobs | ✅ `1–4` jobs | — |
| **Batch URL Extractor (`.txt`)** | ✅ Up to 500 | ✅ Up to 200 | ✅ Up to 500 |
| **Clip Trim (`Start → End`)** | ✅ | ✅ | ✅ |
| **SponsorBlock & Subtitles** | ✅ | ✅ | ✅ |
| **`SecurityGuard` Hardening** | ✅ | ✅ | ✅ |
| **Ads Inside App** | **None** | **None** | Optional Web Ads |

---

## 🛡 How OmniGrab Keeps You Safe

Every untrusted link, filename, redirect, and log line passes through **`SecurityGuard`** (`omnigrab/security.py` / `SecurityGuard.kt`) before touching your disk:

```mermaid
flowchart LR
    A["User Link / Share / .txt"] --> B["SecurityGuard Validation"]
    B -->|"Reject bad scheme / flags"| X["Blocked Safely"]
    B -->|"Valid HTTP(S) + '--' separator"| C{"Media Engine"}
    C -->|"1,755+ extractors"| D["yt-dlp + FFmpeg / aria2c"]
    C -->|"Plain file / fallback"| E["Safe HTTP (.part atomic)"]
    D --> F["Sanitized Filename & Dir Check"]
    E --> F
    F --> G["Local Downloads + Redacted Logs"]
```

<details>
<summary><strong>View full security hardening table (9 protections)</strong></summary>

<br />

| Guard | Protection Implemented |
| :--- | :--- |
| **CLI / Option Injection** | Strict `http://`/`https://` validation + mandatory `--` terminator before every URL passed to `yt-dlp`; regex-checked `format_id`, `subtitle_lang`, `rate_limit`, `proxy`, and timestamps. |
| **Disallowed `extra_args`** | Blocks dangerous flags (`--exec`, `--exec-before-download`, `--config-location`, `--plugin-dirs`, `--netrc-cmd`, `--batch-file`, `-a`, `--load-info-json`, `--paths`, `-o`, `--cookies`, etc.). |
| **Executable Auto-Launch Block** | Refuses to auto-open `.exe`, `.bat`, `.cmd`, `.ps1`, `.vbs`, `.js`, `.apk`, `.sh`, `.msi`, `.scr`, `.lnk`, etc. — reveals safely in File Explorer instead. |
| **Path Traversal & Reserved Names** | Strips `..`, separators & control chars; neutralizes Windows device names (`CON`, `PRN`, `AUX`, `NUL`, `COM1`–`COM9`, `LPT1`–`LPT9`); enforces canonical directory containment. |
| **Atomic `.part` Writes** | Streams direct HTTP downloads to `.part` temp files and atomically replaces the destination only after completion. |
| **SSRF & Redirect Guards** | Manual redirect validation (HTTP/HTTPS only, blocks `169.254.169.254` metadata IP). Background thumbnail fetches also block loopback/LAN IPs and verify `Content-Type: image/*`. |
| **Secret Redaction** | Masks query tokens (`token`, `sig`, `key`, `auth`, `password`, `session`, etc.), proxy credentials (`user:pass@`), and cookie paths in logs and clipboard banners. |
| **Rich-Text / XSS Safety** | Forces `PlainText` on external labels in Qt, escapes HTML paths, and uses safe DOM `textContent` on the website. |
| **Hardened Persistence** | Thread-safe atomic JSON writes with strict type validation and range clamping. |

</details>

---

## 🏆 Why Choose OmniGrab?

| Feature | **OmniGrab** | Typical "Free" Downloaders | Seal *(Android)* |
| :--- | :---: | :---: | :---: |
| **Price & License** | **$0 Forever (MIT)** | Subscriptions / Trial Caps | Free (GPL) |
| **App Ads & Trackers** | **Zero** | Heavy pop-ups & adware | Zero |
| **Windows + Android + Web** | **All 3 Unified** | Windows-only or Web-only | Android-only |
| **Max Quality & Audio** | **4K / 8K + FLAC / WAV** | Locked to 720p / low MP3 | 4K + Audio |
| **Floating Quick-Grab Sheet** | **✅ Yes (Android)** | No | Opens full app |
| **True Parallel Queue** | **✅ Yes (`1–8` Win / `1–4` And)** | Paid tier | Mostly sequential |
| **Direct File HTTP Fallback** | **✅ Atomic `.part`** | Fails often | Limited |
| **Hardened `SecurityGuard`** | **✅ Audited v2.0** | Rarely audited | Basic |

---

## 🗺 Version History & Roadmap

| Version | Status | Summary |
| :--- | :---: | :--- |
| **[v2.0.0](https://github.com/Bas1cVisuals/OmniGrab/releases/tag/v2.0.0)** | **Latest** | Security hardening (`SecurityGuard`), crisp vector UI overhaul, **Windows `Setup.exe` & `Portable.exe`**, **Native Android APK**, and live **GitHub Pages Online Studio** at `omnigrab.bas1cvisuals.online`. |
| **[v1.0.0](https://github.com/Bas1cVisuals/OmniGrab/releases/tag/v1.0.0)** | Historical | Initial PySide6 Windows release with `yt-dlp` + `FFmpeg`, 1,755+ sites, presets, batch add, trim, cookies, history & 1-click updater. |
| **v2.1.0** | *Planned* | Chrome/Edge/Firefox 1-click extension, Windows system tray & completion notifications, slim signed ARM64 APK. |
| **v2.2.0** | *Planned* | Persistent queue resume across restarts, scheduled downloads & watch-folder `.txt` auto-import. |

Full notes in **[CHANGELOG.md](CHANGELOG.md)**.

---

<details>
<summary><strong>🛠 Build from Source &amp; Project Structure</strong></summary>

<br />

#### Windows Desktop
```powershell
git clone https://github.com/Bas1cVisuals/OmniGrab.git
cd OmniGrab
pip install -r requirements.txt
python main.py                  # Run from source
wscript "Launch OmniGrab.vbs"   # Silent Windows launch
.\build_exe.bat                 # Build OmniGrab.exe & OmniGrab-Setup.exe
```

> On a fresh Windows PC, install the external media binaries once:
> ```powershell
> winget install yt-dlp.yt-dlp
> winget install yt-dlp.FFmpeg
> ```

#### Android App
Open [`android/`](android) in **Android Studio** (JDK 17, Android SDK 35+), sync Gradle, and run `assembleDebug` (or build a signed release APK). All native engines (`yt-dlp`, `FFmpeg`, `aria2c`) are bundled via `youtubedl-android`.

#### Directory Map
```text
OmniGrab/
├── main.py                  # Windows entry point
├── omnigrab/                # Core Python app (config, security, engine, icons, theme, UI)
├── android/                 # Native Kotlin + Jetpack Compose Android app
├── docs/                    # Live website (omnigrab.bas1cvisuals.online) & screenshots
├── installer/OmniGrab.iss   # Inno Setup 6 modern Windows installer script
├── assets/                  # App icons & crisp UI control glyphs
├── .github/                 # FUNDING.yml & structured Issue Templates
├── build_exe.bat            # 1-click PyInstaller + Inno Setup builder
├── CHANGELOG.md             # Version history & roadmap
├── SECURITY.md              # Vulnerability disclosure & security guarantees
└── CONTRIBUTING.md          # Contributor guidelines
```

</details>

---

<div align="center">

### ❤️ Support OmniGrab

If OmniGrab saves you time or replaces paid software, consider backing development so it stays **free, fast, and open-source forever**:

[![Patreon](https://img.shields.io/badge/Patreon-Support%20RiteshBera-FF424D?style=for-the-badge&logo=patreon&logoColor=white)](https://www.patreon.com/RiteshBera)
[![GitHub Sponsors](https://img.shields.io/badge/GitHub%20Sponsors-@Bas1cVisuals-DB61A2?style=for-the-badge&logo=githubsponsors&logoColor=white)](https://github.com/sponsors/Bas1cVisuals)
[![Star Repo](https://img.shields.io/badge/Star%20This%20Repo-Show%20Support-D4A04B?style=for-the-badge&logo=github&logoColor=white)](https://github.com/Bas1cVisuals/OmniGrab)

<br />

<sub>Intended for media you own, have permission to save, or that is freely/legally available offline. OmniGrab does not bypass DRM or paid access controls.</sub>
<br />
<sub><strong>BAS1C VISUALS</strong> · Ritesh Bera · <a href="LICENSE">MIT License</a> · <a href="SECURITY.md">Security</a> · <a href="CONTRIBUTING.md">Contributing</a></sub>

</div>
