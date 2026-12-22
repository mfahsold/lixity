// Public Pages aggregates: https://www.goatcounter.com/help/pixel
(() => {
  'use strict';
  const {origin, pathname} = location;
  const mount = origin === 'https://lixity.de' ? '' : origin === 'https://mfahsold.github.io' ? '/lixity' : null;
  // Public media and demo paths (generated)
  const socialClipPaths = new Set(['/videos/social-hook-16x9.mp4', '/videos/social-hook-9x16.mp4', '/videos/social-hook-9x16-de.mp4', '/videos/social-hook-9x16-fr.mp4', '/videos/social-hook-9x16-es.mp4', '/videos/social-hook-9x16-it.mp4', '/videos/social-hook-9x16-pt.mp4', '/videos/social-hook-9x16-nl.mp4']);
  const echoPaths = new Set(['/guides/word-echo-en.html', '/guides/word-echo-de.html', '/guides/word-echo-fr.html', '/guides/word-echo-es.html', '/guides/word-echo-it.html', '/guides/word-echo-pt.html', '/guides/word-echo-nl.html']);
  const demoPaths = new Set(['/demo/report.html', '/demo/de/report.html', '/demo/fr/report.html', '/demo/es/report.html', '/demo/it/report.html', '/demo/pt/report.html', '/demo/nl/report.html']);
  const demoPdfOrigin = '/demo/report.html';
  const demoPdfPaths = new Set(['/demo/warehouse-4-editor.pdf', '/demo/warehouse-4-book.pdf', '/demo/warehouse-4-sheet.pdf', '/demo/warehouse-4-report.pdf', '/demo/warehouse-4-document.pdf']);
  // End public media and demo paths
  if (mount === null || !pathname.startsWith(mount + '/')) return;
  if (navigator.globalPrivacyControl === true ||
      [navigator.doNotTrack, window.doNotTrack].some(value => value === '1' || value === 'yes')) return;
  if (window.lixityPagesAnalyticsLoaded) return;
  window.lixityPagesAnalyticsLoaded = true;

  let warned = false;
  function warn(reason) {
    if (warned) return;
    warned = true;
    console.warn('Lixity Pages analytics: ' + reason);
  }
  const loader = document.currentScript;
  if (!loader || !loader.src) { warn('configuration location is unavailable.'); return; }
  const configUrl = new URL('analytics.json', loader.src);
  if (configUrl.origin !== origin || configUrl.pathname !== mount + '/assets/analytics.json') {
    warn('configuration location is invalid.'); return;
  }

  // Prepared public pages may pin the reviewed site code without widening the
  // product website's closed read transport. Private exports never add this script.
  const configuration = loader.hasAttribute('data-site-code')
    ? Promise.resolve().then(() => ({site_code: JSON.parse(loader.getAttribute('data-site-code'))}))
    : fetch(configUrl.href, {credentials: 'omit', redirect: 'error', cache: 'no-cache', referrerPolicy: 'no-referrer'})
      .then(response => {
        if (!response.ok) throw new Error('configuration');
        return response.json();
      });
  configuration.then(config => {
      if (!config || Array.isArray(config) || typeof config !== 'object') {
        warn('configuration is invalid.'); return;
      }
      if (config.site_code === null) return;
      if (typeof config.site_code !== 'string' ||
          !/^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/.test(config.site_code)) {
        warn('site code is invalid.'); return;
      }
      const endpoint = 'https://' + config.site_code + '.goatcounter.com/count';
      const images = new Set();
      function count(path, title, referrer, event) {
        if (images.size >= 20) { warn('pending measurement limit reached.'); return; }
        const pixel = new Image();
        pixel.referrerPolicy = 'no-referrer';
        images.add(pixel);
        let timer;
        function release() {
          clearTimeout(timer);
          pixel.onload = pixel.onerror = null;
          images.delete(pixel);
        }
        pixel.onload = release;
        pixel.onerror = () => { release(); warn('measurement could not be delivered.'); };
        timer = setTimeout(() => { release(); warn('measurement did not finish.'); }, 10000);
        // rnd is a per-request cache buster, not a stored or session identifier.
        const params = new URLSearchParams({p: path, t: title, r: referrer,
          e: String(event), rnd: Math.random().toString(36).slice(2, 10) || '0'});
        pixel.src = endpoint + '?' + params.toString();
      }
      let referrer = '';
      try {
        const previous = new URL(document.referrer);
        if (previous.protocol === 'https:' || previous.protocol === 'http:') referrer = previous.origin;
      } catch { /* Direct arrivals have no referrer. */ }
      count(pathname, document.title.slice(0, 200) || pathname, referrer, false);

      const echoStudy = echoPaths.has(pathname.slice(mount.length)) || demoPaths.has(pathname.slice(mount.length));
      if (echoStudy) {
        const study = document.getElementById('echo-study') || document.getElementById('writing-workshop');
        if (study) {
          const pending = new Map([
            ['compared', ['echo-compare', 'Opened the second version']],
            ['decided', ['echo-decision', 'Made a reading decision']],
          ]);
          if (study.id === 'writing-workshop') {
            pending.set('open', ['workshop-open', 'Opened the writing workshop']);
          }
          // Pick up early actions if configuration arrived after the first click.
          function collect() {
            for (const [step, [key, label]] of pending) {
              if (step === 'open' ? !study.hasAttribute('open') : study.dataset[step] !== 'true') continue;
              pending.delete(step);
              count(key, label, '', true);
            }
            if (!pending.size) observer.disconnect();
          }
          const observer = new MutationObserver(collect);
          observer.observe(study, {attributeFilter: ['open', 'data-compared', 'data-decided']});
          collect();
        }
      }
      const guide = ['/guides/first-look.html', '/guides/first-look-de.html'].includes(pathname.slice(mount.length));
      const tags = new URLSearchParams(location.search);
      const source = tags.get('utm_source');
      const pilot = guide && tags.get('utm_medium') === 'social' &&
        tags.get('utm_campaign') === '2026-12-passage' && ['bluesky', 'mastodon'].includes(source);
      if (pilot) count('passage-arrival-' + source, 'Passage campaign arrival', '', true);
      if (guide) {
        try {
          if (sessionStorage.getItem('lixity-exercise-feedback') === 'pending') {
            sessionStorage.setItem('lixity-exercise-feedback', 'counted');
            count('exercise-completion', 'Compared both exercise versions', '', true);
          }
        } catch { /* Storage is optional for exercise feedback. */ }
      }
      const labels = {
        'demo-open': 'Open demo',
        'sandbox-open': 'Open sandbox',
        'social-clip-open': 'Open share clip',
        'install-open': 'Open installation',
        'download-click': 'Download desktop installer',
        'repository-open': 'Open repository',
        'pdf-download': 'Download PDF',
        'pypi-open': 'Open PyPI',
        'mastodon-open': 'Open Mastodon',
        'bluesky-open': 'Open Bluesky',
        'blog-open': 'Open blog article',
      };
      if (pathname === mount + demoPdfOrigin) {
        document.addEventListener('lixity:public-pdf-download', () => {
          count('pdf-download', labels['pdf-download'], '', true);
        });
      }
      document.addEventListener('click', event => {
        const anchor = event.target instanceof Element && event.target.closest('a[href]');
        if (!anchor) return;
        let destination;
        try { destination = new URL(anchor.href); } catch { return; }
        let name;
        if (destination.origin === origin && destination.pathname.startsWith(mount + '/')) {
          const path = destination.pathname.slice(mount.length);
          const opensPage = destination.pathname !== pathname;
          if (opensPage && demoPaths.has(path)) name = 'demo-open';
          else if (['/sandbox/', '/sandbox/index.html'].includes(path)) name = 'sandbox-open';
          else if (socialClipPaths.has(path)) name = 'social-clip-open';
          else if ((opensPage && ['/INSTALLATION.md', '/guides/installation.html', '/guides/installation-de.html'].includes(path)) ||
                   ((path === '/' || /^\/index(?:-(?:de|es|fr|it|nl|pt))?\.html$/.test(path)) &&
                    ['#install', '#installation'].includes(destination.hash))) name = 'install-open';
          else if (demoPdfPaths.has(path)) name = 'pdf-download';
          else if (opensPage && path.startsWith('/blog/') && path.endsWith('.html') && path !== '/blog/index.html') name = 'blog-open';
        } else if (destination.origin === 'https://github.com' &&
                   /^\/mfahsold\/lixity\/releases\/download\/[^/]+\/[^/]+\.(?:dmg|exe|msi|deb|appimage)$/i.test(destination.pathname)) name = 'download-click';
        else if (destination.origin === 'https://github.com' &&
                   /^\/mfahsold\/lixity\/?$/.test(destination.pathname)) name = 'repository-open';
        else if (destination.origin === 'https://pypi.org' && destination.pathname.startsWith('/project/lixity')) name = 'pypi-open';
        else if (destination.origin === 'https://mastodon.social' && destination.pathname.startsWith('/@lixity')) name = 'mastodon-open';
        else if (destination.origin === 'https://bsky.app' && destination.pathname.startsWith('/profile/lixity.bsky.social')) name = 'bluesky-open';
        if (echoStudy && name === 'install-open' && (anchor.id === 'workshop-desktop-link' ||
            document.querySelector('#echo-study, #writing-workshop[data-compared], #writing-workshop[data-decided]'))) {
          count('echo-install', 'Open installation from reading exercise', '', true);
        }
        if (pilot && name === 'sandbox-open') count('passage-start-' + source, 'Open campaign exercise', '', true);
        if (name) count(name, labels[name], '', true);
      });
    }).catch(() => warn('configuration could not be loaded.'));
})();
