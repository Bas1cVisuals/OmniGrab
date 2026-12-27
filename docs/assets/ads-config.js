/**
 * OmniGrab Website — Centralized Ad Configuration
 *
 * To activate Google AdSense (or any compatible display network):
 * 1. Set `enabled` to `true`
 * 2. Paste your real AdSense publisher ID (`ca-pub-...`)
 * 3. Paste each numeric ad slot ID created in your AdSense dashboard
 * 4. Uncomment and update your publisher ID inside `docs/ads.txt`
 *
 * While `enabled` is `false`, clean non-intrusive sponsor/house placeholders
 * appear so layout stays balanced with zero Cumulative Layout Shift (CLS).
 */
window.OMNIGRAB_ADS = {
  enabled: false,
  provider: "adsense",
  publisherId: "ca-pub-0000000000000000",
  showPlaceholdersWhenDisabled: true,
  slots: {
    heroBanner: {
      id: "0000000001",
      label: "Sponsored · Top Banner",
      format: "auto",
    },
    studioInline: {
      id: "0000000002",
      label: "Sponsored · In-Tool Banner",
      format: "auto",
    },
    midContent: {
      id: "0000000003",
      label: "Sponsored · Display",
      format: "auto",
    },
    footerBanner: {
      id: "0000000004",
      label: "Sponsored · Footer Banner",
      format: "auto",
    },
  },
};
