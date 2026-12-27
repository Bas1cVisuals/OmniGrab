/* OmniGrab Website — Live GitHub Release sync, lightbox, copy helper & AdSense/Sponsor loader */
(function () {
  "use strict";

  const REPO = "Bas1cVisuals/OmniGrab";
  const CONSENT_STORAGE_KEY = "omnigrab_cookie_consent_v1";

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
    try {
      const p = new URL(raw.trim());
      return (p.protocol === "http:" || p.protocol === "https:") && Boolean(p.hostname);
    } catch {
      return false;
    }
  }

  function el(tag, attrs, children) {
    const node = document.createElement(tag);
    if (attrs) {
      for (const [k, v] of Object.entries(attrs)) {
        if (k === "class") node.className = v;
        else if (k === "text") node.textContent = v;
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

  // Generic copy buttons (e.g., WinGet command)
  document.querySelectorAll("[data-copy-target]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const target = $(btn.getAttribute("data-copy-target"));
      if (!target) return;
      try {
        await navigator.clipboard.writeText(target.textContent.trim());
        showToast("Command copied");
      } catch {
        showToast("Copy blocked — please select and copy manually");
      }
    });
  });

  // Lightbox
  const lightbox = $("lightbox");
  const lightboxImg = $("lightboxImg");
  if (lightbox && lightboxImg) {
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
  }

  // Live GitHub Release Sync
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

  // AdSense / Sponsor Loader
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
  if (cookieBar) {
    if (!consent) cookieBar.classList.add("show");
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
  }
  loadAds();
})();
