// Use the production Pages allowlist and keep staged files outside screenshot folders.
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {spawnSync} = require('node:child_process');

const repository = path.resolve(__dirname, '../../..');

function runPagesPython(args, operation) {
  const python = process.env.PYTHON_BIN || path.join(repository, '.venv/bin/python');
  const result = spawnSync(python, args, {cwd: repository, encoding: 'utf8'});
  if (result.error) throw result.error;
  if (result.status !== 0) throw new Error(`${operation} exited ${result.status ?? result.signal}: ${result.stderr}`);
  return result.stdout;
}

const DEFAULT_BASE_URL = 'https://lixity.de/';
let cachedDemoReports = null;

function stagePages({baseUrl} = {}) {
  const shared = process.env.LIXITY_STAGED_PAGES_DIR;
  if (shared && (!baseUrl || baseUrl === DEFAULT_BASE_URL) && fs.existsSync(shared)) {
    return shared;
  }
  const directory = fs.mkdtempSync(path.join(os.tmpdir(), 'lixity-staged-pages-'));
  const output = path.join(directory, 'site');
  process.once('exit', () => fs.rmSync(directory, {recursive: true, force: true}));
  const args = ['scripts/stage_pages.py', '--output', output];
  if (baseUrl) args.push('--base-url', baseUrl);
  runPagesPython(args, 'Pages staging');
  return output;
}

function publicDemoReports() {
  if (cachedDemoReports) return cachedDemoReports;
  if (process.env.LIXITY_PUBLIC_DEMO_REPORTS) {
    cachedDemoReports = JSON.parse(process.env.LIXITY_PUBLIC_DEMO_REPORTS);
    return cachedDemoReports;
  }
  const source = 'import json\nfrom scripts.public_demos import DEMOS\n' +
    'print(json.dumps({language: demo.report_path for language, demo in DEMOS.items()}))';
  cachedDemoReports = JSON.parse(runPagesPython(['-c', source], 'Public demo inventory'));
  return cachedDemoReports;
}

module.exports = {publicDemoReports, stagePages};
