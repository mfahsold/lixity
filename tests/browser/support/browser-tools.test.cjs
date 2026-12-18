const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {spawnSync} = require('node:child_process');

test('a locally installed Playwright resolves both its main and test entry points', t => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'lixity-playwright-resolver-'));
  t.after(() => fs.rmSync(root, {recursive: true, force: true}));
  const scripts = path.join(root, 'scripts');
  const moduleDir = path.join(root, 'node_modules', 'playwright');
  fs.mkdirSync(scripts, {recursive: true});
  fs.mkdirSync(moduleDir, {recursive: true});
  fs.copyFileSync(path.join(__dirname, '../../../scripts/browser_tools.cjs'), path.join(scripts, 'browser_tools.cjs'));
  fs.writeFileSync(path.join(moduleDir, 'package.json'), JSON.stringify({name: 'playwright', main: 'index.js'}));
  fs.writeFileSync(path.join(moduleDir, 'index.js'), 'exports.chromium = {};');
  fs.writeFileSync(path.join(moduleDir, 'test.js'), 'exports.expect = true;');
  const result = spawnSync(process.execPath, ['-e', `
    const path = require('node:path');
    const {playwrightModule} = require('./scripts/browser_tools.cjs');
    if (!require(path.join(playwrightModule, 'test')).expect) process.exit(1);
  `], {cwd: root, encoding: 'utf8', env: {...process.env, PLAYWRIGHT_MODULE: ''}});
  assert.equal(result.status, 0, result.stderr);
});

test('the configured browser tools directory supplies Playwright and axe together', t => {
  const root = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), 'lixity-isolated-browser-tools-')));
  t.after(() => fs.rmSync(root, {recursive: true, force: true}));
  const tools = path.join(root, 'isolated');
  const packages = path.join(tools, 'node_modules');
  const playwright = path.join(packages, 'playwright');
  const axe = path.join(packages, 'axe-core', 'axe.min.js');
  fs.mkdirSync(playwright, {recursive: true});
  fs.mkdirSync(path.dirname(axe), {recursive: true});
  fs.copyFileSync(path.join(__dirname, '../../../scripts/browser_tools.cjs'), path.join(root, 'browser_tools.cjs'));
  fs.writeFileSync(path.join(playwright, 'index.js'), 'exports.chromium = {launch: options => options};');
  fs.writeFileSync(axe, 'globalThis.syntheticAxe = true;');
  const result = spawnSync(process.execPath, ['-e', `
    const assert = require('node:assert/strict');
    const {playwrightModule, resolveAxe, launchChromium} = require('./browser_tools.cjs');
    assert.equal(playwrightModule, ${JSON.stringify(playwright)});
    assert.equal(resolveAxe(), ${JSON.stringify(axe)});
    assert.equal(launchChromium().channel, 'chromium');
  `], {cwd: root, encoding: 'utf8', env: {...process.env, NODE_PATH: '', PLAYWRIGHT_MODULE: '',
    BROWSER_TOOLS_DIR: tools, PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH: '', PLAYWRIGHT_BROWSERS_PATH: '0'}});
  assert.equal(result.status, 0, result.stderr);
});

