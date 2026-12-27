# Security Policy

OmniGrab takes local security seriously. v2.0.0 introduced a dedicated security layer (`omnigrab/security.py` on Windows and `SecurityGuard.kt` on Android) to harden against untrusted links, responses, and files.

## Supported Versions

| Version | Supported |
| :--- | :---: |
| **v2.0.x (Windows & Android)** | Yes |
| v1.0.x | Upgrade to v2.0.0+ |

## Built-In Protections
- Strict `http://` / `https://` URL validation + mandatory `--` terminator before every URL passed to `yt-dlp`
- Blocked dangerous extra flags (`--exec`, `--exec-before-download`, `--config-location`, `--plugin-dirs`, `--netrc-cmd`, `--batch-file`, `-a`, `--load-info-json`, `--paths`, `-o`, `--cookies`, etc.)
- Executable auto-launch blocking (`.exe`, `.bat`, `.cmd`, `.ps1`, `.vbs`, `.js`, `.apk`, `.sh`, `.msi`, `.scr`, `.lnk`, etc.)
- Filename sanitization against path traversal (`..`) and Windows reserved device names (`CON`, `PRN`, `AUX`, `NUL`, `COM1`–`COM9`, `LPT1`–`LPT9`)
- Atomic `.part` writes for direct HTTP downloads
- SSRF redirect guards (scheme checks + cloud metadata blocking; loopback/private blocking for background thumbnails)
- Automatic redaction of sensitive URL query tokens, proxy credentials, and cookie paths in logs

## Reporting a Vulnerability
Please **do not** open a public issue with exploit details for an active vulnerability. Instead, open a private security advisory via GitHub's **Security → Advisories** tab on `Bas1cVisuals/OmniGrab` or contact `bas1cvisuals.studio@gmail.com` with steps to reproduce.
