// Exercise the installed Windows NSIS candidate in its own WebView2 profile.
const assert = require("node:assert/strict");
const {execFileSync, spawn} = require("node:child_process");
const {createHash} = require("node:crypto");
const fs = require("node:fs");
const net = require("node:net");
const os = require("node:os");
const path = require("node:path");
const {setTimeout: delay} = require("node:timers/promises");

const target = "x86_64-pc-windows-msvc";
const title = "Windows WebView2 Writing Check";
const closing = "The last bell rang.";
const inserted = "The keeper shut the door.";
const manuscript = [
  "# " + title, "", "## Arrival", "", "The harbour lights came on.", "",
  "## Departure", "", "We waited until the fog cleared.", "", closing, "",
].join("\n");

async function waitFor(probe, outcome, timeout = 30_000) {
  const end = Date.now() + timeout;
  while (Date.now() < end) {
    const result = await probe();
    if (result !== undefined && result !== false) return result;
    await delay(250);
  }
  throw new Error("Timed out waiting for " + outcome);
}

function powershell(command) {
  return execFileSync(
    path.join(process.env.SystemRoot, "System32", "WindowsPowerShell", "v1.0", "powershell.exe"),
    ["-NoLogo", "-NoProfile", "-NonInteractive", "-Command", command],
    {encoding: "utf8", timeout: 15_000, windowsHide: true},
  ).trim();
}

function verifiedInstaller(directory) {
  const manifest = JSON.parse(fs.readFileSync(path.join(directory, "desktop-artifacts-" + target + ".json")));
  assert.equal(manifest.schema_version, "lixity-desktop-artifacts/1");
  assert.equal(manifest.target, target);
  const installers = manifest.artifacts.filter(item => item.kind === "windows-nsis");
  assert.equal(installers.length, 1, "Expected one NSIS installer in the candidate receipt");
  const [entry] = installers;
  assert.match(entry.filename, /^Lixity_[A-Za-z0-9._+-]+_x64-setup\.exe$/);
  assert.match(entry.sha256, /^[0-9a-f]{64}$/);
  const installer = path.resolve(directory, entry.filename);
  const stat = fs.lstatSync(installer);
  assert(stat.isFile() && stat.size === entry.bytes, "NSIS candidate must match its receipt size");
  const digest = createHash("sha256").update(fs.readFileSync(installer)).digest("hex");
  assert.equal(digest, entry.sha256, "NSIS candidate checksum");
  return {installer, filename: entry.filename, digest};
}

function reserveLoopbackPort() {
  return new Promise((resolve, reject) => {
    const reservation = net.createServer();
    reservation.once("error", reject);
    reservation.listen(0, "127.0.0.1", () => {
      const {port} = reservation.address();
      reservation.close(error => error ? reject(error) : resolve(port));
    });
  });
}

function listenerProcesses(port) {
  assert(Number.isInteger(port) && port > 0 && port < 65_536, "Expected a valid desktop listener port");
  const output = powershell(`
    $ErrorActionPreference = 'Stop'
    $listeners = @(Get-NetTCPConnection -State Listen -LocalPort ${port})
    $listeners | ForEach-Object {
      $process = Get-Process -Id $_.OwningProcess
      [pscustomobject]@{ address = $_.LocalAddress; id = $process.Id; executable = $process.Path }
    } | ConvertTo-Json -Compress
  `);
  const listeners = [].concat(JSON.parse(output));
  assert(listeners.length > 0);
  for (const listener of listeners) {
    assert(["127.0.0.1", "::1"].includes(listener.address), "Expected a loopback-only desktop listener");
    assert(Number.isInteger(listener.id) && listener.id > 0, "Expected a running desktop worker process");
  }
  return listeners;
}

function portClosed(port) {
  return new Promise((resolve) => {
    const socket = net.createConnection({host: "127.0.0.1", port});
    socket.setTimeout(1_000);
    socket.once("connect", () => {socket.destroy(); resolve(false);});
    socket.once("timeout", () => {socket.destroy(); resolve(false);});
    socket.once("error", err => resolve(err.code === "ECONNREFUSED"));
  });
}

