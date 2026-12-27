/* OmniGrab Web Studio — Safe client-side logic, GitHub release sync, and AdSense loader */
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
    showToast._timer = setTimeout(() => t.classList.remove("show"), 2600);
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

  function shellQuoteWin(str) {
    // Safe double-quote escaping for Windows cmd / PowerShell copyable commands
    return '"' + String(str).replace(/"/g, '\\"') + '"';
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
        return { name: "Instagram", kind: "social", direct: false, thumbnail: "", note: "Reels, posts & stories (cookies optional)" };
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
          note: "Direct download available right in browser",
        };
      }
      return { name: host, kind: "generic", direct: false, thumbnail: "", note: "Supported via yt-dlp generic extractor or direct HTTP fallback" };
    } catch {
      return { name: "Web Link", kind: "generic", direct: false, thumbnail: "", note: "" };
    }
  }

  function buildYtdlpCommand(url) {
    const parts = ["yt-dlp", "-N", "8", "--windows-filenames"];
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
      parts.push("-f", shellQuoteWin(`bv*[height<=${h}][ext=mp4]+ba[ext=m4a]/bv*[height<=${h}]+ba/b[height<=${h}]/best`), "--merge-output-format", "mp4");
    } else {
      parts.push("-f", shellQuoteWin("bv*[ext=mp4]+ba[ext=m4a]/bv*+ba/b[ext=mp4]/best"), "--merge-output-format", "mp4");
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
      parts.push("--download-sections", shellQuoteWin(`*${ts || "0:00"}-${te || "inf"}`));
    }
    parts.push("--no-color", "--", shellQuoteWin(url));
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

  // ------------------------------------------------------------------ Tabs
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = btn.getAttribute("data-tab");
      document.querySelectorAll(".tab-btn").forEach((b) => {
        const active = b === btn;
        b.classList.toggle("active", active);
        b.setAttribute("aria-selected", String(active));
      });
      document.querySelectorAll(".tab-panel").forEach((p) => {
        p.classList.toggle("active", p.id === `tab-${target}`);
      });
    });
  });

  // ------------------------------------------------------------------ Preset Chips
  document.querySelectorAll("#webPresetRow .chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      selectedPreset = chip.getAttribute("data-preset") || "best_mp4";
      document.querySelectorAll("#webPresetRow .chip").forEach((c) => c.classList.toggle("active", c === chip));
      if (validateUrl($("webUrlInput").value.trim())) renderAnalysis();
    });
  });

  ["webPlaylist", "webSubs", "webThumb", "webMeta", "webSponsor", "webTrimStart", "webTrimEnd"].forEach((id) => {
    $(id).addEventListener("change", () => {
      if (!$("webResultBox").hidden && validateUrl($("webUrlInput").value.trim())) renderAnalysis();
    });
  });

  // ------------------------------------------------------------------ Link Studio
  function renderAnalysis() {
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
      info.direct ? el("span", { class: "pill pill-ok", text: "Direct Browser Download" }) : null,
    ]);
    details.appendChild(badges);

    details.appendChild(
      el("div", {
        style: "font-size:13px;color:#d6dce8;word-break:break-all;margin-bottom:6px;font-weight:500;",
        text: redactUrl(url),
      })
    );
    if (info.note) {
      details.appendChild(el("div", { style: "font-size:12px;color:#838da0;margin-bottom:12px;", text: info.note }));
    }

    const actions = el("div", { style: "display:flex;flex-wrap:wrap;gap:8px;" });
    if (info.direct) {
      const dl = el("a", {
        href: url,
        target: "_blank",
        rel: "noopener noreferrer",
        download: "",
        class: "btn btn-primary btn-sm",
        text: "Open / Save Direct File",
      });
      actions.appendChild(dl);
    }

    const savedApi = localStorage.getItem(API_STORAGE_KEY) || "";
    if (savedApi && validateUrl(savedApi)) {
      const apiBtn = el("button", {
        type: "button",
        class: "btn btn-primary btn-sm",
        text: "Send to My API",
        onclick: () => sendToCustomApi(savedApi, url),
      });
      actions.appendChild(apiBtn);
    }

    actions.appendChild(
      el("a", {
        href: "#download",
        class: "btn btn-sm " + (info.direct ? "" : "btn-primary"),
        text: "Download with OmniGrab App",
      })
    );
    details.appendChild(actions);

    if (cmdRes.error) {
      details.appendChild(el("div", { class: "notice-bar notice-warn", text: cmdRes.error }));
    } else {
      const codeNode = el("code", { text: cmdRes.command });
      const copyBtn = el("button", {
        type: "button",
        class: "btn btn-sm",
        text: "Copy",
        onclick: () => copyText(cmdRes.command, "Copied hardened yt-dlp command"),
      });
      details.appendChild(el("div", { class: "cmd-box" }, [codeNode, copyBtn]));
    }

    grid.appendChild(details);
    box.appendChild(grid);
  }

  async function sendToCustomApi(endpoint, url) {
    showToast("Sending link to your custom API...");
    try {
      const resp = await fetch(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url, preset: selectedPreset }),
      });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const data = await resp.json();
      const dlUrl = data && (data.url || data.download_url);
      if (dlUrl && validateUrl(dlUrl)) {
        window.open(dlUrl, "_blank", "noopener,noreferrer");
        showToast("Download started from your API");
      } else {
        showToast("API responded successfully");
      }
    } catch (err) {
      showToast(`API request failed: ${err.message}`);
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
      showToast("Clipboard permission denied — press Ctrl+V");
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
    const saved = localStorage.getItem(API_STORAGE_KEY) || "";
    $("apiEndpointInput").value = saved;
    $("apiStatusLabel").textContent = saved
      ? `Active endpoint (stored locally): ${redactUrl(saved)}`
      : "No custom API endpoint configured.";
  }

  $("saveApiBtn").addEventListener("click", () => {
    const val = $("apiEndpointInput").value.trim();
    if (!validateUrl(val)) {
      showToast("Enter a valid https:// or http:// endpoint URL");
      return;
    }
    localStorage.setItem(API_STORAGE_KEY, val);
    refreshApiStatus();
    showToast("Custom API endpoint saved locally");
  });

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

    // Inject Google AdSense script once when user has accepted ads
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
