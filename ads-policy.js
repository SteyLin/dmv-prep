(() => {
  'use strict';

  const PUBLISHER_ID = 'ca-pub-7503096549502749';

  // Ads load ONLY on long-form guide pages under /pages/, except the
  // excluded set below (policy pages, contact, calculators — matching the
  // disclosures on /pages/about and /pages/privacy-policy). Practice tests
  // (/dmv/*, /uk/, /ca/, /au/, /de/, /ie/), the home page and error pages
  // never load advertising.
  const EXCLUDED_ROUTES = new Set([
    '/pages',                       // guides hub index
    '/pages/privacy-policy',
    '/pages/editorial-policy',
    '/pages/corrections-policy',
    '/pages/sources-update-policy',
    '/pages/question-methodology',
    '/pages/contact',
    '/pages/tools-fuel-calculator',
    '/pages/tools-loan-calculator'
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
    const path = normalizedPath(window.location.pathname);
    if (!path.startsWith('/pages/')) return false;   // guides only
    if (EXCLUDED_ROUTES.has(path)) return false;
    if (hasNoindex()) return false;
    return true;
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
    excludedRoutes: Object.freeze(Array.from(EXCLUDED_ROUTES)),
    isEligiblePage,
    loadAds
  });

  loadAds();
})();