test('launchFirefox resolves cached builds and respects explicit overrides', t => {
  const root = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), 'lixity-firefox-resolver-')));
  t.after(() => fs.rmSync(root, {recursive: true, force: true}));
  const tools = path.join(root, 'tools');
  const playwright = path.join(tools, 'node_modules', 'playwright');
  const oldBin = path.join(tools, 'browsers', 'firefox-999', 'firefox', 'firefox');
  const newBin = path.join(tools, 'browsers', 'firefox-1572', 'firefox', 'Nightly.app', 'Contents', 'MacOS', 'firefox');
  const winTools = path.join(root, 'win-tools');
  const winPlaywright = path.join(winTools, 'node_modules', 'playwright');
  const winBin = path.join(winTools, 'browsers', 'firefox-1572', 'firefox', 'firefox.exe');
  for (const file of [oldBin, newBin, winBin]) {
    fs.mkdirSync(path.dirname(file), {recursive: true});
    fs.writeFileSync(file, '');
  }
  for (const dir of [playwright, winPlaywright]) {
    fs.mkdirSync(dir, {recursive: true});
    fs.writeFileSync(path.join(dir, 'package.json'), JSON.stringify({name: 'playwright', main: 'index.js'}));
    fs.writeFileSync(path.join(dir, 'index.js'),
      'exports.chromium = {launch: o => o}; exports.firefox = {launch: o => o};');
  }
  fs.copyFileSync(path.join(__dirname, '../../../scripts/browser_tools.cjs'), path.join(root, 'browser_tools.cjs'));

  const baseEnv = {
    ...process.env,
    HOME: root,
    USERPROFILE: root,
    NODE_PATH: '',
    PLAYWRIGHT_MODULE: '',
    PLAYWRIGHT_BROWSERS_PATH: '',
    PLAYWRIGHT_FIREFOX_EXECUTABLE_PATH: '',
    MOZ_APP_DATA: path.join(root, 'fixed-app'),
    MOZ_LOCAL_APP_DATA: path.join(root, 'fixed-local'),
  };

  // Discovers newest numeric revision (1572 > 999) in BROWSER_TOOLS_DIR/browsers.
  const discovered = spawnSync(process.execPath, ['-e', `
    const assert = require('node:assert/strict');
    const {launchFirefox} = require('./browser_tools.cjs');
    const opts = launchFirefox();
    assert.equal(opts.executablePath, ${JSON.stringify(newBin)});
    assert.equal(opts.firefoxUserPrefs['media.volume_scale'], '0.0');
  `], {cwd: root, encoding: 'utf8', env: {...baseEnv, BROWSER_TOOLS_DIR: tools}});
  assert.equal(discovered.status, 0, discovered.stderr);

  // Discovers Windows firefox.exe layout too.
  const discoveredWin = spawnSync(process.execPath, ['-e', `
    const assert = require('node:assert/strict');
    const {launchFirefox} = require('./browser_tools.cjs');
    assert.equal(launchFirefox().executablePath, ${JSON.stringify(winBin)});
  `], {cwd: root, encoding: 'utf8', env: {...baseEnv, BROWSER_TOOLS_DIR: winTools}});
  assert.equal(discoveredWin.status, 0, discoveredWin.stderr);

  // Respects PLAYWRIGHT_BROWSERS_PATH (defers executablePath to Playwright).
  const customBrowsersPath = spawnSync(process.execPath, ['-e', `
    const assert = require('node:assert/strict');
    const {launchFirefox} = require('./browser_tools.cjs');
    assert.equal(launchFirefox().executablePath, undefined);
  `], {cwd: root, encoding: 'utf8', env: {...baseEnv, BROWSER_TOOLS_DIR: tools, PLAYWRIGHT_BROWSERS_PATH: '/custom'}});
  assert.equal(customBrowsersPath.status, 0, customBrowsersPath.stderr);

  // Respects PLAYWRIGHT_FIREFOX_EXECUTABLE_PATH override.
  const explicitBin = path.join(root, 'explicit-firefox');
  const explicitOverride = spawnSync(process.execPath, ['-e', `
    const assert = require('node:assert/strict');
    const {launchFirefox} = require('./browser_tools.cjs');
    assert.equal(launchFirefox().executablePath, ${JSON.stringify(explicitBin)});
  `], {cwd: root, encoding: 'utf8', env: {...baseEnv, BROWSER_TOOLS_DIR: tools, PLAYWRIGHT_FIREFOX_EXECUTABLE_PATH: explicitBin}});
  assert.equal(explicitOverride.status, 0, explicitOverride.stderr);

  // Missing Firefox leaves executablePath undefined without crashing resolution.
  const emptyTools = path.join(root, 'empty-tools');
  const emptyPw = path.join(emptyTools, 'node_modules', 'playwright');
  fs.mkdirSync(emptyPw, {recursive: true});
  fs.writeFileSync(path.join(emptyPw, 'package.json'), JSON.stringify({name: 'playwright', main: 'index.js'}));
  fs.writeFileSync(path.join(emptyPw, 'index.js'),
    'exports.chromium = {launch: o => o}; exports.firefox = {launch: o => o};');
  const missingFf = spawnSync(process.execPath, ['-e', `
    const assert = require('node:assert/strict');
    const {launchFirefox} = require('./browser_tools.cjs');
    assert.equal(launchFirefox().executablePath, undefined);
  `], {cwd: root, encoding: 'utf8', env: {...baseEnv, BROWSER_TOOLS_DIR: emptyTools}});
  assert.equal(missingFf.status, 0, missingFf.stderr);
});

