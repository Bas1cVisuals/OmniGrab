"""Centralized security validation, sanitization, and redaction helpers for OmniGrab."""

from __future__ import annotations

import ipaddress
import re
import shlex
import socket
from pathlib import Path
from typing import List, Set, Tuple
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

MAX_URL_LENGTH = 4096
MAX_CLIPBOARD_SCAN = 4096
MAX_BATCH_URLS = 500

WINDOWS_RESERVED_NAMES: Set[str] = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}

DANGEROUS_EXTENSIONS: Set[str] = {
    ".exe", ".bat", ".cmd", ".com", ".msi", ".msp", ".ps1", ".psm1", ".psd1",
    ".vbs", ".vbe", ".js", ".jse", ".wsf", ".wsh", ".scr", ".pif", ".hta",
    ".jar", ".reg", ".lnk", ".dll", ".sys", ".scf", ".cpl", ".msc", ".appx",
    ".msix", ".inf", ".gadget",
}

SENSITIVE_QUERY_KEYS: Set[str] = {
    "token", "access_token", "auth", "auth_token", "api_key", "apikey", "key",
    "sig", "signature", "x-amz-signature", "x-amz-security-token", "x-amz-credential",
    "password", "passwd", "pwd", "secret", "session", "sessionid", "sid",
    "cookie", "bearer", "jwt", "expires",
}

# yt-dlp flags that execute arbitrary commands, load untrusted configs/plugins,
# or read/write outside the intended output folder.
BLOCKED_YTDLP_FLAGS: Set[str] = {
    "--exec",
    "--exec-before-download",
    "--config-location",
    "--config-locations",
    "--plugin-dirs",
    "--netrc-cmd",
    "--batch-file",
    "-a",
    "--load-info-json",
    "--print-to-file",
    "--paths",
    "-P",
    "--output",
    "-o",
    "--cookies",
    "--cookies-from-browser",
    "--download-archive",
    "--write-pages",
    "--dump-pages",
}

_TIMESTAMP_RE = re.compile(r"^\d{1,3}(?::[0-5]\d){0,2}(?:\.\d{1,3})?$")
_CONTROL_RE = re.compile(r"[\x00-\x1f\x7f]")
_ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


def strip_ansi(text: str) -> str:
    return _ANSI_RE.sub("", text or "")


def validate_url(url: str) -> bool:
    """Strictly verify a URL is safe HTTP(S) without control chars or option-prefix injection."""
    if not isinstance(url, str):
        return False
    u = url.strip()
    if not u or len(u) > MAX_URL_LENGTH:
        return False
    if u.startswith("-") or _CONTROL_RE.search(u) or any(ch.isspace() for ch in u):
        return False
    try:
        parsed = urlparse(u)
    except ValueError:
        return False
    if parsed.scheme.lower() not in ("http", "https"):
        return False
    if not parsed.hostname:
        return False
    return True


def is_private_or_metadata_host(url: str) -> bool:
    """Return True if URL targets loopback, link-local, metadata, or private IP ranges."""
    try:
        host = (urlparse(url).hostname or "").strip().lower()
    except ValueError:
        return True
    if not host or host in ("localhost", "localhost.localdomain") or host.endswith(".local"):
        return True
    # Direct IP literal check
    try:
        ip = ipaddress.ip_address(host)
        return (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_multicast
            or ip.is_reserved
            or ip.is_unspecified
        )
    except ValueError:
        pass
    # Resolve DNS safely for background fetches (thumbnail SSRF guard)
    try:
        infos = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)
        for info in infos:
            addr = info[4][0]
            ip = ipaddress.ip_address(addr)
            if (
                ip.is_private
                or ip.is_loopback
                or ip.is_link_local
                or ip.is_multicast
                or ip.is_reserved
                or ip.is_unspecified
            ):
                return True
    except OSError:
        return True
    return False


def is_safe_redirect_target(url: str, block_private: bool = False) -> bool:
    if not validate_url(url):
        return False
    try:
        host = (urlparse(url).hostname or "").lower()
        # Always block cloud instance metadata IP even for user downloads
        if host == "169.254.169.254" or host == "metadata.google.internal":
            return False
    except ValueError:
        return False
    if block_private and is_private_or_metadata_host(url):
        return False
    return True


def sanitize_filename(name: str, fallback: str = "download") -> str:
    """Sanitize a filename against traversal, invalid chars, and Windows device names."""
    raw = (name or "").replace("\\", "/").split("/")[-1]
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f\x7f]', "_", raw)
    cleaned = cleaned.replace("..", "_").strip(" .")
    if not cleaned:
        cleaned = fallback

    stem = Path(cleaned).stem
    suffix = Path(cleaned).suffix[:16]
    if stem.upper() in WINDOWS_RESERVED_NAMES:
        stem = f"_{stem}"

    max_stem = max(1, 175 - len(suffix))
    stem = stem[:max_stem].rstrip(" .") or fallback
    return f"{stem}{suffix}"


