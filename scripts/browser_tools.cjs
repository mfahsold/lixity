// Shared startup for optional browser tests and documentation captures.
//
// Explicit environment overrides (PLAYWRIGHT_MODULE,
// PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH, PLAYWRIGHT_FIREFOX_EXECUTABLE_PATH)
// take precedence. Browser checks and captures also discover packages
// installed by `make browser-tools`.
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const browserToolsDir = process.env.BROWSER_TOOLS_DIR || path.join(os.homedir(), '.local/share/lixity/browser-tools');

function unreadableToolsError(target, cause) {
  const error = new Error(
    `Playwright tools at ${target} are not readable (${cause.code}). ` +
    'This usually happens inside a restricted shell or sandbox that blocks ' +
    'access outside the workspace. Run browser suites through the approved ' +
    'local runner, or override BROWSER_TOOLS_DIR / PLAYWRIGHT_MODULE.'
  );
  error.code = cause.code;
  error.cause = cause;
  return error;
}

function isReadablePlaywrightDir(dir) {
  for (const entry of ['package.json', 'index.js']) {
    try {
      fs.accessSync(path.join(dir, entry), fs.constants.R_OK);
      return true;
    } catch (error) {
      if (error && (error.code === 'EPERM' || error.code === 'EACCES')) {
        throw unreadableToolsError(dir, error);
      }
      if (!error || (error.code !== 'ENOENT' && error.code !== 'ENOTDIR')) throw error;
    }
  }
  return false;
}

function resolvePlaywright() {
  if (process.env.PLAYWRIGHT_MODULE) {
    const explicit = process.env.PLAYWRIGHT_MODULE;
    try {
      fs.accessSync(explicit, fs.constants.R_OK);
    } catch (error) {
      if (error && (error.code === 'EPERM' || error.code === 'EACCES')) {
        throw unreadableToolsError(explicit, error);
      }
    }
    return explicit;
  }
  try {
    // Consumers load both the package and its `test` submodule; return the
    // package directory, not the resolved main file (`index.js`).
    return path.dirname(require.resolve('playwright/package.json'));
  } catch (error) {
    if (!error || error.code !== 'MODULE_NOT_FOUND') throw error;
  }
  const isolated = path.resolve(browserToolsDir, 'node_modules', 'playwright');
  return isReadablePlaywrightDir(isolated) ? isolated : 'playwright';
}

function browserCaches() {
  const home = os.homedir();
  return [
    path.join(browserToolsDir, 'browsers'),
    path.join(home, 'Library', 'Caches', 'ms-playwright'),
    path.join(home, '.cache', 'ms-playwright'),
  ];
}

function findCachedBrowser(prefix, relativePaths) {
  for (const cache of browserCaches()) {
    let entries;
    try {
      entries = fs.readdirSync(cache);
    } catch (error) {
      if (error && ['ENOENT', 'ENOTDIR', 'EACCES', 'EPERM'].includes(error.code)) continue;
      throw error;
    }
    const builds = entries
      .filter(entry => entry.startsWith(prefix))
      .sort((a, b) => Number(b.slice(prefix.length)) - Number(a.slice(prefix.length)) || b.localeCompare(a));
    for (const build of builds) {
      for (const sub of relativePaths) {
        const candidate = path.join(cache, build, sub);
        try {
          fs.accessSync(candidate, fs.constants.R_OK);
          return candidate;
        } catch (error) {
          if (error && ['ENOENT', 'ENOTDIR', 'EACCES', 'EPERM'].includes(error.code)) continue;
          throw error;
        }
      }
    }
  }
  return undefined;
}

function resolveChromium() {
  if (process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH) return process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH;
  if (process.env.PLAYWRIGHT_BROWSERS_PATH) return undefined;
  return findCachedBrowser('chromium-', [
    'chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing',
    'chrome-mac-x64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing',
    'chrome-linux-arm64/chrome', 'chrome-linux64/chrome', 'chrome-linux/chrome',
  ]) || ['/usr/bin/chromium-browser', '/usr/bin/chromium'].find(file => fs.existsSync(file));
}

function resolveHeadlessShell() {
  if (process.env.PLAYWRIGHT_HEADLESS_SHELL_EXECUTABLE_PATH) {
    return process.env.PLAYWRIGHT_HEADLESS_SHELL_EXECUTABLE_PATH;
  }
  if (process.env.PLAYWRIGHT_BROWSERS_PATH) return undefined;
  return findCachedBrowser('chromium_headless_shell-', [
    'chrome-headless-shell-mac-arm64/chrome-headless-shell',
    'chrome-headless-shell-mac-x64/chrome-headless-shell',
    'chrome-headless-shell-linux-arm64/chrome-headless-shell',
    'chrome-headless-shell-linux64/chrome-headless-shell',
    'chrome-linux/headless_shell',
    'chrome-mac/headless_shell',
  ]);
}