test('launchFirefox isolates and cleans up macOS MOZ_APP_DATA directories', t => {
  const root = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), 'lixity-firefox-moz-')));
  t.after(() => fs.rmSync(root, {recursive: true, force: true}));
  const tools = path.join(root, 'tools');
  const playwright = path.join(tools, 'node_modules', 'playwright');
  const tmp = path.join(root, 'tmp');
  fs.mkdirSync(playwright, {recursive: true});
  fs.mkdirSync(tmp, {recursive: true});
  fs.copyFileSync(path.join(__dirname, '../../../scripts/browser_tools.cjs'), path.join(root, 'browser_tools.cjs'));
  fs.writeFileSync(path.join(playwright, 'package.json'), JSON.stringify({name: 'playwright', main: 'index.js'}));
  fs.writeFileSync(path.join(playwright, 'index.js'), `
    const EventEmitter = require('node:events');
    exports.chromium = {launch: o => o};
    exports.firefox = {
      launch(options) {
        if (options.failSync) throw new Error('sync boom');
        if (options.failAsync) return Promise.reject(new Error('async boom'));
        const browser = new EventEmitter();
        browser.launchOptions = options;
        return Promise.resolve(browser);
      }
    };
  `);

  const env = {
    ...process.env,
    HOME: root,
    USERPROFILE: root,
    TMPDIR: tmp,
    TMP: tmp,
    TEMP: tmp,
    NODE_PATH: '',
    PLAYWRIGHT_MODULE: '',
    PLAYWRIGHT_BROWSERS_PATH: '',
    PLAYWRIGHT_FIREFOX_EXECUTABLE_PATH: '',
    BROWSER_TOOLS_DIR: tools,
    MOZ_APP_DATA: '',
    MOZ_LOCAL_APP_DATA: '',
    LIXITY_KEEP_ENV: 'present',
  };

  const result = spawnSync(process.execPath, ['-e', `
    const assert = require('node:assert/strict');
    const fs = require('node:fs');
    const path = require('node:path');
    const {launchFirefox} = require('./browser_tools.cjs');
    (async () => {
      const browser = await launchFirefox();
      if (process.platform === 'darwin') {
        const {MOZ_APP_DATA, MOZ_LOCAL_APP_DATA, LIXITY_KEEP_ENV} = browser.launchOptions.env;
        assert.equal(LIXITY_KEEP_ENV, 'present');
        assert.ok(fs.statSync(MOZ_APP_DATA).isDirectory());
        assert.ok(fs.statSync(MOZ_LOCAL_APP_DATA).isDirectory());
        const dataRoot = path.dirname(MOZ_APP_DATA);
        assert.equal(path.dirname(MOZ_LOCAL_APP_DATA), dataRoot);
        browser.emit('disconnected');
        assert.equal(fs.existsSync(dataRoot), false, 'disconnected must clean up temporary MOZ data dir');

        await assert.rejects(() => launchFirefox({failAsync: true}), /async boom/);
        assert.throws(() => launchFirefox({failSync: true}), /sync boom/);
        assert.deepEqual(fs.readdirSync(${JSON.stringify(tmp)}), [], 'failed launches must not leak temp dirs');

        const presetApp = path.join(${JSON.stringify(root)}, 'preset-app');
        fs.mkdirSync(presetApp);
        const partial = await launchFirefox({env: {MOZ_APP_DATA: presetApp, CUSTOM_KEY: '1'}});
        assert.equal(partial.launchOptions.env.MOZ_APP_DATA, presetApp);
        assert.equal(partial.launchOptions.env.CUSTOM_KEY, '1');
        const partialRoot = path.dirname(partial.launchOptions.env.MOZ_LOCAL_APP_DATA);
        partial.emit('disconnected');
        assert.equal(fs.existsSync(partialRoot), false);
        assert.equal(fs.existsSync(presetApp), true, 'caller MOZ_APP_DATA must not be deleted');

        const both = await launchFirefox({env: {MOZ_APP_DATA: presetApp, MOZ_LOCAL_APP_DATA: presetApp}});
        assert.deepEqual(fs.readdirSync(${JSON.stringify(tmp)}), [], 'preset MOZ dirs skip temp creation');
        both.emit('disconnected');
      } else {
        assert.equal(browser.launchOptions.env, undefined);
        browser.emit('disconnected');
      }
    })().catch(error => { console.error(error); process.exit(1); });
  `], {cwd: root, encoding: 'utf8', env});
  assert.equal(result.status, 0, result.stderr);
});

