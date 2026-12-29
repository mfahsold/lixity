// The public-site adapter does not run in the local application or its exports.
if (!document.currentScript.hasAttribute('data-no-analytics') &&
    (location.origin === 'https://lixity.de' ||
     (location.origin === 'https://mfahsold.github.io' && location.pathname.startsWith('/lixity/')))) {
  const analytics = document.createElement('script');
  analytics.src = new URL('analytics.js', document.currentScript.src).href;
  analytics.defer = true;
  document.head.appendChild(analytics);
}

// Share the chosen theme between the overview and reading guides.
const root = document.documentElement;
const themeButton = document.getElementById('themeToggle');
const darkThemeSources = document.querySelectorAll(
  'source[data-theme-source="dark"], picture > source[media="(prefers-color-scheme: dark)"]',
);
const themes = ['auto', 'light', 'dark'];
let theme = 'auto';
try { theme = localStorage.getItem('lixity-theme') || 'auto'; } catch { /* Use system preference. */ }
if (!themes.includes(theme)) theme = 'auto';

function applyTheme() {
  root.dataset.theme = theme;
  const darkMedia = {auto: '(prefers-color-scheme: dark)', dark: 'all', light: 'not all'};
  darkThemeSources.forEach(source => { source.media = darkMedia[theme]; });
  const labels = {
    en: ['Theme', 'system', 'light', 'dark'], de: ['Darstellung', 'System', 'Hell', 'Dunkel'],
    fr: ['Thème', 'système', 'clair', 'sombre'], es: ['Tema', 'sistema', 'claro', 'oscuro'],
    it: ['Tema', 'sistema', 'chiaro', 'scuro'], pt: ['Tema', 'sistema', 'claro', 'escuro'],
    nl: ['Thema', 'systeem', 'licht', 'donker'],
  };
  const names = labels[root.lang] || labels.en;
  if (themeButton) themeButton.textContent = `${names[0]}: ${names[themes.indexOf(theme) + 1]}`;
}
applyTheme();
if (themeButton) {
  themeButton.hidden = false;
  new MutationObserver(applyTheme).observe(root, {attributeFilter: ['lang']});
}
if (themeButton) themeButton.addEventListener('click', () => {
  theme = themes[(themes.indexOf(theme) + 1) % themes.length];
  applyTheme();
  try { localStorage.setItem('lixity-theme', theme); } catch { /* Keep the session choice. */ }
});

// Website language is a browsing preference, never an analysis setting.
if (window.LixitySiteLanguage) {
  document.querySelectorAll('.language-picker a[hreflang]').forEach(link => {
    link.addEventListener('click', () => window.LixitySiteLanguage.remember(link.hreflang));
  });
}

// Keep the public permalink available when browser sharing is unavailable.
document.querySelectorAll('[data-share]').forEach(controls => {
  const link = controls.querySelector('[data-share-link]');
  const copy = controls.querySelector('[data-share-copy]');
  const share = controls.querySelector('[data-share-native]');
  const status = controls.querySelector('[data-share-status]');
  const url = link.href;

  if (navigator.clipboard?.writeText) {
    copy.hidden = false;
    copy.addEventListener('click', async () => {
      status.textContent = '';
      try {
        await navigator.clipboard.writeText(url);
        status.textContent = status.dataset.copied;
      } catch {
        status.textContent = status.dataset.failed;
      }
    });
  }
  if (navigator.share && (!navigator.canShare || navigator.canShare({url}))) {
    share.hidden = false;
    share.addEventListener('click', async () => {
      status.textContent = '';
      try {
        await navigator.share({title: document.title, url});
      } catch (error) {
        if (error.name !== 'AbortError') status.textContent = status.dataset.failed;
      }
    });
  }
});

const desktopTestExpiry = document.getElementById('desktop-test-expiry');
if (desktopTestExpiry && Date.now() >= Date.parse(desktopTestExpiry.dateTime)) {
  document.getElementById('desktop-test-downloads').hidden = true;
  document.querySelectorAll('.desktop-test-archive').forEach(link => { link.hidden = true; });
  document.getElementById('desktop-test-expired').hidden = false;
}

const installerCheck = document.getElementById('installer-check');
if (installerCheck && window.crypto?.subtle) {
  const input = document.getElementById('installer-check-file');
  const status = document.getElementById('installer-check-status');
  const installers = JSON.parse(document.getElementById('installer-check-digests').textContent);
  const messages = root.lang === 'de' ? {
    large: 'Diese Datei ist zu groß für die Prüfung im Browser. Vergleiche sie mit der Liste der Prüfsummen.',
    size: 'Die Dateigröße passt zu keinem Installer auf dieser Seite. Wähle die eigentliche Installationsdatei. Eine ZIP-Datei musst du zuerst entpacken.',
    checking: 'Installationsdatei wird geprüft …',
    match: filename => `Die Prüfsumme für ${filename} stimmt. Fahre mit der Anleitung für dein System fort.`,
    mismatch: 'Die Prüfsumme stimmt nicht. Lade die Datei erneut von dieser Seite herunter, bevor du sie öffnest.',
    failed: 'Die Datei konnte nicht gelesen werden. Versuche es erneut oder nutze die Prüfsummenliste.',
  } : {
    large: 'For this file size, use the SHA-256 checksum list and verification instructions.',
    size: 'This file does not match the expected installer sizes. Select the installer itself. If it came in a ZIP, extract it first.',
    checking: 'Checking the installer…',
    match: filename => `Checksum matches ${filename}. Continue with its setup steps.`,
    mismatch: 'Checksum differs. Download the installer again from this page before opening it.',
    failed: 'Could not read the installer. Try again or use the SHA-256 instructions.',
  };
  const maximumBytes = 256 * 1024 * 1024;
  let selection = 0;
  installerCheck.hidden = false;
  input.addEventListener('change', async () => {
    const current = ++selection;
    const file = input.files[0];
    status.textContent = '';
    if (!file) return;
    if (file.size > maximumBytes) {
      status.textContent = messages.large;
      return;
    }
    const candidates = installers.filter(item => file.size === item.bytes);
    if (!candidates.length) {
      status.textContent = messages.size;
      return;
    }
    status.textContent = messages.checking;
    try {
      const hash = await crypto.subtle.digest('SHA-256', await file.arrayBuffer());
      if (current !== selection) return;
      const hex = Array.from(new Uint8Array(hash), byte => byte.toString(16).padStart(2, '0')).join('');
      const match = candidates.find(item => item.sha256 === hex);
      status.textContent = match ? messages.match(match.filename) : messages.mismatch;
    } catch {
      if (current === selection) status.textContent = messages.failed;
    }
  });
}

// Keep the reading editions available when scripts are disabled.
for (const link of document.querySelectorAll('[data-workshop-link]')) {
  const example = document.getElementById('example-cta');
  if (example) link.setAttribute('href', example.getAttribute('href') + link.dataset.workshopLink);
}