def ensure_within_directory(base_dir: Path, target_path: Path) -> bool:
    """Return True strictly if resolved target_path resides inside resolved base_dir."""
    try:
        base = base_dir.resolve()
        target = target_path.resolve()
        return target.is_relative_to(base)
    except Exception:
        return False


def is_dangerous_executable(path: str | Path) -> bool:
    """Return True if path has an executable/script extension unsafe to auto-launch."""
    try:
        return Path(path).suffix.lower() in DANGEROUS_EXTENSIONS
    except Exception:
        return True


def validate_filename_template(template: str) -> str:
    """Reject traversal, absolute paths, and UNC prefixes inside yt-dlp output template."""
    default = "%(title).180B [%(id)s].%(ext)s"
    t = (template or "").strip()
    if not t or _CONTROL_RE.search(t):
        return default
    if t.startswith(("/", "\\")) or ".." in t or re.match(r"^[A-Za-z]:", t):
        return default
    if ":" in t.replace("%(", ""):  # guard stray colons/alternate data streams
        cleaned = t.replace(":", "_")
        return cleaned
    return t


def validate_timestamp(ts: str) -> Tuple[bool, str]:
    """Validate optional clip trim timestamp (SS, MM:SS, HH:MM:SS, with optional .ms)."""
    s = (ts or "").strip()
    if not s:
        return True, ""
    if _TIMESTAMP_RE.match(s):
        return True, s
    return False, f"Invalid timestamp '{s}'. Use SS, MM:SS, or HH:MM:SS."


def validate_rate_limit(rate: str) -> str:
    s = (rate or "").strip()
    if not s:
        return ""
    if re.match(r"^\d+(?:\.\d+)?[KMG]?$", s, re.IGNORECASE):
        return s.upper()
    return ""


def validate_proxy_url(proxy: str) -> str:
    s = (proxy or "").strip()
    if not s or _CONTROL_RE.search(s) or s.startswith("-"):
        return ""
    try:
        parsed = urlparse(s)
        if parsed.scheme.lower() in ("http", "https", "socks4", "socks4a", "socks5", "socks5h") and parsed.hostname:
            return s
    except ValueError:
        pass
    return ""


def filter_extra_args(raw_args: str) -> Tuple[List[str], List[str]]:
    """Parse user-supplied extra yt-dlp flags while blocking dangerous execution/config flags."""
    raw = (raw_args or "").strip()
    if not raw:
        return [], []
    try:
        tokens = shlex.split(raw, posix=False)
    except ValueError:
        tokens = raw.split()

    safe: List[str] = []
    blocked: List[str] = []
    skip_next = False
    for tok in tokens:
        if skip_next:
            skip_next = False
            continue
        cleaned = tok.strip('"').strip("'")
        if not cleaned or _CONTROL_RE.search(cleaned):
            continue
        flag_name = cleaned.split("=", 1)[0].lower()
        if flag_name in BLOCKED_YTDLP_FLAGS:
            blocked.append(flag_name)
            # Also drop value argument for well-known 2-token flags
            if "=" not in cleaned:
                skip_next = True
            continue
        if cleaned == "--":
            blocked.append("--")
            continue
        safe.append(cleaned)
    return safe, blocked


def redact_url(url: str) -> str:
    """Mask embedded credentials and sensitive query parameters before logging/displaying."""
    try:
        parsed = urlparse(url)
        netloc = parsed.netloc
        if "@" in netloc:
            _, host_part = netloc.rsplit("@", 1)
            netloc = f"***@{host_part}"
        if parsed.query:
            pairs = parse_qsl(parsed.query, keep_blank_values=True)
            masked = [
                (k, "***" if k.lower() in SENSITIVE_QUERY_KEYS else v)
                for k, v in pairs
            ]
            query = urlencode(masked)
        else:
            query = ""
        return urlunparse((parsed.scheme, netloc, parsed.path, parsed.params, query, ""))
    except Exception:
        return "<url>"


def redact_command(cmd: List[str]) -> str:
    """Format a subprocess command safely with redacted secrets and paths."""
    out: List[str] = []
    mask_next = False
    redact_proxy_next = False
    for part in cmd:
        if mask_next:
            out.append("<redacted>")
            mask_next = False
            continue
        if redact_proxy_next:
            out.append(redact_url(part))
            redact_proxy_next = False
            continue
        low = part.lower()
        if low in ("--cookies", "--password", "-p"):
            out.append(part)
            mask_next = True
        elif low == "--proxy":
            out.append(part)
            redact_proxy_next = True
        elif part.startswith(("http://", "https://")):
            out.append(redact_url(part))
        else:
            out.append(part)
    return " ".join(out)