test('unreadable browser-tools directories report EPERM/EACCES instead of MODULE_NOT_FOUND', t => {
  const root = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), 'lixity-browser-tools-eperm-')));
  t.after(() => fs.rmSync(root, {recursive: true, force: true}));
  const tools = path.join(root, 'restricted');
  const playwright = path.join(tools, 'node_modules', 'playwright');
  fs.mkdirSync(playwright, {recursive: true});
  fs.writeFileSync(path.join(playwright, 'package.json'), JSON.stringify({name: 'playwright', main: 'index.js'}));
  fs.writeFileSync(path.join(playwright, 'index.js'), 'exports.chromium = {launch: o => o}; exports.firefox = {launch: o => o};');
  fs.copyFileSync(path.join(__dirname, '../../../scripts/browser_tools.cjs'), path.join(root, 'browser_tools.cjs'));

  for (const code of ['EPERM', 'EACCES']) {
    const blocked = spawnSync(process.execPath, ['-e', `
      const assert = require('node:assert/strict');
      const fs = require('node:fs');
      const blockedPath = ${JSON.stringify(playwright)};
      const originalAccess = fs.accessSync;
      fs.accessSync = (target, mode) => {
        if (String(target).startsWith(blockedPath)) {
          const err = new Error('${code}: operation not permitted');
          err.code = '${code}';
          throw err;
        }
        return originalAccess(target, mode);
      };
      assert.equal(fs.existsSync(blockedPath), true);
      assert.throws(() => require('./browser_tools.cjs'), error => {
        assert.equal(error.code, '${code}');
        assert.match(error.message, /not readable \\(${code}\\)/);
        assert.ok(error.message.includes(blockedPath));
        assert.match(error.message, /sandbox|restricted/i);
        return true;
      });
    `], {cwd: root, encoding: 'utf8', env: {...process.env, NODE_PATH: '', PLAYWRIGHT_MODULE: '', BROWSER_TOOLS_DIR: tools}});
    assert.equal(blocked.status, 0, blocked.stderr);
  }

  // Explicitly configured unreadable PLAYWRIGHT_MODULE also reports EPERM clearly.
  const blockedExplicit = spawnSync(process.execPath, ['-e', `
    const assert = require('node:assert/strict');
    const fs = require('node:fs');
    const blockedPath = ${JSON.stringify(playwright)};
    const originalAccess = fs.accessSync;
    fs.accessSync = (target, mode) => {
      if (String(target).startsWith(blockedPath)) {
        const err = new Error('EPERM: operation not permitted');
        err.code = 'EPERM';
        throw err;
      }
      return originalAccess(target, mode);
    };
    assert.throws(() => require('./browser_tools.cjs'), error => {
      assert.equal(error.code, 'EPERM');
      assert.match(error.message, /not readable \\(EPERM\\)/);
      return true;
    });
  `], {cwd: root, encoding: 'utf8', env: {...process.env, NODE_PATH: '', PLAYWRIGHT_MODULE: playwright}});
  assert.equal(blockedExplicit.status, 0, blockedExplicit.stderr);

  // Missing browser-tools directory still falls back to MODULE_NOT_FOUND.
  const missing = spawnSync(process.execPath, ['-e', `
    const assert = require('node:assert/strict');
    assert.throws(() => require('./browser_tools.cjs'), error => {
      assert.equal(error.code, 'MODULE_NOT_FOUND');
      return true;
    });
  `], {cwd: root, encoding: 'utf8', env: {...process.env, NODE_PATH: '', PLAYWRIGHT_MODULE: '', BROWSER_TOOLS_DIR: path.join(root, 'absent')}});
  assert.equal(missing.status, 0, missing.stderr);

  // Unreadable first browser cache is skipped cleanly so a fallback cache still resolves.
  const fallbackBin = path.join(root, 'Library', 'Caches', 'ms-playwright', 'firefox-1572', 'firefox', 'firefox');
  fs.mkdirSync(path.dirname(fallbackBin), {recursive: true});
  fs.writeFileSync(fallbackBin, '');
  const skippedCache = spawnSync(process.execPath, ['-e', `
    const assert = require('node:assert/strict');
    const fs = require('node:fs');
    const blockedCache = ${JSON.stringify(path.join(tools, 'browsers'))};
    const originalReaddir = fs.readdirSync;
    fs.readdirSync = (target, opts) => {
      if (String(target) === blockedCache) {
        const err = new Error('EPERM: operation not permitted');
        err.code = 'EPERM';
        throw err;
      }
      return originalReaddir(target, opts);
    };
    const {launchFirefox} = require('./browser_tools.cjs');
    assert.equal(launchFirefox().executablePath, ${JSON.stringify(fallbackBin)});
  `], {
    cwd: root,
    encoding: 'utf8',
    env: {
      ...process.env,
      HOME: root,
      USERPROFILE: root,
      NODE_PATH: '',
      PLAYWRIGHT_MODULE: '',
      PLAYWRIGHT_BROWSERS_PATH: '',
      PLAYWRIGHT_FIREFOX_EXECUTABLE_PATH: '',
      BROWSER_TOOLS_DIR: tools,
      MOZ_APP_DATA: path.join(root, 'fixed-app'),
      MOZ_LOCAL_APP_DATA: path.join(root, 'fixed-local'),
    },
  });
  assert.equal(skippedCache.status, 0, skippedCache.stderr);
});

