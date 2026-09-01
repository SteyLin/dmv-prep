(() => {
  'use strict';

  const PUBLISHER_ID = 'ca-pub-7503096549502749';
  const ELIGIBLE_ROUTES = new Set([
    '/pages/buying-newused',
    '/pages/insurance-factors',
    '/pages/legal-alcohol-laws',
    '/pages/maintenance-registration'
  ]);

  function normalizedPath(pathname) {
    let path = pathname.replace(/\/index\.html$/, '/').replace(/\.html$/, '');
    if (path.length > 1) path = path.replace(/\/$/, '');
    return path;
  }

  function hasNoindex() {
    const meta = document.querySelector('meta[name="robots"]');
    return Boolean(meta && /(?:^|,)\s*noindex\b/i.test(meta.content));
  }

  function isEligiblePage() {
    return ELIGIBLE_ROUTES.has(normalizedPath(window.location.pathname)) && !hasNoindex();
  }

  function loadAds() {
    if (!isEligiblePage()) return false;
    if (document.querySelector('script[data-drh-adsense]')) return true;

    const script = document.createElement('script');
    script.async = true;
    script.crossOrigin = 'anonymous';
    script.dataset.drhAdsense = 'true';
    script.src = `https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=${PUBLISHER_ID}`;
    document.head.appendChild(script);
    return true;
  }

  window.DriveReadyAds = Object.freeze({
    eligibleRoutes: Object.freeze(Array.from(ELIGIBLE_ROUTES)),
    isEligiblePage,
    loadAds
  });

  loadAds();
})();
