/**
 * OmniGrab Website — Centralized Ad & Sponsor Configuration
 *
 * 1) GitHub Sponsors / Community Support:
 *    Already active in `support` below — update or add `kofi` / `buyMeACoffee` anytime.
 *
 * 2) Google AdSense (optional):
 *    Set `enabled: true`, paste your real `ca-pub-...` publisher ID, fill in the 4 slot IDs,
 *    and uncomment your publisher line in `docs/ads.txt`.
 *    While `enabled` is `false`, ad slots show a clean, non-intrusive OmniGrab Sponsor banner
 *    instead of any developer placeholder text.
 */
window.OMNIGRAB_ADS = {
  enabled: false,
  provider: "adsense",
  publisherId: "ca-pub-0000000000000000",
  support: {
    patreon: "https://www.patreon.com/RiteshBera",
    githubSponsors: "https://github.com/sponsors/Bas1cVisuals",
    // Optional extras (leave "" to hide):
    kofi: "",
    buyMeACoffee: "",
  },
  slots: {
    heroBanner: {
      id: "0000000001",
      label: "Support OmniGrab",
      format: "auto",
      houseTitle: "Keep OmniGrab 100% free & ad-free on Windows and Android",
      houseCta: "Support on Patreon",
    },
    studioInline: {
      id: "0000000002",
      label: "Support Development",
      format: "auto",
      houseTitle: "Love the Online Studio & Desktop App? Back future updates.",
      houseCta: "Join on Patreon",
    },
    midContent: {
      id: "0000000003",
      label: "Community Sponsor",
      format: "auto",
      houseTitle: "Built independently by BAS1C VISUALS — zero paywalls, zero tracking.",
      houseCta: "Become a Patron",
    },
    footerBanner: {
      id: "0000000004",
      label: "Support OmniGrab",
      format: "auto",
      houseTitle: "Help keep 1,755+ site extractors fast, secure & up to date.",
      houseCta: "Support on Patreon",
    },
  },
};

/**
 * Optional: OmniGrab Web API base URL (powers real 1-click browser downloads
 * for both Android and Windows visitors when deployed from /server).
 * Example: "https://omnigrab-web-api.onrender.com"
 * Leave "" until your backend is deployed; users can still enter their own
 * endpoint locally inside the "Self-Hosted API & Setup" tab.
 */
window.OMNIGRAB_API = {
  defaultBaseUrl: "https://omnigrab-web-api.onrender.com",
};