test('modShortcut returns portable ControlOrMeta key chords', t => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'lixity-mod-shortcut-'));
  t.after(() => fs.rmSync(root, {recursive: true, force: true}));
  const scripts = path.join(root, 'scripts');
  const moduleDir = path.join(root, 'node_modules', 'playwright');
  fs.mkdirSync(scripts, {recursive: true});
  fs.mkdirSync(moduleDir, {recursive: true});
  fs.copyFileSync(path.join(__dirname, '../../../scripts/browser_tools.cjs'), path.join(scripts, 'browser_tools.cjs'));
  fs.writeFileSync(path.join(moduleDir, 'package.json'), JSON.stringify({name: 'playwright', main: 'index.js'}));
  fs.writeFileSync(path.join(moduleDir, 'index.js'), 'exports.chromium = {};');
  const result = spawnSync(process.execPath, ['-e', `
    const assert = require('node:assert/strict');
    const {modShortcut} = require('./scripts/browser_tools.cjs');
    assert.equal(modShortcut('z'), 'ControlOrMeta+z');
    assert.equal(modShortcut('End'), 'ControlOrMeta+End');
    assert.equal(modShortcut('k'), 'ControlOrMeta+k');
  `], {cwd: root, encoding: 'utf8', env: {...process.env, PLAYWRIGHT_MODULE: ''}});
  assert.equal(result.status, 0, result.stderr);
});
