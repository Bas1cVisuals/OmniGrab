/* OmniGrab Web Studio — Safe client-side logic, Web API client, GitHub sync & AdSense loader */
(function () {
  "use strict";

  const REPO = "Bas1cVisuals/OmniGrab";
  const MAX_URL_LEN = 4096;
  const MAX_BATCH = 500;
  const API_STORAGE_KEY = "omnigrab_custom_api_v1";
  const CONSENT_STORAGE_KEY = "omnigrab_cookie_consent_v1";

  const SENSITIVE_KEYS = new Set([
    "token", "access_token", "auth", "auth_token", "api_key", "apikey", "key",
    "sig", "signature", "x-amz-signature", "x-amz-security-token", "x-amz-credential",
    "password", "passwd", "pwd", "secret", "session", "sessionid", "sid",
    "cookie", "bearer", "jwt",
  ]);

  const DIRECT_EXTS = [
    ".mp4", ".mkv", ".webm", ".mov", ".avi", ".m4v",
    ".mp3", ".m4a", ".aac", ".flac", ".wav", ".ogg", ".opus",
    ".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".avif",
    ".zip", ".rar", ".7z", ".pdf",
  ];

  let selectedPreset = "best_mp4";
  let lastExtractedUrls = [];
  let activeDownloadBusy = false;

  // ------------------------------------------------------------------ helpers
  function $(id) {
    return document.getElementById(id);
  }

  function showToast(msg) {
    const t = $("toast");
    if (!t) return;
    t.textContent = msg;
    t.classList.add("show");
    clearTimeout(showToast._timer);
    showToast._timer = setTimeout(() => t.classList.remove("show"), 2800);
  }

  function validateUrl(raw) {
    if (typeof raw !== "string") return false;
    const u = raw.trim();
    if (!u || u.length > MAX_URL_LEN || u.startsWith("-") || /\s/.test(u)) return false;
    if (/[\x00-\x1f\x7f]/.test(u)) return false;
    try {
      const p = new URL(u);
      return (p.protocol === "http:" || p.protocol === "https:") && Boolean(p.hostname);
    } catch {
      return false;
    }
  }

  function normalizeApiBase(raw) {
    const val = (raw || "").trim();
    if (!validateUrl(val)) return "";
    try {
      const p = new URL(val);
      let path = p.pathname.replace(/\/+$/, "");
      path = path.replace(/\/api\/(download|analyze|proxy-download)$/i, "");
      path = path.replace(/\/download$/i, "");
      return p.origin + path;
    } catch {
      return "";
    }
  }

  function getActiveApiBase() {
    const custom = normalizeApiBase(localStorage.getItem(API_STORAGE_KEY) || "");
    if (custom) return { url: custom, source: "custom" };
    const cfg = window.OMNIGRAB_API || {};
    const def = normalizeApiBase(cfg.defaultBaseUrl || "");
    if (def) return { url: def, source: "default" };
    return { url: "", source: "none" };
  }

  function formatDuration(secs) {
    if (!Number.isFinite(secs) || secs <= 0) return "";
    const s = Math.floor(secs);
    const h = Math.floor(s / 3600);
    const m = Math.floor((s % 3600) / 60);
    const rem = s % 60;
    const pad = (n) => String(n).padStart(2, "0");
    return h > 0 ? `${h}:${pad(m)}:${pad(rem)}` : `${m}:${pad(rem)}`;
  }

  function formatBytes(bytes) {
    if (!Number.isFinite(bytes) || bytes <= 0) return "";
    const mb = bytes / (1024 * 1024);
    if (mb >= 1024) return `${(mb / 1024).toFixed(2)} GB`;
    if (mb >= 1) return `${mb.toFixed(1)} MB`;
    return `${Math.max(1, Math.round(bytes / 1024))} KB`;
  }

  function parseDispositionFilename(headerVal, fallback) {
    if (!headerVal) return fallback;
    const utf8 = headerVal.match(/filename\*\s*=\s*UTF-8''([^;]+)/i);
    if (utf8 && utf8[1]) {
      try {
        return decodeURIComponent(utf8[1].trim().replace(/^"|"$/g, ""));
      } catch {
        // fall through
      }
    }
    const basic = headerVal.match(/filename\s*=\s*"?([^";]+)"?/i);
    if (basic && basic[1]) return basic[1].trim();
    return fallback;
  }

  function redactUrl(raw) {
    try {
      const p = new URL(raw);
      if (p.username || p.password) {
        p.username = "***";
        p.password = "";
      }
      for (const k of Array.from(p.searchParams.keys())) {
        if (SENSITIVE_KEYS.has(k.toLowerCase())) {
          p.searchParams.set(k, "***");
        }
      }
      p.hash = "";
      return p.toString();
    } catch {
      return "<url>";
    }
  }

  function extractUrls(text) {
    const sample = (text || "").slice(0, 200000);
    const re = /https?:\/\/[^\s<>"'`]+/gi;
    const seen = new Set();
    const out = [];
    let m;
    while ((m = re.exec(sample)) !== null) {
      const cleaned = m[0].replace(/[.,;:!)\]}>"']+$/, "");
      if (cleaned && !seen.has(cleaned) && validateUrl(cleaned)) {
        seen.add(cleaned);
        out.push(cleaned);
        if (out.length >= MAX_BATCH) break;
      }
    }
    return out;
  }

  function validateTimestamp(ts) {
    const s = (ts || "").trim();
    if (!s) return "";
    return /^\d{1,3}(?::[0-5]\d){0,2}(?:\.\d{1,3})?$/.test(s) ? s : null;
  }

  function shellQuote(str) {
    return '"' + String(str).replace(/"/g, '\\"') + '"';
  }

  function isAndroidBrowser() {
    return /android/i.test(navigator.userAgent || "");
  }

  function detectPlatform(url) {
    try {
      const p = new URL(url);
      const host = p.hostname.toLowerCase().replace(/^www\./, "");
      const path = p.pathname.toLowerCase();

      if (host === "youtu.be" || host.endsWith("youtube.com")) {
        let vid = "";
        if (host === "youtu.be") {
          vid = p.pathname.split("/").filter(Boolean)[0] || "";
        } else if (p.searchParams.has("v")) {
          vid = p.searchParams.get("v") || "";
        } else {
          const sm = p.pathname.match(/\/(?:shorts|embed|live)\/([A-Za-z0-9_-]{6,15})/);
          if (sm) vid = sm[1];
        }
        const safeVid = /^[A-Za-z0-9_-]{6,15}$/.test(vid) ? vid : "";
        return {
          name: "YouTube",
          kind: "video",
          direct: false,
          thumbnail: safeVid ? `https://i.ytimg.com/vi/${safeVid}/hqdefault.jpg` : "",
          note: p.searchParams.has("list") ? "Playlist detected" : "4K/8K, audio & subtitles supported",
        };
      }
      if (host.endsWith("facebook.com") || host === "fb.watch") {
        return { name: "Facebook", kind: "social", direct: false, thumbnail: "", note: "Public videos, Reels & Watch supported" };
      }
      if (host.endsWith("instagram.com")) {
        return { name: "Instagram", kind: "social", direct: false, thumbnail: "", note: "Reels, posts & stories (cookies optional in app)" };
      }
      if (host.endsWith("tiktok.com")) {
        return { name: "TikTok", kind: "social", direct: false, thumbnail: "", note: "High-quality video & audio supported" };
      }
      if (host === "x.com" || host.endsWith("twitter.com")) {
        return { name: "X / Twitter", kind: "social", direct: false, thumbnail: "", note: "Videos, GIFs & threads supported" };
      }
      if (host.endsWith("reddit.com") || host === "v.redd.it") {
        return { name: "Reddit", kind: "social", direct: false, thumbnail: "", note: "Auto-merges Reddit video + audio" };
      }
      if (host.endsWith("vimeo.com")) {
        return { name: "Vimeo", kind: "video", direct: false, thumbnail: "", note: "Up to 4K supported" };
      }
      if (host.endsWith("twitch.tv")) {
        return { name: "Twitch", kind: "video", direct: false, thumbnail: "", note: "VODs & clips supported" };
      }
      if (host.endsWith("soundcloud.com")) {
        return { name: "SoundCloud", kind: "audio", direct: false, thumbnail: "", note: "Audio tracks & playlists" };
      }
      if (host.endsWith("dailymotion.com") || host === "dai.ly") {
        return { name: "Dailymotion", kind: "video", direct: false, thumbnail: "", note: "HD video supported" };
      }
      if (DIRECT_EXTS.some((ext) => path.endsWith(ext))) {
        const ext = path.slice(path.lastIndexOf(".") + 1).toUpperCase();
        const isImg = /\.(jpg|jpeg|png|webp|gif|bmp|avif)$/i.test(path);
        const isVid = /\.(mp4|webm|mov|m4v)$/i.test(path);
        const isAud = /\.(mp3|m4a|wav|ogg|opus|flac)$/i.test(path);
        return {
          name: `Direct ${ext}`,
          kind: isImg ? "image" : isVid ? "direct-video" : isAud ? "direct-audio" : "file",
          direct: true,
          thumbnail: isImg ? url : "",
          note: "Direct media URL detected",
        };
      }
      return { name: host, kind: "generic", direct: false, thumbnail: "", note: "Supported via yt-dlp generic extractor or direct HTTP fallback" };
    } catch {
      return { name: "Web Link", kind: "generic", direct: false, thumbnail: "", note: "" };
    }
  }

  function buildYtdlpCommand(url) {
    const parts = ["yt-dlp", "-N", "8"];
    if (!isAndroidBrowser()) parts.push("--windows-filenames");
    if (selectedPreset === "mp3_320") {
      parts.push("-f", "bestaudio/best", "-x", "--audio-format", "mp3", "--audio-quality", "320K");
    } else if (selectedPreset === "m4a") {
      parts.push("-f", "bestaudio/best", "-x", "--audio-format", "m4a");
    } else if (selectedPreset === "flac") {
      parts.push("-f", "bestaudio/best", "-x", "--audio-format", "flac");
    } else if (selectedPreset === "wav") {
      parts.push("-f", "bestaudio/best", "-x", "--audio-format", "wav");
    } else if (/^\d+p$/.test(selectedPreset)) {
      const h = parseInt(selectedPreset, 10);
      parts.push("-f", shellQuote(`bv*[height<=${h}][ext=mp4]+ba[ext=m4a]/bv*[height<=${h}]+ba/b[height<=${h}]/best`), "--merge-output-format", "mp4");
    } else {
      parts.push("-f", shellQuote("bv*[ext=mp4]+ba[ext=m4a]/bv*+ba/b[ext=mp4]/best"), "--merge-output-format", "mp4");
    }

    parts.push($("webPlaylist").checked ? "--yes-playlist" : "--no-playlist");
    if ($("webSubs").checked) parts.push("--write-subs", "--write-auto-subs", "--embed-subs", "--sub-langs", "en.*");
    if ($("webThumb").checked && selectedPreset !== "wav") parts.push("--embed-thumbnail");
    if ($("webMeta").checked) parts.push("--embed-metadata");
    if ($("webSponsor").checked) parts.push("--sponsorblock-remove", "default");

    const ts = validateTimestamp($("webTrimStart").value);
    const te = validateTimestamp($("webTrimEnd").value);
    if (ts === null || te === null) {
      return { error: "Invalid clip trim timestamp. Use SS, MM:SS, or HH:MM:SS." };
    }
    if (ts || te) {
      parts.push("--download-sections", shellQuote(`*${ts || "0:00"}-${te || "inf"}`));
    }
    parts.push("--no-color", "--", shellQuote(url));
    return { command: parts.join(" ") };
  }

  function el(tag, attrs, children) {
    const node = document.createElement(tag);
    if (attrs) {
      for (const [k, v] of Object.entries(attrs)) {
        if (k === "class") node.className = v;
        else if (k === "text") node.textContent = v;
        else if (k.startsWith("on") && typeof v === "function") node.addEventListener(k.slice(2), v);
        else node.setAttribute(k, v);
      }
    }
    if (children) {
      for (const c of children) {
        if (c) node.appendChild(typeof c === "string" ? document.createTextNode(c) : c);
      }
    }
    return node;
  }

  async function copyText(text, label) {
    try {
      await navigator.clipboard.writeText(text);
      showToast(label || "Copied to clipboard");
    } catch {
      showToast("Copy blocked — please select and copy manually");
    }
  }

  function activateTab(name) {
    document.querySelectorAll(".tab-btn").forEach((b) => {
      const active = b.getAttribute("data-tab") === name;
      b.classList.toggle("active", active);
      b.setAttribute("aria-selected", String(active));
    });
    document.querySelectorAll(".tab-panel").forEach((p) => {
      p.classList.toggle("active", p.id === `tab-${name}`);
    });
  }

  // ------------------------------------------------------------------ Tabs
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => activateTab(btn.getAttribute("data-tab")));
  });

  // ------------------------------------------------------------------ Preset Chips
  document.querySelectorAll("#webPresetRow .chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      selectedPreset = chip.getAttribute("data-preset") || "best_mp4";
      document.querySelectorAll("#webPresetRow .chip").forEach((c) => c.classList.toggle("active", c === chip));
      if (!$("webResultBox").hidden && validateUrl($("webUrlInput").value.trim())) renderAnalysis();
    });
  });

  ["webPlaylist", "webSubs", "webThumb", "webMeta", "webSponsor", "webTrimStart", "webTrimEnd"].forEach((id) => {
    $(id).addEventListener("change", () => {
      if (!$("webResultBox").hidden && validateUrl($("webUrlInput").value.trim())) renderAnalysis();
    });
  });

  // ------------------------------------------------------------------ Backend API Downloads
  async function fetchBackendAnalysis(apiBase, url) {
    const resp = await fetch(`${apiBase}/api/analyze`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url }),
    });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) {
      throw new Error(data.detail || `Server returned HTTP ${resp.status}`);
    }
    return data;
  }

  async function triggerBackendDownload(apiBase, url, formatId, statusEl, btnEl) {
    if (activeDownloadBusy) {
      showToast("A browser download is already running — please wait.");
      return;
    }
    const ts = validateTimestamp($("webTrimStart").value);
    const te = validateTimestamp($("webTrimEnd").value);
    if (ts === null || te === null) {
      showToast("Invalid clip trim timestamp. Use SS, MM:SS, or HH:MM:SS.");
      return;
    }

    activeDownloadBusy = true;
    const origText = btnEl ? btnEl.textContent : "";
    if (btnEl) {
      btnEl.disabled = true;
      btnEl.textContent = "Preparing download…";
    }
    if (statusEl) {
      statusEl.textContent = "Extracting & merging on OmniGrab Web API… this can take a moment for HD/4K.";
      statusEl.hidden = false;
    }

    try {
      const resp = await fetch(`${apiBase}/api/download`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          url,
          preset: selectedPreset,
          format_id: formatId || null,
          trim_start: ts,
          trim_end: te,
          embed_subs: $("webSubs").checked,
          embed_metadata: $("webMeta").checked,
          sponsorblock: $("webSponsor").checked,
        }),
      });
      if (!resp.ok) {
        let msg = `HTTP ${resp.status}`;
        try {
          const err = await resp.json();
          if (err && err.detail) msg = err.detail;
        } catch {
          // ignore
        }
        throw new Error(msg);
      }

      const blob = await resp.blob();
      const disp = resp.headers.get("Content-Disposition") || "";
      const fallbackExt = ["mp3_320", "m4a", "flac", "wav"].includes(selectedPreset)
        ? selectedPreset.replace("_320", "")
        : "mp4";
      const fileName = parseDispositionFilename(disp, `omnigrab-download.${fallbackExt}`);

      const objUrl = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = objUrl;
      a.download = fileName;
      a.style.display = "none";
      document.body.appendChild(a);
      a.click();
      setTimeout(() => {
        URL.revokeObjectURL(objUrl);
        a.remove();
      }, 3000);

      if (statusEl) {
        statusEl.textContent = `Saved: ${fileName} (${formatBytes(blob.size) || "done"})`;
      }
      showToast(`Download saved: ${fileName}`);
    } catch (err) {
      const msg = err && err.message ? err.message : "Download failed";
      if (statusEl) statusEl.textContent = `Error: ${msg}`;
      showToast(`Download failed: ${msg}`);
    } finally {
      activeDownloadBusy = false;
      if (btnEl) {
        btnEl.disabled = false;
        btnEl.textContent = origText;
      }
    }
  }

  // ------------------------------------------------------------------ Link Studio
  async function renderAnalysis() {
    const raw = $("webUrlInput").value.trim();
    const urls = extractUrls(raw);
    const box = $("webResultBox");
    box.innerHTML = "";

    if (!urls.length) {
      box.hidden = false;
      box.appendChild(el("div", { class: "notice-bar notice-warn", text: "Please enter a valid http:// or https:// URL." }));
      return;
    }

    const url = urls[0];
    $("webUrlInput").value = url;
    const info = detectPlatform(url);
    const cmdRes = buildYtdlpCommand(url);
    const apiInfo = getActiveApiBase();

    box.hidden = false;
    const grid = el("div", { class: "result-grid" });

    // Thumbnail / preview slot
    const thumbWrap = el("div", { class: "result-thumb" });
    if (info.thumbnail) {
      const img = el("img", { src: info.thumbnail, alt: `${info.name} preview`, referrerpolicy: "no-referrer" });
      img.addEventListener("error", () => {
        thumbWrap.innerHTML = "";
        thumbWrap.textContent = info.name.toUpperCase();
      });
      thumbWrap.appendChild(img);
    } else if (info.kind === "direct-video") {
      const vid = el("video", { src: url, controls: "", preload: "metadata", style: "width:100%;height:100%;" });
      thumbWrap.appendChild(vid);
    } else {
      thumbWrap.textContent = info.name.toUpperCase();
    }
    grid.appendChild(thumbWrap);

    // Details column
    const details = el("div");
    const badges = el("div", { class: "badge-row" }, [
      el("span", { class: "pill pill-accent", text: info.name }),
      el("span", { class: "pill", text: selectedPreset.toUpperCase() }),
      info.direct ? el("span", { class: "pill pill-ok", text: "Direct File" }) : null,
      apiInfo.url ? el("span", { class: "pill pill-ok", text: "Web API Ready" }) : null,
    ]);
    details.appendChild(badges);

    const titleEl = el("div", {
      style: "font-size:14px;color:#e6eaf2;word-break:break-word;margin-bottom:4px;font-weight:600;",
      text: redactUrl(url),
    });
    details.appendChild(titleEl);

    const metaEl = el("div", {
      style: "font-size:12px;color:#838da0;margin-bottom:12px;",
      text: info.note || "",
    });
    details.appendChild(metaEl);

    const statusLine = el("div", {
      style: "font-size:12px;color:#9ba7ee;margin:10px 0 6px;",
      hidden: "",
    });
    const actions = el("div", { style: "display:flex;flex-wrap:wrap;gap:8px;align-items:center;" });
    const formatRow = el("div", { style: "display:flex;flex-wrap:wrap;gap:6px;margin-top:10px;", hidden: "" });

    if (apiInfo.url && !info.direct) {
      const dlBtn = el("button", {
        type: "button",
        class: "btn btn-primary btn-sm",
        text: `Download (${selectedPreset.toUpperCase()})`,
        onclick: () => triggerBackendDownload(apiInfo.url, url, null, statusLine, dlBtn),
      });
      actions.appendChild(dlBtn);
    } else if (info.direct) {
      const directHref = apiInfo.url
        ? `${apiInfo.url}/api/proxy-download?url=${encodeURIComponent(url)}`
        : url;
      const dl = el("a", {
        href: directHref,
        target: apiInfo.url ? "_self" : "_blank",
        rel: "noopener noreferrer",
        download: "",
        class: "btn btn-primary btn-sm",
        text: apiInfo.url ? "Save Direct File" : "Open Direct File",
      });
      actions.appendChild(dl);
    } else {
      const connectBtn = el("button", {
        type: "button",
        class: "btn btn-primary btn-sm",
        text: "Connect Web API for Browser Download",
        onclick: () => activateTab("api"),
      });
      actions.appendChild(connectBtn);
    }

    actions.appendChild(
      el("a", {
        href: isAndroidBrowser()
          ? ($("heroAndroidBtn") ? $("heroAndroidBtn").href : "#download")
          : ($("heroSetupBtn") ? $("heroSetupBtn").href : "#download"),
        class: "btn btn-sm",
        text: isAndroidBrowser() ? "Get Android App (No API Needed)" : "Get Windows App (No API Needed)",
      })
    );

    details.appendChild(actions);
    details.appendChild(formatRow);
    details.appendChild(statusLine);

    if (!apiInfo.url && !info.direct) {
      details.appendChild(
        el("div", {
          class: "notice-bar notice-warn",
          style: "margin-top:10px;",
          text: "Browser-only extraction is blocked by CORS on static GitHub Pages. Connect an OmniGrab Web API URL (1-click Render/Docker deploy in /server) or use the free Android APK / Windows EXE for instant downloads.",
        })
      );
    }

    if (cmdRes.error) {
      details.appendChild(el("div", { class: "notice-bar notice-warn", text: cmdRes.error }));
    } else {
      const cmdLabel = isAndroidBrowser() ? "Copy (Termux)" : "Copy yt-dlp";
      const codeNode = el("code", { text: cmdRes.command });
      const copyBtn = el("button", {
        type: "button",
        class: "btn btn-sm",
        text: cmdLabel,
        onclick: () => copyText(cmdRes.command, "Copied hardened yt-dlp command"),
      });
      details.appendChild(el("div", { class: "cmd-box" }, [codeNode, copyBtn]));
    }

    grid.appendChild(details);
    box.appendChild(grid);

    // Live metadata hydration when a Web API backend is connected
    if (apiInfo.url && !info.direct) {
      statusLine.hidden = false;
      statusLine.textContent = "Fetching live title & available qualities from Web API…";
      try {
        const data = await fetchBackendAnalysis(apiInfo.url, url);
        if (data.title) titleEl.textContent = data.title;
        const parts = [data.extractor, data.uploader, formatDuration(data.duration)].filter(Boolean);
        if (parts.length) metaEl.textContent = parts.join(" · ");
        if (data.thumbnail && validateUrl(data.thumbnail)) {
          thumbWrap.innerHTML = "";
          const img = el("img", { src: data.thumbnail, alt: data.title || info.name, referrerpolicy: "no-referrer" });
          img.addEventListener("error", () => {
            thumbWrap.innerHTML = "";
            thumbWrap.textContent = info.name.toUpperCase();
          });
          thumbWrap.appendChild(img);
        }
        if (Array.isArray(data.formats) && data.formats.length) {
          formatRow.hidden = false;
          formatRow.appendChild(el("span", { style: "font-size:11.5px;color:#838da0;align-self:center;margin-right:2px;", text: "Quick save:" }));
          data.formats.forEach((fmt) => {
            const label = fmt.filesize_approx
              ? `${fmt.label} · ${formatBytes(fmt.filesize_approx)}`
              : fmt.label;
            const fb = el("button", {
              type: "button",
              class: "chip",
              text: label,
              onclick: () => triggerBackendDownload(apiInfo.url, url, fmt.format_id, statusLine, fb),
            });
            formatRow.appendChild(fb);
          });
        }
        statusLine.textContent = data.is_live
          ? "Live stream detected — use the desktop/Android app for live recordings."
          : "Ready — click Download or pick a specific resolution above.";
      } catch (err) {
        statusLine.textContent = `Could not reach Web API (${err.message}). Check the endpoint in Self-Hosted API & Setup.`;
      }
    }
  }

  $("webAnalyzeBtn").addEventListener("click", renderAnalysis);
  $("webUrlInput").addEventListener("keydown", (e) => {
    if (e.key === "Enter") renderAnalysis();
  });
  $("webPasteBtn").addEventListener("click", async () => {
    try {
      const text = await navigator.clipboard.readText();
      if (text) {
        $("webUrlInput").value = text.slice(0, MAX_URL_LEN);
        renderAnalysis();
      }
    } catch {
      showToast("Clipboard permission denied — paste manually");
    }
  });

  // ------------------------------------------------------------------ Batch Extractor
  $("batchExtractBtn").addEventListener("click", () => {
    const urls = extractUrls($("batchRawInput").value);
    lastExtractedUrls = urls;
    $("batchOutput").value = urls.join("\n");
    $("batchCountLabel").textContent = `${urls.length} valid URL${urls.length === 1 ? "" : "s"}`;
    $("batchCopyBtn").disabled = urls.length === 0;
    $("batchDownloadTxtBtn").disabled = urls.length === 0;
    showToast(urls.length ? `Extracted ${urls.length} valid links` : "No valid http/https links found");
  });

  $("batchCopyBtn").addEventListener("click", () => {
    if (lastExtractedUrls.length) copyText(lastExtractedUrls.join("\n"), `Copied ${lastExtractedUrls.length} URLs`);
  });

  $("batchDownloadTxtBtn").addEventListener("click", () => {
    if (!lastExtractedUrls.length) return;
    const blob = new Blob([lastExtractedUrls.join("\n") + "\n"], { type: "text/plain;charset=utf-8" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "omnigrab-batch-links.txt";
    document.body.appendChild(a);
    a.click();
    setTimeout(() => {
      URL.revokeObjectURL(a.href);
      a.remove();
    }, 500);
    showToast("Exported omnigrab-batch-links.txt");
  });

  // ------------------------------------------------------------------ Custom API Endpoint
  function refreshApiStatus() {
    const info = getActiveApiBase();
    $("apiEndpointInput").value = localStorage.getItem(API_STORAGE_KEY) || "";
    const status = $("apiStatusLabel");
    if (info.source === "custom") {
      status.textContent = `Active custom endpoint: ${redactUrl(info.url)}`;
      status.style.color = "#63cf9d";
    } else if (info.source === "default") {
      status.textContent = `Using built-in OmniGrab Web API: ${redactUrl(info.url)}`;
      status.style.color = "#63cf9d";
    } else {
      status.textContent = "No Web API endpoint configured — browser mode is running in offline/static mode.";
      status.style.color = "#838da0";
    }
  }

  async function testApiHealth() {
    const rawInput = $("apiEndpointInput").value.trim();
    const base = normalizeApiBase(rawInput) || getActiveApiBase().url;
    const status = $("apiStatusLabel");
    if (!base) {
      status.textContent = "Enter your deployed API URL first (e.g. https://omnigrab-web-api.onrender.com).";
      status.style.color = "#d4a04b";
      return;
    }
    status.textContent = `Checking ${redactUrl(base)}/health…`;
    status.style.color = "#9ba7ee";
    try {
      const resp = await fetch(`${base}/health`, { method: "GET" });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const h = await resp.json();
      const ff = h.ffmpeg_available ? "FFmpeg ✓" : "FFmpeg missing";
      status.textContent = `Connected ✓ · v${h.version || "?"} · yt-dlp ${h.ytdlp_version || "?"} · ${ff} · Max ${h.max_filesize_mb || "?"} MB`;
      status.style.color = "#63cf9d";
      showToast("Web API connected!");
    } catch (err) {
      status.textContent = `Connection failed: ${err.message}. Verify HTTPS, CORS allowed origins & that the server is running.`;
      status.style.color = "#da6b6b";
      showToast("Could not connect to API");
    }
  }

  $("saveApiBtn").addEventListener("click", () => {
    const base = normalizeApiBase($("apiEndpointInput").value);
    if (!base) {
      showToast("Enter a valid https:// or http:// API base URL");
      return;
    }
    localStorage.setItem(API_STORAGE_KEY, base);
    refreshApiStatus();
    testApiHealth();
  });

  if ($("testApiBtn")) {
    $("testApiBtn").addEventListener("click", testApiHealth);
  }

  $("clearApiBtn").addEventListener("click", () => {
    localStorage.removeItem(API_STORAGE_KEY);
    refreshApiStatus();
    showToast("Custom API endpoint cleared");
  });
  refreshApiStatus();

  // Generic copy buttons
  document.querySelectorAll("[data-copy-target]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = $(btn.getAttribute("data-copy-target"));
      if (target) copyText(target.textContent.trim(), "Command copied");
    });
  });

  // ------------------------------------------------------------------ Lightbox
  const lightbox = $("lightbox");
  const lightboxImg = $("lightboxImg");
  document.querySelectorAll("[data-lightbox]").forEach((node) => {
    node.addEventListener("click", () => {
      lightboxImg.src = node.getAttribute("data-lightbox");
      lightbox.classList.add("open");
    });
  });
  $("lightboxClose").addEventListener("click", () => lightbox.classList.remove("open"));
  lightbox.addEventListener("click", (e) => {
    if (e.target === lightbox) lightbox.classList.remove("open");
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") lightbox.classList.remove("open");
  });

  // ------------------------------------------------------------------ Live GitHub Release Sync
  async function syncLatestRelease() {
    try {
      const resp = await fetch(`https://api.github.com/repos/${REPO}/releases/latest`, {
        headers: { Accept: "application/vnd.github+json" },
      });
      if (!resp.ok) return;
      const rel = await resp.json();
      const tag = rel.tag_name || "";
      if (!tag) return;

      $("navVersion").textContent = tag;
      $("dlVersionText").textContent = tag;

      const assets = Array.isArray(rel.assets) ? rel.assets : [];
      const setup = assets.find((a) => /setup.*\.exe$/i.test(a.name));
      const portable = assets.find((a) => /portable.*\.exe$/i.test(a.name)) || assets.find((a) => /\.exe$/i.test(a.name) && a !== setup);
      const android = assets.find((a) => /\.apk$/i.test(a.name));

      if (setup && validateUrl(setup.browser_download_url)) {
        const mb = (setup.size / (1024 * 1024)).toFixed(1);
        $("heroSetupBtn").href = setup.browser_download_url;
        $("heroSetupLabel").textContent = `Download Windows Installer (${mb} MB)`;
        $("ctaSetupBtn").href = setup.browser_download_url;
        $("ctaSetupLabel").textContent = `${setup.name} (${mb} MB)`;
      }
      if (portable && validateUrl(portable.browser_download_url)) {
        const mb = (portable.size / (1024 * 1024)).toFixed(1);
        $("heroPortableBtn").href = portable.browser_download_url;
        $("ctaPortableBtn").href = portable.browser_download_url;
        $("ctaPortableLabel").textContent = `${portable.name} (${mb} MB)`;
      }
      if (android && validateUrl(android.browser_download_url)) {
        const mb = (android.size / (1024 * 1024)).toFixed(1);
        $("heroAndroidBtn").href = android.browser_download_url;
        $("heroAndroidLabel").textContent = `Android APK (${mb} MB)`;
        $("ctaAndroidBtn").href = android.browser_download_url;
        $("ctaAndroidLabel").textContent = `${android.name} (${mb} MB)`;
      }
      if (rel.html_url && validateUrl(rel.html_url)) {
        $("checksumsLink").href = rel.html_url;
      }
    } catch {
      // Keep built-in v2.0.0 fallback links cleanly
    }
  }
  syncLatestRelease();

  // ------------------------------------------------------------------ AdSense / Cookie Consent
  function loadAds() {
    const cfg = window.OMNIGRAB_ADS || { enabled: false };
    const slots = document.querySelectorAll(".ad-slot[data-ad-slot]");

    if (!cfg.enabled || !cfg.publisherId || cfg.publisherId.includes("0000000000000000")) {
      const supportCfg = cfg.support || {};
      const sponsorUrl = supportCfg.patreon || supportCfg.githubSponsors || "https://www.patreon.com/RiteshBera";
      if (!validateUrl(sponsorUrl)) {
        slots.forEach((s) => (s.style.display = "none"));
        return;
      }
      slots.forEach((slotEl) => {
        const key = slotEl.getAttribute("data-ad-slot");
        const meta = (cfg.slots && cfg.slots[key]) || {};
        slotEl.innerHTML = "";
        slotEl.classList.add("ad-slot-sponsor");
        slotEl.appendChild(el("div", { class: "ad-slot-label", text: meta.label || "Support OmniGrab" }));
        slotEl.appendChild(
          el("div", { class: "ad-placeholder-box sponsor-inline-row" }, [
            el("span", { text: meta.houseTitle || "Keep OmniGrab free, fast & open source." }),
            el("a", {
              href: sponsorUrl,
              target: "_blank",
              rel: "noopener noreferrer sponsored",
              class: "btn btn-sm btn-sponsor",
              text: `♥  ${meta.houseCta || "Support on Patreon"}`,
            }),
          ])
        );
      });
      return;
    }

    if (!document.getElementById("adsense-sdk")) {
      const s = document.createElement("script");
      s.id = "adsense-sdk";
      s.async = true;
      s.crossOrigin = "anonymous";
      s.src = `https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=${encodeURIComponent(cfg.publisherId)}`;
      document.head.appendChild(s);
    }

    slots.forEach((slotEl) => {
      const key = slotEl.getAttribute("data-ad-slot");
      const meta = cfg.slots && cfg.slots[key];
      if (!meta || !meta.id) return;
      slotEl.innerHTML = "";
      slotEl.appendChild(el("div", { class: "ad-slot-label", text: "Advertisement" }));
      const ins = document.createElement("ins");
      ins.className = "adsbygoogle";
      ins.style.display = "block";
      ins.style.width = "100%";
      ins.setAttribute("data-ad-client", cfg.publisherId);
      ins.setAttribute("data-ad-slot", meta.id);
      ins.setAttribute("data-ad-format", meta.format || "auto");
      ins.setAttribute("data-full-width-responsive", "true");
      slotEl.appendChild(ins);
      try {
        (window.adsbygoogle = window.adsbygoogle || []).push({});
      } catch {
        // Ignore if blocked by ad blocker
      }
    });
  }

  const consent = localStorage.getItem(CONSENT_STORAGE_KEY);
  const cookieBar = $("cookieBar");
  if (!consent) {
    cookieBar.classList.add("show");
  }
  $("cookieAccept").addEventListener("click", () => {
    localStorage.setItem(CONSENT_STORAGE_KEY, "accepted");
    cookieBar.classList.remove("show");
    loadAds();
  });
  $("cookieDecline").addEventListener("click", () => {
    localStorage.setItem(CONSENT_STORAGE_KEY, "essential");
    cookieBar.classList.remove("show");
    loadAds();
  });
  loadAds();
})();