function resolveFirefox() {
  if (process.env.PLAYWRIGHT_FIREFOX_EXECUTABLE_PATH) return process.env.PLAYWRIGHT_FIREFOX_EXECUTABLE_PATH;
  if (process.env.PLAYWRIGHT_BROWSERS_PATH) return undefined;
  return findCachedBrowser('firefox-', [
    'firefox/Nightly.app/Contents/MacOS/firefox',
    'firefox/firefox',
    'firefox/firefox.exe',
  ]);
}

const playwrightModule = resolvePlaywright();
const {chromium, firefox} = require(playwrightModule);

function resolvePlaywrightVersion() {
  try {
    return require(path.join(playwrightModule, 'package.json')).version || 'unknown';
  } catch {
    try {
      return require('playwright/package.json').version || 'unknown';
    } catch {
      return 'unknown';
    }
  }
}

const playwrightVersion = resolvePlaywrightVersion();

function resolveAxe() {
  const roots = [path.resolve(playwrightModule), path.resolve(browserToolsDir), __dirname];
  try { return require.resolve('axe-core/axe.min.js', {paths: roots}); }
  catch { return undefined; }
}

function launchChromium(options = {}) {
  const executablePath = resolveChromium();
  // The full Chromium channel supports microphone permissions in headless mode.
  const browserOptions = executablePath ? {executablePath} : {channel: 'chromium'};
  return chromium.launch({headless: true, ...browserOptions, ...options,
    args: [...new Set([...(options.args || []), '--mute-audio'])]});
}

function launchHeadlessShell(options = {}) {
  // Playwright's headless-shell honors --force-device-scale-factor=2 for
  // full-frame 2x recordVideo (full Chrome for Testing pads 1x into 2x with gray).
  const executablePath = resolveHeadlessShell();
  const browserOptions = executablePath ? {executablePath} : {};
  return chromium.launch({headless: true, ...browserOptions, ...options,
    args: [...new Set([...(options.args || []), '--mute-audio'])]});
}

function prepareMacFirefoxEnv(callerEnv) {
  const env = callerEnv ? {...callerEnv} : {...process.env};
  const needAppData = !env.MOZ_APP_DATA;
  const needLocalData = !env.MOZ_LOCAL_APP_DATA;
  if (!needAppData && !needLocalData) return null;
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'lixity-firefox-data-'));
  let cleaned = false;
  const cleanup = () => {
    if (cleaned) return;
    cleaned = true;
    process.off('exit', cleanup);
    fs.rmSync(root, {recursive: true, force: true, maxRetries: 3, retryDelay: 25});
  };
  try {
    if (needAppData) {
      env.MOZ_APP_DATA = path.join(root, 'app-data');
      fs.mkdirSync(env.MOZ_APP_DATA);
    }
    if (needLocalData) {
      env.MOZ_LOCAL_APP_DATA = path.join(root, 'local-data');
      fs.mkdirSync(env.MOZ_LOCAL_APP_DATA);
    }
  } catch (error) {
    cleanup();
    throw error;
  }
  process.once('exit', cleanup);
  return {env, cleanup};
}

function launchFirefox(options = {}) {
  const executablePath = resolveFirefox();
  const browserOptions = executablePath ? {executablePath} : {};
  // Playwright #42768: macOS Firefox can stall on shared profile paths without
  // isolated temporary MOZ_APP_DATA / MOZ_LOCAL_APP_DATA directories.
  const mozData = process.platform === 'darwin' ? prepareMacFirefoxEnv(options.env) : null;
  // Mute only the browser's output; media clocks, volume controls and analyser
  // nodes still run, so synthetic playback tests cannot disturb the desktop.
  const launchOptions = {
    headless: true,
    ...browserOptions,
    ...options,
    ...(mozData ? {env: mozData.env} : {}),
    firefoxUserPrefs: {...options.firefoxUserPrefs, 'media.volume_scale': '0.0'},
  };
  let launched;
  try {
    launched = firefox.launch(launchOptions);
  } catch (error) {
    if (mozData) mozData.cleanup();
    throw error;
  }
  if (!mozData) return launched;
  if (launched && typeof launched.then === 'function') {
    return launched.then(
      browser => {
        if (typeof browser?.once === 'function') browser.once('disconnected', mozData.cleanup);
        return browser;
      },
      error => {
        mozData.cleanup();
        throw error;
      }
    );
  }
  return launched;
}

const fullMatrix = process.env.LIXITY_BROWSER_FULL === '1';
const browserLocales = fullMatrix ? ['en', 'de', 'fr', 'es', 'it', 'pt', 'nl'] : ['en', 'de'];

function modShortcut(key) {
  return `ControlOrMeta+${key}`;
}

module.exports = {
  launchChromium,
  launchHeadlessShell,
  launchFirefox,
  playwrightModule,
  playwrightVersion,
  resolveAxe,
  fullMatrix,
  browserLocales,
  modShortcut,
};