function hostProcesses(pid) {
  assert(Number.isInteger(pid) && pid > 0);
  const result = powershell(`
    $ErrorActionPreference = 'Stop'
    $processes = @(Get-CimInstance Win32_Process)
    $ids = @(${pid})
    do {
      $more = @($processes | Where-Object { $_.ParentProcessId -in $ids -and $_.ProcessId -notin $ids })
      $ids += @($more | ForEach-Object ProcessId)
    } while ($more.Count -gt 0)
    @($processes | Where-Object { $_.ProcessId -in $ids } | ForEach-Object {
      [pscustomobject]@{ id = $_.ProcessId; parent = $_.ParentProcessId; name = $_.Name; session = $_.SessionId }
    }) | ConvertTo-Json -Compress
  `);
  return result ? [].concat(JSON.parse(result)) : [];
}

async function debuggerEndpoint(port, hostPid) {
  if (await portClosed(port)) return false;
  const known = hostProcesses(hostPid);
  for (const listener of listenerProcesses(port)) {
    assert.equal(path.basename(listener.executable).toLowerCase(), "msedgewebview2.exe",
      "Expected an installed WebView2 renderer");
    assert(known.some(process => process.id === listener.id), "Expected WebView2 owned by the synthetic app");
  }
  const response = await fetch("http://127.0.0.1:" + port + "/json/version", {
    redirect: "error", signal: AbortSignal.timeout(3_000),
  });
  assert.equal(response.status, 200, "WebView2 debugger version response");
  const data = await response.json();
  assert.match(data["Protocol-Version"], /^\d+\.\d+$/);
  assert.equal(typeof data.Browser, "string", "WebView2 version");
  const websocket = new URL(data.webSocketDebuggerUrl);
  assert.equal(websocket.protocol, "ws:");
  assert.equal(websocket.hostname, "127.0.0.1");
  assert.equal(Number(websocket.port), port);
  return {websocket: websocket.href, product: data.Browser};
}

function sidecarEvents() {
  const log = path.join(process.env.LOCALAPPDATA, "lixity", "service", "desktop-sidecar.log");
  let fd;
  try {
    fd = fs.openSync(log, "r");
    const size = fs.fstatSync(fd).size;
    const tail = Buffer.alloc(Math.min(size, 8_192));
    fs.readSync(fd, tail, 0, tail.length, size - tail.length);
    return tail.toString("utf8").split(/\r?\n/).flatMap(line => {
      const event = line.match(/\bevent=desktop_[a-z_]+\b/)?.[0];
      return event ? [[event, ...(line.match(/\b(?:host_pid|engine_pid|startup_ms|exit_code|phase)=\w+\b/g) ?? [])].join(" ")] : [];
    }).slice(-12);
  } catch {
    return [];
  } finally {
    if (fd !== undefined) fs.closeSync(fd);
  }
}

function startupDiagnostic(host, profile, stderr) {
  let processes;
  try {
    processes = host?.pid ? hostProcesses(host.pid) : [];
  } catch {
    processes = null;
  }
  return {
    hostExitCode: host?.exitCode,
    processes: processes?.slice(0, 24),
    profileCreated: fs.existsSync(profile),
    webviewProfileCreated: fs.existsSync(path.join(profile, "EBWebView")),
    activePortFile: [profile, path.join(profile, "EBWebView")]
      .some(directory => fs.existsSync(path.join(directory, "DevToolsActivePort"))),
    sidecarEvents: sidecarEvents(),
    stderrCharacters: stderr.length,
    stderrIndicators: [...new Set(stderr.match(/WebView2|panicked|access denied|file not found|0x[0-9a-f]{8}\b/gi) ?? [])].slice(0, 12),
  };
}

async function exercise(page, source, output) {
  const mark = page.locator("mark.motif-hit-current").first();
  await page.locator("#workbench-overview-open").click();
  await page.locator('[data-analysis-workflow="explore"]').click();
  await page.locator('[data-analysis-section-target="pacing"]').click();
  const rhythm = page.locator("#trace-rhythm");
  await rhythm.locator(":scope > summary").click();
  await rhythm.locator("select").first().selectOption("scenes");
  await rhythm.locator(".lt-chart button").last().click();
  await rhythm.locator(".lt-detail button").last().click();
  await mark.waitFor();
  assert.equal(await mark.innerText(), closing, "Exact scene closing sentence");
  const originalLine = await mark.evaluate(node => Number(node.closest(".ptext").dataset.start));

  await page.locator("#manuscript-write").click();
  const editor = page.locator(".cm-content");
  await editor.waitFor();
  await page.keyboard.press("Home");
  await page.keyboard.press("Control+b");
  const atPlainCaret = await editor.textContent();
  assert(atPlainCaret.includes(closing) && !atPlainCaret.includes("**"),
    "A plain caret does not add emphasis placeholders");

  await page.keyboard.press("Shift+End");
  assert.equal(await page.evaluate(() => getSelection().toString()), closing, "Keyboard selects the closing sentence");
  await page.locator("#manuscript-edit-actions").click();
  await page.locator("#manuscript-edit-menu-bold").waitFor();
  await page.locator(".cm-selectionBackground").first().waitFor();
  await page.screenshot({path: path.join(output, "format-menu-selection.png")});
  await page.keyboard.press("Escape");
  await editor.focus();
  await page.keyboard.press("Control+b");
  assert((await editor.textContent()).includes("**" + closing + "**"), "Bold shortcut wraps the selection");
  await page.keyboard.press("Control+z");
  assert(!(await editor.textContent()).includes("**"), "Undo removes only the formatting");

  await page.keyboard.press("Home");
  await page.keyboard.type(inserted);
  await page.keyboard.press("Enter");
  await page.keyboard.press("Enter");
  await page.locator("#manuscript-close").click();
  const returned = page.locator(".reader-inspector-target");
  await returned.waitFor();
  assert.equal(Number(await returned.getAttribute("data-start")), originalLine + 2);
  assert((await returned.innerText()).includes(closing));
  await page.waitForFunction(text => [...(CSS.highlights.get("lixity-review-return") ?? [])]
    .some(range => range.toString() === text), closing);
  assert.equal(fs.readFileSync(source, "utf8"), manuscript.replace(closing, inserted + "\n\n" + closing));
  await page.screenshot({path: path.join(output, "saved-passage-return.png")});
}

async function run(directory, expectedRevision, evidencePath) {
  assert.equal(process.platform, "win32");
  assert.equal(process.arch, "x64");
  assert.equal(process.env.RUNNER_ENVIRONMENT, "github-hosted", "Use a disposable GitHub-hosted desktop");
  assert.match(expectedRevision, /^[0-9a-f]{40}$/);
  const root = fs.realpathSync(process.env.RUNNER_TEMP);
  const output = path.resolve(evidencePath);
  assert.equal(fs.realpathSync(path.dirname(output)).toLowerCase(), root.toLowerCase());
  const {chromium} = require("playwright");
  const artifact = verifiedInstaller(directory);
  const app = path.join(process.env.LOCALAPPDATA, "Lixity", "lixity-desktop.exe");
  assert(!fs.existsSync(path.dirname(app)), "The runner must start without a prior Lixity install");
  fs.mkdirSync(output);
  const temp = fs.mkdtempSync(path.join(root, "lixity-webview2-"));
  const profile = path.join(temp, "profile");
  const evidence = {revision: expectedRevision, installer: artifact.filename, sha256: artifact.digest,
    os: os.release(), stage: "install", result: "failed"};
  let host, browser, debugPort, enginePort;
  let stderr = "";
  try {
    execFileSync(artifact.installer, ["/S"], {timeout: 120_000, windowsHide: true});
    assert(fs.lstatSync(app).isFile(), "Verified NSIS installer must create the app");
    const project = path.join(temp, "lixity.toml");
    const source = path.join(temp, "book.md");
    fs.writeFileSync(project, 'language = "en"\n' + 'title = "' + title + '"\nmanuscript = "book.md"\n');
    fs.writeFileSync(source, manuscript);
    evidence.stage = "native startup";
    // Choose an unused positive port. WebView2 can expose an HTTP endpoint
    // without writing the Chromium DevToolsActivePort file.
    debugPort = await reserveLoopbackPort();
    evidence.debuggerPort = debugPort;
    host = spawn(app, [project], {cwd: temp, stdio: ["ignore", "ignore", "pipe"], env: {
      ...process.env,
      LIXITY_LANG: "en",
      WEBVIEW2_USER_DATA_FOLDER: profile,
      WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS: "--remote-debugging-address=127.0.0.1 --remote-debugging-port=" + debugPort,
    }});
    let launchError;
    host.once("error", error => {launchError = error;});
    host.stderr.setEncoding("utf8").on("data", chunk => {stderr = (stderr + chunk).slice(-4096);});
    const connection = await waitFor(() => {
      if (launchError) throw launchError;
      assert.equal(host.exitCode, null, "Installed Lixity quit before opening WebView2");
      return debuggerEndpoint(debugPort, host.pid);
    }, "the installed WebView2 HTTP debugger endpoint", 60_000);
    evidence.webview = connection.product;
    evidence.stage = "open synthetic project";
    browser = await chromium.connectOverCDP(connection.websocket, {timeout: 15_000});
    const page = await waitFor(async () => {
      for (const context of browser.contexts()) {
        for (const candidate of context.pages()) {
          if (candidate.url().startsWith("http://127.0.0.1:") &&
              await candidate.locator("#chapters").getByText(closing, {exact: true}).count()) return candidate;
        }
      }
      return false;
    }, "the synthetic project in the installed app", 45_000);
    enginePort = Number(new URL(page.url()).port);
    const [engine] = listenerProcesses(enginePort);
    const embeddedPython = path.join(path.dirname(app), "runtime", "python", "python.exe");
    assert.equal(engine.executable.toLowerCase(), embeddedPython.toLowerCase(), "Expected the installed Python engine");
    page.setDefaultTimeout(12_000);
    const native = await page.evaluate(async () => {
      const desktop = window.lixityDesktop;
      const environment = await desktop.getRuntimeEnvironment();
      return {revision: desktop.appRevision, runtime: environment.app};
    });
    assert.equal(native.revision, expectedRevision, "Installed host source revision");
    assert.equal(native.runtime.desktop_mode, true, "Packaged desktop engine");
    evidence.python = native.runtime.python;
    evidence.stage = "writing journey";
    await exercise(page, source, output);
    evidence.stage = "graceful exit";
    assert.equal(powershell(`(Get-Process -Id ${host.pid}).CloseMainWindow()`), "True");
    await waitFor(() => host.exitCode !== null, "the native process to exit", 15_000);
    assert.equal(host.exitCode, 0);
    for (const port of [enginePort, debugPort]) {
      await waitFor(() => portClosed(port), "the native listener to close", 15_000);
    }
    assert.equal(powershell(`$null -eq (Get-Process -Id ${engine.id} -ErrorAction SilentlyContinue)`), "True",
      "The installed Python engine must exit with its desktop host");
    evidence.stage = "complete";
    evidence.result = "passed";
  } catch (error) {
    evidence.diagnostic = startupDiagnostic(host, profile, stderr);
    throw error;
  } finally {
    try {
      if (host?.pid && host.exitCode === null) {
        execFileSync(path.join(process.env.SystemRoot, "System32", "taskkill.exe"),
          ["/PID", String(host.pid), "/T", "/F"], {timeout: 10_000, stdio: "ignore", windowsHide: true});
      }
    } finally {
      await browser?.close().catch(() => {});
      fs.writeFileSync(path.join(output, "result.json"), JSON.stringify(evidence, null, 2) + "\n");
      fs.rmSync(temp, {recursive: true, force: true, maxRetries: 8, retryDelay: 200});
    }
  }
  console.log("Installed Windows WebView2 writing journey passed", evidence);
}

run(...process.argv.slice(2)).catch(error => {
  console.error(error);
  process.exitCode = 1;
});
